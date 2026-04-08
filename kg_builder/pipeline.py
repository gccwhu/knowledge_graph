"""
Knowledge Graph Builder - Pipeline Orchestrator
Coordinates all phases of knowledge graph construction.
Supports resumable execution: phases are skipped if their output already exists.
"""

import json
import time
from typing import Dict, List, Any, Set, Optional
from pathlib import Path

from kg_builder.config import KGConfig
from kg_builder.utils.logger import get_logger

from kg_builder.crawlers.wikipedia import WikipediaCrawler
from kg_builder.processors.text_processor import TextProcessor
from kg_builder.nlp.ner import NERProcessor
from kg_builder.nlp.entity_merger import EntityMerger
from kg_builder.nlp.relation_extractor import RelationExtractor
from kg_builder.fusion.deduplicator import TripleDeduplicator
from kg_builder.fusion.kg_merger import KGMerger
from kg_builder.output.visualizer import GraphVisualizer


logger = get_logger(__name__)


class PipelinePhase:
    """Represents a single pipeline phase with its artifacts."""

    ACQUISITION = "acquisition"      # Wikipedia crawl
    PROCESSING = "processing"        # Text clean + chunk
    NER = "ner"                       # Named entity recognition
    COREFERENCE = "coreference"       # Entity merging / coreference
    RELATION = "relation"             # LLM relation extraction
    FUSION = "fusion"                 # Merge SPARQL + LLM triples
    DEDUP = "dedup"                  # Deduplication
    VISUALIZE = "visualize"          # HTML visualization

    @classmethod
    def all(cls) -> List[str]:
        return [
            cls.ACQUISITION, cls.PROCESSING, cls.NER,
            cls.COREFERENCE, cls.RELATION, cls.FUSION,
            cls.DEDUP, cls.VISUALIZE,
        ]


# Phase → output artifact(s) that indicate the phase is complete
PHASE_ARTIFACTS: Dict[str, List[str]] = {
    PipelinePhase.ACQUISITION:  ["data/raw_wikipedia/pages_metadata.json"],
    PipelinePhase.PROCESSING:   ["data/processed_text/processed_documents.json"],
    PipelinePhase.NER:         ["data/nlp_processed/all_ner_results.json"],
    PipelinePhase.COREFERENCE: ["data/nlp_processed/all_merged_entities.json"],
    PipelinePhase.RELATION:     ["data/extracted_triples/all_llm_triples.json"],
    PipelinePhase.FUSION:       ["data/kg_triples/merged_triples.json"],
    PipelinePhase.DEDUP:        ["data/kg_triples/final_triples.json"],
    PipelinePhase.VISUALIZE:    ["data/visualization_artifact.json"],
}


class KnowledgeGraphPipeline:
    """
    Main pipeline orchestrator for knowledge graph construction.

    Pipeline phases:
        acquisition  → WikipediaCrawler  → raw Wikipedia JSON
        processing   → TextProcessor     → cleaned + chunked text
        ner          → NERProcessor      → spaCy entities
        coreference  → EntityMerger      → coreference-resolved entities
        relation     → RelationExtractor  → (s,p,o) triples via LLM
        fusion      → KGMerger          → merged SPARQL + LLM triples
        dedup       → TripleDeduplicator → deduplicated final triples
        visualize   → GraphVisualizer   → HTML graphs

    Resumable: each phase checks for existing artifacts before running.
    Use `force_refresh` to override and re-run specific phases.
    """

    def __init__(self, config: KGConfig):
        """
        Initialize pipeline.

        Args:
            config: Configuration object.
        """
        self.config = config
        self.logger = get_logger(self.__class__.__name__)

        self.crawler = WikipediaCrawler(config)
        self.text_processor = TextProcessor(config)
        self.ner_processor = NERProcessor(config)
        self.entity_merger = EntityMerger(config)
        self.relation_extractor = RelationExtractor(config)
        self.deduplicator = TripleDeduplicator()
        self.kg_merger = KGMerger(config)
        self.visualizer = GraphVisualizer(config)

        self.logger.info("Pipeline initialized successfully")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run_full_pipeline(
        self,
        force_refresh: Optional[Set[str]] = None,
    ) -> Dict[str, Any]:
        """
        Execute the complete knowledge graph construction pipeline.

        Phases are skipped if their output artifacts already exist, unless
        the phase is listed in `force_refresh`.

        Args:
            force_refresh: Set of phase names (PipelinePhase.*) to re-run
                          even if artifacts exist. None means no force.
                          Pass {"all"} to force-refresh everything.

        Returns:
            Dictionary with results and statistics.
        """
        self.logger.info("Starting full pipeline execution")
        self.logger.info("(Use force_refresh to re-run specific phases)")
        start_time = time.time()

        # Resolve force_refresh
        if force_refresh is None:
            force_refresh = set()
        if "all" in force_refresh:
            force_refresh = set(PipelinePhase.all())

        skip_counts = {p: 0 for p in PipelinePhase.all()}

        # ── Phase 1: Acquisition ──────────────────────────────────────
        pages_data = self._run_phase(
            PipelinePhase.ACQUISITION,
            force_refresh,
            skip_counts,
            run_fn=lambda: self.crawler.crawl(),
        )

        # ── Phase 2: Processing ───────────────────────────────────────
        processed_docs = self._run_phase(
            PipelinePhase.PROCESSING,
            force_refresh,
            skip_counts,
            run_fn=lambda: self.text_processor.process_all(pages_data),
        )

        # ── Phase 3: NER ───────────────────────────────────────────────
        ner_results = self._run_phase(
            PipelinePhase.NER,
            force_refresh,
            skip_counts,
            run_fn=lambda: self.ner_processor.process_documents(processed_docs),
        )

        # ── Phase 4: Coreference ───────────────────────────────────────
        merged_entities = self._run_phase(
            PipelinePhase.COREFERENCE,
            force_refresh,
            skip_counts,
            run_fn=lambda: self.entity_merger.merge_all(ner_results),
        )

        # ── Phase 5: Relation Extraction ──────────────────────────────
        llm_triples = self._run_phase(
            PipelinePhase.RELATION,
            force_refresh,
            skip_counts,
            run_fn=lambda: self.relation_extractor.extract_all(processed_docs),
        )

        # ── Phase 6: Fusion ────────────────────────────────────────────
        merged_triples = self._run_phase(
            PipelinePhase.FUSION,
            force_refresh,
            skip_counts,
            run_fn=lambda: self.kg_merger.merge(llm_triples),
        )

        # ── Phase 7: Deduplication ────────────────────────────────────
        final_triples = self._run_phase(
            PipelinePhase.DEDUP,
            force_refresh,
            skip_counts,
            run_fn=lambda: self._deduplicate_and_export(merged_triples),
        )

        # ── Phase 8: Visualization ─────────────────────────────────────
        vis_files = self._run_phase(
            PipelinePhase.VISUALIZE,
            force_refresh,
            skip_counts,
            run_fn=lambda: self.visualizer.create_visualizations(final_triples),
        )

        elapsed = time.time() - start_time
        skipped = sum(v for v in skip_counts.values())

        stats = self._collect_statistics(
            pages_data, processed_docs, merged_entities,
            llm_triples, merged_triples, final_triples,
        )

        self.logger.info(
            f"\nPipeline complete in {elapsed/60:.1f} min | "
            f"skipped={skipped} phases | final_triples={stats['final_triples']}"
        )

        return {
            'statistics': stats,
            'execution_time_seconds': elapsed,
            'phases_skipped': skipped,
            'output_files': [
                self.config.kg_jsonld_file,
                self.config.kg_csv_file,
                f"{self.config.kg_triples_dir}/final_triples.json",
                *(vis_files or []),
            ]
        }

    def run_phase(
        self,
        phase: str,
        force_refresh: bool = False,
    ) -> Any:
        """
        Run a single pipeline phase by name.

        Args:
            phase: One of PipelinePhase.* constants.
            force_refresh: Skip cache check and always run.

        Returns:
            Phase output (type depends on phase).
        """
        refresh_set = {phase} if force_refresh else set()
        return self.run_full_pipeline(force_refresh=refresh_set)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _run_phase(
        self,
        phase: str,
        force_refresh: Set[str],
        skip_counts: Dict[str, int],
        run_fn,
    ) -> Any:
        """
        Conditionally run a phase based on artifact existence.

        Args:
            phase: Phase name.
            force_refresh: Set of phases to force-run.
            skip_counts: Dict updated with skip count.
            run_fn: Callable that executes the phase.

        Returns:
            Phase output (fresh or loaded from cache).
        """
        if phase not in force_refresh and self._artifacts_exist(phase):
            self.logger.info(f"[{phase}] SKIPPED (artifacts exist — use force_refresh to override)")
            skip_counts[phase] = 1
            return self._load_phase_output(phase)

        self.logger.info(f"\n{'='*70}")
        self.logger.info(f"[{phase}] RUNNING")
        self.logger.info('='*70)

        result = run_fn()
        self._save_phase_output(phase, result)
        return result

    def _artifacts_exist(self, phase: str) -> bool:
        """Return True if all artifacts for a phase exist on disk."""
        for artifact_path in PHASE_ARTIFACTS.get(phase, []):
            if not Path(artifact_path).exists():
                return False
        return True

    def _load_phase_output(self, phase: str) -> Any:
        """Load cached output for a phase from disk."""
        artifacts = PHASE_ARTIFACTS.get(phase, [])
        if not artifacts:
            return None

        primary = artifacts[0]
        if not Path(primary).exists():
            return None

        # Return the most meaningful cached value per phase
        if phase == PipelinePhase.ACQUISITION:
            with open(primary, encoding='utf-8') as f:
                return json.load(f)

        if phase == PipelinePhase.PROCESSING:
            with open(primary, encoding='utf-8') as f:
                return json.load(f)

        if phase == PipelinePhase.NER:
            with open(primary, encoding='utf-8') as f:
                return json.load(f)

        if phase == PipelinePhase.COREFERENCE:
            with open(primary, encoding='utf-8') as f:
                return json.load(f)

        if phase == PipelinePhase.RELATION:
            with open(primary, encoding='utf-8') as f:
                return json.load(f)

        if phase == PipelinePhase.FUSION:
            with open(primary, encoding='utf-8') as f:
                return json.load(f)

        if phase == PipelinePhase.DEDUP:
            with open(primary, encoding='utf-8') as f:
                return json.load(f)

        return None

    def _save_phase_output(self, phase: str, data: Any):
        """Persist phase output to its primary artifact path."""
        artifacts = PHASE_ARTIFACTS.get(phase, [])
        if artifacts:
            Path(artifacts[0]).parent.mkdir(parents=True, exist_ok=True)
            with open(artifacts[0], 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.logger.debug(f"Saved {phase} → {artifacts[0]}")

    def _deduplicate_and_export(self, merged_triples: List[Dict]) -> List[Dict]:
        """
        Deduplicate triples and export JSON-LD / CSV.
        The dedup phase always runs last; fusion output is saved separately.
        """
        # Save merged (pre-dedup) for potential inspection
        merged_path = Path(self.config.kg_triples_dir) / "merged_triples.json"
        merged_path.parent.mkdir(parents=True, exist_ok=True)
        with open(merged_path, 'w', encoding='utf-8') as f:
            json.dump(merged_triples, f, ensure_ascii=False, indent=2)

        final_triples = self.deduplicator.deduplicate(merged_triples)
        self.logger.info(f"Deduplication: {len(merged_triples)} → {len(final_triples)}")

        # Export
        final_path = Path(self.config.kg_triples_dir) / "final_triples.json"
        with open(final_path, 'w', encoding='utf-8') as f:
            json.dump(final_triples, f, ensure_ascii=False, indent=2)

        self.kg_merger.export_csv(final_triples, self.config.kg_csv_file)
        self.kg_merger.export_jsonld(final_triples, self.config.kg_jsonld_file)

        return final_triples

    def _collect_statistics(
        self,
        pages: List[Dict],
        docs: List[Dict],
        merged_entities: List[Dict],
        llm_triples: List[Dict],
        merged_triples: List[Dict],
        final_triples: List[Dict],
    ) -> Dict[str, Any]:
        """Collect comprehensive statistics from all phases."""
        entity_types: Dict[str, int] = {}
        for doc in merged_entities:
            for entity in doc.get('entities', []):
                etype = entity.get('type') or 'UNKNOWN'
                entity_types[etype] = entity_types.get(etype, 0) + 1

        predicates: Dict[str, int] = {}
        for triple in final_triples:
            pred = triple.get('predicate_mapped', triple.get('predicate', 'unknown'))
            predicates[pred] = predicates.get(pred, 0) + 1

        sparql_count = len([t for t in final_triples if t.get('source') == 'sparql'])
        llm_count = len([t for t in final_triples if t.get('source') == 'llm'])

        subjects = {t['subject'] for t in final_triples}
        objects = {t['object'] for t in final_triples}
        total_entities = len(subjects | objects)

        return {
            'pages_crawled': len(pages),
            'documents_processed': len(docs),
            'total_entities_ner': sum(len(d.get('entities', [])) for d in merged_entities),
            'entity_types': entity_types,
            'llm_extracted_triples': len(llm_triples),
            'merged_triples_before_dedup': len(merged_triples),
            'final_triples': len(final_triples),
            'sparql_triples': sparql_count,
            'llm_triples': llm_count,
            'total_unique_entities': total_entities,
            'predicates': predicates,
        }
