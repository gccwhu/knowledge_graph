"""
Knowledge Graph Builder - Merger
Merges LLM-extracted triples with SPARQL data, exports to multiple formats
"""

import pandas as pd
import json
from pathlib import Path
from typing import List, Dict, Any

from kg_builder.config import KGConfig
from kg_builder.utils.logger import get_logger
from kg_builder.fusion.deduplicator import TripleDeduplicator


logger = get_logger(__name__)


class KGMerger:
    """Knowledge Graph Merger"""

    def __init__(self, config: KGConfig):
        """
        Initialize merger

        Args:
            config: Configuration object
        """
        self.config = config
        self.logger = get_logger(self.__class__.__name__)

        # Load SPARQL data if available
        self.sparql_file = config.sparql_data_file
        self.sparql_triples = self._load_sparql_data()

        if self.sparql_triples is not None:
            self.logger.info(f"Loaded {len(self.sparql_triples)} SPARQL triples")
        else:
            self.logger.warning("No SPARQL data found (turing_triples.csv)")

    def _load_sparql_data(self) -> List[Dict]:
        """
        Load SPARQL triples from CSV

        Returns:
            List of triple dictionaries or None if not found
        """
        if not Path(self.sparql_file).exists():
            return None

        try:
            df = pd.read_csv(self.sparql_file)
            triples = df.to_dict('records')
            self.logger.info(f"Loaded SPARQL triples: {len(triples)}")
            return triples
        except Exception as e:
            self.logger.error(f"Failed to load SPARQL data: {e}")
            return None

    def _convert_sparql_to_llm_format(self) -> List[Dict]:
        """
        Convert SPARQL triples to LLM format

        Returns:
            Converted triple list
        """
        if self.sparql_triples is None:
            return []

        converted = []

        for triple in self.sparql_triples:
            # Extract entity labels
            subject = str(triple.get('subject', ''))
            if subject.startswith('wd:'):
                subject = subject[3:]

            obj = str(triple.get('object', ''))
            if obj.startswith('wd:'):
                obj = obj[3:]

            converted.append({
                'subject': subject,
                'predicate': triple.get('predicate', ''),
                'object': obj,
                'subject_label': triple.get('subjectLabel', ''),
                'object_label': triple.get('objectLabel', ''),
                'predicate_label': triple.get('predicateLabel', ''),
                'category': triple.get('category', ''),
                'source': 'sparql',
                'confidence': 1.0  # SPARQL is ground truth
            })

        return converted

    def merge(
        self,
        llm_triples: List[Dict]
    ) -> List[Dict]:
        """
        Merge LLM and SPARQL triples

        Args:
            llm_triples: Triples from LLM extraction

        Returns:
            Merged triples (before final dedup)
        """
        self.logger.info("\nMerging LLM and SPARQL data...")

        # Convert SPARQL
        sparql_triples = self._convert_sparql_to_llm_format()
        self.logger.info(f"  SPARQL triples: {len(sparql_triples)}")
        self.logger.info(f"  LLM triples: {len(llm_triples)}")

        # Combine
        all_triples = llm_triples + sparql_triples
        self.logger.info(f"  Combined before dedup: {len(all_triples)}")

        return all_triples

    def deduplicate_and_finalize(
        self,
        triples: List[Dict]
    ) -> List[Dict]:
        """
        Deduplicate and finalize triples

        Args:
            triples: Merged triples

        Returns:
            Final deduplicated triples
        """
        self.logger.info("\nDeduplicating...")

        deduplicator = TripleDeduplicator()
        final_triples = deduplicator.deduplicate(triples)

        self.logger.info(f"Final count: {len(final_triples)} triples")
        return final_triples

    def export_csv(
        self,
        triples: List[Dict],
        output_path: str = None
    ):
        """
        Export triples to CSV

        Args:
            triples: Triple list
            output_path: Output file path
        """
        if output_path is None:
            output_path = self.config.kg_csv_file

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Prepare data
        data = []
        for t in triples:
            data.append({
                'subject': t['subject'],
                'predicate': t['predicate_mapped'],
                'object': t['object'],
                'subject_label': t.get('subject_label', ''),
                'object_label': t.get('object_label', ''),
                'raw_predicate': t.get('predicate', ''),
                'source': t.get('source', 'unknown'),
                'confidence': t.get('confidence', 1.0)
            })

        df = pd.DataFrame(data)
        df.to_csv(output_path, index=False, encoding='utf-8')

        self.logger.info(f"✓ CSV exported: {output_path} ({len(df)} rows)")

    def export_jsonld(
        self,
        triples: List[Dict],
        output_path: str = None
    ) -> Dict:
        """
        Export knowledge graph as JSON-LD

        Args:
            triples: Triple list
            output_path: Output file path

        Returns:
            JSON-LD dictionary
        """
        if output_path is None:
            output_path = self.config.kg_jsonld_file

        output_path = Path(output_path)

        self.logger.info("Building JSON-LD graph...")

        # Step 1: Collect all unique entities
        entities = {}

        for triple in triples:
            subj = triple['subject']
            obj = triple['object']

            # Subject entity
            if subj not in entities:
                entities[subj] = {
                    'id': subj,
                    'name': triple.get('subject_label', subj),
                    'type': 'kg:Entity'
                }

            # Object entity (could be literal or entity)
            if obj not in entities:
                entities[obj] = {
                    'id': obj,
                    'name': triple.get('object_label', obj),
                    'type': 'kg:Entity'
                }

        # Step 2: Build graph nodes (entities)
        graph = []

        for entity in entities.values():
            graph.append({
                '@id': entity['id'],
                '@type': entity['type'],
                'rdfs:label': entity['name']
            })

        # Step 3: Add relationship edges
        for triple in triples:
            edge = {
                'subject': triple['subject'],
                'predicate': triple['predicate_mapped'],
                'object': triple['object'],
                'source': triple.get('source', 'merged')
            }
            if triple.get('predicate_label'):
                edge['rdfs:label'] = triple['predicate_label']
            graph.append(edge)

        # Step 4: Build JSON-LD document
        kg_jsonld = {
            '@context': {
                '@vocab': 'http://example.org/kg/',
                'kg': 'http://example.org/kg/',
                'rdf': 'http://www.w3.org/1999/02/22-rdf-syntax-ns#',
                'rdfs': 'http://www.w3.org/2000/01/rdf-schema#',
                'wd': 'http://www.wikidata.org/entity/',
                'wdt': 'http://www.wikidata.org/prop/direct/'
            },
            '@graph': graph,
            '@metadata': {
                'totalTriples': len(triples),
                'totalEntities': len(entities),
                'sparqlCount': len([t for t in triples if t.get('source') == 'sparql']),
                'llmCount': len([t for t in triples if t.get('source') == 'llm']),
                'generated': pd.Timestamp.now().isoformat()
            }
        }

        # Save
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(kg_jsonld, f, ensure_ascii=False, indent=2)

        self.logger.info(f"✓ JSON-LD exported: {output_path}")
        self.logger.info(f"  Entities: {len(entities)}, Triples: {len(triples)}")

        return kg_jsonld


def merge_and_export(
    llm_triples: List[Dict],
    config: KGConfig
) -> Dict[str, Any]:
    """
    Convenience function: merge and export

    Args:
        llm_triples: LLM-extracted triples
        config: Configuration

    Returns:
        Result summary
    """
    merger = KGMerger(config)

    # Merge
    merged = merger.merge(llm_triples)

    # Deduplicate
    final = merger.deduplicate_and_finalize(merged)

    # Export
    merger.export_csv(final, config.kg_csv_file)
    kg_jsonld = merger.export_jsonld(final, config.kg_jsonld_file)

    return {
        'total_triples': len(final),
        'total_entities': len(set(t['subject'] for t in final) |
                            set(t['object'] for t in final)),
        'sparql_count': len([t for t in final if t.get('source') == 'sparql']),
        'llm_count': len([t for t in final if t.get('source') == 'llm']),
        'files': {
            'csv': config.kg_csv_file,
            'jsonld': config.kg_jsonld_file
        }
    }


if __name__ == "__main__":
    from kg_builder.config import KGConfig
    import json

    config = KGConfig()

    # Load test triples
    triples_file = Path(config.extracted_triples_dir) / "all_llm_triples.json"
    if triples_file.exists():
        with open(triples_file, 'r', encoding='utf-8') as f:
            llm_triples = json.load(f)

        result = merge_and_export(llm_triples, config)
        print(f"\nMerge complete:")
        print(f"  Triples: {result['total_triples']}")
        print(f"  Entities: {result['total_entities']}")
        print(f"  SPARQL: {result['sparql_count']}, LLM: {result['llm_count']}")
    else:
        print("No LLM triples found. Run relation extraction first.")
