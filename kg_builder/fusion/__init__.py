"""Fusion package"""
from .deduplicator import TripleDeduplicator, deduplicate_triples
from .kg_merger import KGMerger, merge_and_export

__all__ = [
    "TripleDeduplicator",
    "deduplicate_triples",
    "KGMerger",
    "merge_and_export",
]
