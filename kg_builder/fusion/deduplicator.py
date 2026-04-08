"""
Knowledge Graph Builder - Triple Deduplicator
Intelligent deduplication with normalization
"""

from typing import List, Dict, Tuple
import re

from kg_builder.utils.logger import get_logger


class TripleDeduplicator:
    """Smart triple deduplication"""

    def __init__(self):
        """Initialize deduplicator"""
        self.logger = get_logger(__name__)
        self.seen: set = set()  # Store normalized triple keys

    @staticmethod
    def _normalize_text(text: str) -> str:
        """
        Normalize text for comparison

        Args:
            text: Original text

        Returns:
            Normalized text
        """
        # Lowercase, strip, remove extra whitespace
        text = text.lower().strip()
        text = re.sub(r'\s+', ' ', text)

        # Remove trailing punctuation
        text = re.sub(r'[.,;:!?]+$', '', text)

        return text

    def _create_key(
        self,
        subject: str,
        predicate: str,
        object_val: str
    ) -> Tuple[str, str, str]:
        """
        Create unique key for triple

        Args:
            subject: Subject entity
            predicate: Predicate (already mapped)
            object_val: Object entity

        Returns:
            Normalized triple key
        """
        norm_subj = self._normalize_text(subject)
        norm_obj = self._normalize_text(object_val)
        pred = predicate.strip().lower()

        return (norm_subj, pred, norm_obj)

    def deduplicate(self, triples: List[Dict]) -> List[Dict]:
        """
        Remove duplicate triples

        Args:
            triples: List of triple dictionaries

        Returns:
            Deduplicated list (preserves order, keeps first occurrence)
        """
        if not triples:
            return []

        unique_triples = []
        duplicates_removed = 0

        for triple in triples:
            key = self._create_key(
                triple['subject'],
                triple['predicate_mapped'],
                triple['object']
            )

            if key not in self.seen:
                self.seen.add(key)
                unique_triples.append(triple)
            else:
                duplicates_removed += 1

        self.logger.debug(f"Deduplication: {len(triples)} → {len(unique_triples)} "
                         f"(removed {duplicates_removed})")

        return unique_triples

    def reset(self):
        """Reset deduplicator state"""
        self.seen.clear()


def deduplicate_triples(triples: List[Dict]) -> List[Dict]:
    """
    One-step deduplication

    Args:
        triples: Triple list

    Returns:
        Deduplicated list
    """
    dedup = TripleDeduplicator()
    return dedup.deduplicate(triples)


if __name__ == "__main__":
    # Test
    test_triples = [
        {
            "subject": "Alan Turing",
            "predicate": "bornIn",
            "predicate_mapped": "P19",
            "object": "London"
        },
        {
            "subject": "alan turing",  # duplicate
            "predicate": "bornIn",
            "predicate_mapped": "P19",
            "object": "London"
        },
        {
            "subject": "Alan Turing",
            "predicate": "bornIn",
            "predicate_mapped": "P19",
            "object": "London"
        },
        {
            "subject": "Alan Turing",
            "predicate": "educatedAt",
            "predicate_mapped": "P69",
            "object": "Princeton"
        }
    ]

    unique = deduplicate_triples(test_triples)
    print(f"Deduplication: {len(test_triples)} → {len(unique)}")
    for t in unique:
        print(f"  {t['subject']} -[{t['predicate_mapped']}]-> {t['object']}")
