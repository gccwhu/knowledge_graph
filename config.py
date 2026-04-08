"""
Knowledge Graph Builder - Configuration
Update this file with your settings before running.

Important: Set api_key either here or as environment variable.
"""

import os
from typing import List, Dict


# ============================================================================
# REQUIRED: OpenRouter API Configuration
# ==================================================================

api_key = "Your_API_Key_Here"  # <-- Set your OpenRouter API key here or as environment variable

# LLM model to use for relation extraction
LLM_MODEL = "MiniMax-M2.7"
# OpenRouter API endpoint (usually don't change)
request_uRL = "https://api.minimax.chat/v1"


MAX_TOKENS_PER_REQUEST = 50000


# ============================================================================
# Wikipedia Crawling Configuration
# ============================================================================
# List of Wikipedia pages to crawl (at least one required)
# These pages should be related to your target topic

WIKIPEDIA_PAGES = [
    "Alan Turing",                      # Main subject
    "Alonzo Church",                    # Academic advisor
    "Max Newman",                       # Colleague
    "Bletchley Park",                   # Work location
    "Turing machine",                   # Key contribution
    "Turing test",                      # Key contribution
    "Princeton University",             # Education
    "King's College, Cambridge",        # Work/study
]

# Delay between Wikipedia requests (seconds, be polite)
CRAWL_DELAY = 5.0


# ============================================================================
# Text Processing Configuration
# ============================================================================

# Maximum chunk size for LLM processing (characters)
CHUNK_SIZE = 3000

# Overlap between chunks (characters)
CHUNK_OVERLAP = 200


# ============================================================================
# Wikidata Predicate Mapping
# ============================================================================
# Map natural language predicates to Wikidata property IDs
# These are used to align LLM output with structured knowledge

PREDICATE_MAPPING: Dict[str, str] = {
    # Person attributes
    "bornIn": "P19",
    "bornOn": "P569",
    "birthPlace": "P19",
    "birthDate": "P569",
    "diedIn": "P20",
    "diedOn": "P570",
    "deathPlace": "P20",
    "deathDate": "P570",

    # Education & Work
    "educatedAt": "P69",
    "studiedAt": "P69",
    "graduatedFrom": "P69",
    "workedAt": "P108",
    "employer": "P108",
    "affiliation": "P108",

    # Relationships
    "supervisedBy": "P184",      # Doctoral advisor
    "advisor": "P184",
    "collaboratedWith": "P112",  # Collaborator
    "colleague": "P112",
    "influencedBy": "P737",
    "influenced": "P737",
    "partner": "P451",
    "spouse": "P26",

    # Contributions & Works
    "created": "P170",          # Creator/author
    "invented": "P170",
    "proposed": "P144",         # Based on
    "developed": "P170",
    "author": "P50",
    "published": "P1433",
    "field": "P101",
    "fieldOfWork": "P101",
    "subject": "P921",

    # Awards & Honors
    "receivedAward": "P166",
    "award": "P166",
    "honor": "P166",
    "title": "P512",

    # Locations
    "location": "P131",
    "country": "P27",
    "nationality": "P27",
}


# ============================================================================
# Directory Configuration
# ============================================================================

# Automatically created directories (usually no need to change)
RAW_WIKIPEDIA_DIR = "data/raw_wikipedia"
PROCESSED_TEXT_DIR = "data/processed_text"
NLP_PROCESSED_DIR = "data/nlp_processed"
EXTRACTED_TRIPLES_DIR = "data/extracted_triples"
KG_TRIPLES_DIR = "data/kg_triples"


# ============================================================================
# Output Files
# ============================================================================

# Final outputs
KG_JSONLD_FILE = "knowledge_graph.jsonld"
KG_CSV_FILE = "knowledge_graph_triples.csv"
STATS_REPORT_FILE = "knowledge_graph_stats.txt"

# SPARQL/Wikidata triples (optional — set to None to disable SPARQL merge)
SPARQL_DATA_FILE = "turing_triples.csv"

# ============================================================================
# Validation
# ============================================================================

def validate_config():
    """Validate configuration on startup"""
    errors = []

    if not api_key or api_key == "YOUR_api_key_HERE":
        errors.append("api_key is not set")

    if not WIKIPEDIA_PAGES:
        errors.append("WIKIPEDIA_PAGES list cannot be empty")

    if CHUNK_OVERLAP >= CHUNK_SIZE:
        errors.append("CHUNK_OVERLAP must be less than CHUNK_SIZE")

    if errors:
        raise ValueError(f"Configuration errors:\n" + "\n".join(f"  - {e}" for e in errors))

    return True


if __name__ == "__main__":
    # Test configuration
    print("Configuration test...")
    try:
        validate_config()
        print("✓ Configuration is valid")
        print(f"  - Pages to crawl: {len(WIKIPEDIA_PAGES)}")
        print(f"  - LLM model: {LLM_MODEL}")
        print(f"  - Chunk size: {CHUNK_SIZE}")
    except ValueError as e:
        print(f"✗ Configuration error:\n{e}")

