"""
Knowledge Graph Builder - Entity Merger (Coreference Resolution)
Merges entity mentions using fastcoref
"""

import spacy
import fastcoref
from fastcoref.spacy_component import spacy_component  # registers @Language.factory("fastcoref")
from typing import List, Dict, Set, Tuple
from pathlib import Path
import json

from kg_builder.config import KGConfig
from kg_builder.utils.logger import get_logger


logger = get_logger(__name__)


class EntityMerger:
    """Entity merger using coreference resolution"""

    def __init__(self, config: KGConfig):
        """
        Initialize entity merger

        Args:
            config: Configuration object
        """
        self.config = config
        self.logger = get_logger(self.__class__.__name__)

        self.logger.info("Loading spaCy + fastcoref...")
        try:
            self.nlp = spacy.load("en_core_web_lg")
            self.nlp.add_pipe("fastcoref")
            self.logger.info("✓ Coreference resolution ready")
        except Exception as e:
            self.logger.error(f"✗ Failed to load fastcoref: {e}")
            raise

    def _rebuild_full_text(self, doc: Dict) -> str:
        """
        Reconstruct full text from chunks

        Args:
            doc: Document with chunks

        Returns:
            Full text string
        """
        sentences = []
        for chunk in doc.get('chunks', []):
            sentences.extend([s['text'] for s in chunk.get('sentences', [])])
        return ' '.join(sentences)

    def _spans_to_mentions(self, cluster, full_text):
        """Convert fastcoref cluster (list of char-spans) to mention dicts."""
        mentions = []
        for span in cluster:
            start, end = span
            mentions.append({
                'text': full_text[start:end],
                'start_char': start,
                'end_char': end
            })
        return mentions

    def _map_mentions_to_entities(
        self,
        coref_clusters,
        full_text: str,
        ner_entities: List[Dict]
    ) -> Dict[int, str]:
        """
        Map NER entities to coreference clusters

        Args:
            coref_clusters: Coreference clusters from fastcoref (list of lists of (start, end) tuples)
            full_text: Full document text
            ner_entities: List of NER entities

        Returns:
            Dictionary mapping mention span to entity ID
        """
        mention_to_entity = {}

        for cluster in coref_clusters:
            # Each cluster is a list of (start_char, end_char) tuples
            mentions = self._spans_to_mentions(cluster, full_text)
            if not mentions:
                continue
            # Select canonical mention (longest)
            canonical = max(mentions, key=lambda m: len(m['text']))
            canonical_text = canonical['text'].strip()
            entity_id = f"ent_{abs(hash(canonical_text)) % 1000000}"

            for mention in mentions:
                span = (mention['start_char'], mention['end_char'])
                if span not in mention_to_entity:
                    mention_to_entity[span] = {
                        'entity_id': entity_id,
                        'canonical': canonical_text
                    }

        # Additional mapping based on NER entities (text overlap)
        for ner_ent in ner_entities:
            ent_span = (ner_ent['start'], ner_ent['end'])
            ent_text = full_text[ent_span[0]:ent_span[1]]

            # Try to match with existing clusters
            matched = False
            for m_span, info in mention_to_entity.items():
                m_text = full_text[m_span[0]:m_span[1]]
                if ent_text in m_text or m_text in ent_text:
                    mention_to_entity[ent_span] = info
                    matched = True
                    break

            if not matched:
                # Create new entity from NER
                entity_id = f"ner_{abs(hash(ent_text)) % 1000000}"
                mention_to_entity[ent_span] = {
                    'entity_id': entity_id,
                    'canonical': ent_text
                }

        return mention_to_entity

    def merge_document(self, doc: Dict) -> Dict:
        """
        Merge entities in a single document

        Args:
            doc: NER-processed document

        Returns:
            Document with merged entities
        """
        title = doc.get('title', 'Unknown')

        # Reconstruct full text from all chunks
        full_text = self._rebuild_full_text(doc)

        if len(full_text) < 10:
            self.logger.warning(f"Document too short: {title}")
            return {
                "title": title,
                "entities": [],
                "coref_clusters": 0,
                "total_mentions": 0
            }

        # Process with coreference resolution
        self.logger.debug(f"Running coref on: {title}")
        spacy_doc = self.nlp(full_text)

        # Get all NER entities across chunks
        all_ner_entities = []
        for chunk in doc.get('chunks', []):
            all_ner_entities.extend(chunk.get('entities', []))

        # Map mentions to entities
        coref_clusters = list(spacy_doc._.coref_clusters)
        mention_mapping = self._map_mentions_to_entities(
            coref_clusters, full_text, all_ner_entities
        )

        # Build merged entities
        entities_dict = {}  # entity_id -> entity data

        # First pass: from coreference clusters
        for cluster in coref_clusters:
            # Each cluster is a list of (start, end) char-offset tuples
            mentions = self._spans_to_mentions(cluster, full_text)
            if not mentions:
                continue
            canonical = max(mentions, key=lambda m: len(m['text']))
            canonical_text = canonical['text'].strip()
            entity_id = mention_mapping.get(
                (canonical['start_char'], canonical['end_char']), {}
            ).get('entity_id', f"ent_{abs(hash(canonical_text)) % 1000000}")

            if entity_id not in entities_dict:
                entities_dict[entity_id] = {
                    "id": entity_id,
                    "name": canonical_text,
                    "mentions": [],
                    "type": None,
                    "source_doc": title,
                    "cluster_size": 0
                }

            entity = entities_dict[entity_id]
            entity['cluster_size'] += 1

            # Add all mentions in cluster
            for mention in mentions:
                entity['mentions'].append({
                    "text": mention['text'],
                    "start": mention['start_char'],
                    "end": mention['end_char']
                })

        # Second pass: incorporate NER type information
        for (start, end), info in mention_mapping.items():
            entity_id = info['entity_id']
            if entity_id in entities_dict:
                # Find matching NER entity
                for ner_ent in all_ner_entities:
                    ner_span = (ner_ent['start'], ner_ent['end'])
                    if self._spans_overlap((start, end), ner_span):
                        entities_dict[entity_id]['type'] = ner_ent['label']
                        break

        merged_entities = list(entities_dict.values())

        result = {
            "title": title,
            "entities": merged_entities,
            "coref_clusters": len(coref_clusters),
            "total_mentions": sum(len(e['mentions']) for e in merged_entities),
            "unique_entities": len(merged_entities)
        }

        return result

    @staticmethod
    def _spans_overlap(span1: Tuple[int, int], span2: Tuple[int, int]) -> bool:
        """Check if two text spans overlap"""
        return span1[0] < span2[1] and span2[0] < span1[1]

    def merge_all(
        self,
        ner_results: List[Dict]
    ) -> List[Dict]:
        """
        Merge entities for all documents

        Args:
            ner_results: List of NER-processed documents

        Returns:
            List of documents with merged entities
        """
        self.logger.info(f"Merging entities for {len(ner_results)} documents")

        results = []
        output_dir = Path(self.config.nlp_processed_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for i, doc in enumerate(ner_results, 1):
            title = doc.get('title', f'Doc_{i}')
            self.logger.info(f"[{i}/{len(ner_results)}] {title}")

            merged = self.merge_document(doc)
            results.append(merged)

            # Save
            safe_title = self._sanitize_name(title)
            out_file = output_dir / f"{safe_title}_merged.json"
            with open(out_file, 'w', encoding='utf-8') as f:
                json.dump(merged, f, ensure_ascii=False, indent=2)

            self.logger.info(f"  ✓ {merged['unique_entities']} entities, "
                           f"{merged['coref_clusters']} clusters")

        # Save all
        all_file = output_dir / "all_merged_entities.json"
        with open(all_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        total_entities = sum(r['unique_entities'] for r in results)
        self.logger.info(f"Entity merging complete: {total_entities} total entities")
        return results

    @staticmethod
    def _sanitize_name(name: str) -> str:
        """Sanitize for filename"""
        safe = name.replace(' ', '_').replace('/', '_')
        safe = safe.replace('?', '').replace('&', '').replace('=', '')
        safe = safe.replace('"', '').replace("'", '').replace('<', '').replace('>', '')
        return safe[:100]


if __name__ == "__main__":
    from kg_builder.config import KGConfig

    config = KGConfig()
    merger = EntityMerger(config)

    # Load NER results
    ner_file = Path(config.nlp_processed_dir) / "all_ner_results.json"
    if ner_file.exists():
        with open(ner_file, 'r', encoding='utf-8') as f:
            ner_results = json.load(f)

        merged = merger.merge_all(ner_results[:1])  # Just first
        print(f"\nMerged {len(merged)} document(s)")
        if merged:
            print(f"Entities: {merged[0]['unique_entities']}")
            print(f"Clusters: {merged[0]['coref_clusters']}")
