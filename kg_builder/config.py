"""
Knowledge Graph Builder - Configuration Management
Centralized configuration with environment variable support
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict


@dataclass
class KGConfig:
    """Knowledge Graph Builder Configuration"""

    # OpenRouter API
    api_key: str = field(
        default_factory=lambda: os.getenv("api_key", "your-key-here")
    )
    llm_model: str = "MiniMax-M2.7"
    request_uRL: str = "https://api.minimaxi.com/anthropic"
    max_tokens_per_request: int = 50000

    # Wikipedia crawling
    wikipedia_pages: List[str] = field(default_factory=lambda: [
        "Alan Turing",
        "Alonzo Church",
        "Christopher Morcom",
        "Max Newman",
        "Bletchley Park",
        "Turing machine",
        "Turing test",
        "Princeton University",
        "King's College, Cambridge",
    ])
    crawl_delay: float = 5.0  # seconds between requests

    # Text processing
    chunk_size: int = 3000
    chunk_overlap: int = 200

    # Wikidata predicate mapping
    predicate_mapping: Dict[str, str] = field(default_factory=lambda: {
        # Person attributes
        "bornIn": "P19",
        "bornOn": "P569",
        "birthPlace": "P19",
        "birthDate": "P569",
        "diedIn": "P20",
        "diedOn": "P570",
        "deathPlace": "P20",
        "deathDate": "P570",

        # Education/Work
        "educatedAt": "P69",
        "studiedAt": "P69",
        "graduatedFrom": "P69",
        "workedAt": "P108",
        "employer": "P108",
        "affiliation": "P108",

        # Relationships
        "supervisedBy": "P184",
        "advisor": "P184",
        "collaboratedWith": "P112",
        "colleague": "P112",
        "influencedBy": "P737",
        "influenced": "P737",
        "partner": "P451",
        "spouse": "P26",

        # Contributions
        "created": "P170",
        "invented": "P170",
        "proposed": "P144",
        "developed": "P170",
        "author": "P50",
        "published": "P1433",
        "field": "P101",
        "fieldOfWork": "P101",
        "subject": "P921",

        # Awards
        "receivedAward": "P166",
        "award": "P166",
        "honor": "P166",
        "title": "P512",

        # Location
        "location": "P131",
        "country": "P27",
        "nationality": "P27",
    })

    # Directories
    raw_wikipedia_dir: str = "data/raw_wikipedia"
    processed_text_dir: str = "data/processed_text"
    nlp_processed_dir: str = "data/nlp_processed"
    extracted_triples_dir: str = "data/extracted_triples"
    kg_triples_dir: str = "data/kg_triples"

    # SPARQL data (Wikidata triples CSV; set to None to disable)
    sparql_data_file: str = "turing_triples.csv"

    # Output files
    kg_jsonld_file: str = "knowledge_graph.jsonld"
    kg_csv_file: str = "knowledge_graph_triples.csv"
    stats_report_file: str = "knowledge_graph_stats.txt"

    def __post_init__(self):
        """Validate configuration after initialization"""
        self._validate()

    def _validate(self):
        """Validate configuration values"""
        if not self.api_key or self.api_key == "your-key-here":
            raise ValueError(
                "OpenRouter API key not set. Set api_key environment variable "
                "or edit the config file."
            )

        if not self.wikipedia_pages:
            raise ValueError("At least one Wikipedia page must be specified")

        if self.chunk_size < 100:
            raise ValueError("chunk_size must be at least 100")

        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size")

    def ensure_directories(self):
        """Create all required directories"""
        dirs = [
            self.raw_wikipedia_dir,
            self.processed_text_dir,
            self.nlp_processed_dir,
            self.extracted_triples_dir,
            self.kg_triples_dir,
        ]
        for dir_path in dirs:
            Path(dir_path).mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_file(cls, filepath: str = "config.py") -> "KGConfig":
        """
        Load configuration from a Python file

        Args:
            filepath: Path to config file

        Returns:
            KGConfig instance
        """
        import importlib.util

        spec = importlib.util.spec_from_file_location("config", filepath)
        if spec is None or spec.loader is None:
            raise FileNotFoundError(f"Config file not found: {filepath}")

        config_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(config_module)

        # Use dataclass fields to find all configurable attributes
        config_dict = {}
        for field_name in cls.__dataclass_fields__.keys():
            upper_name = field_name.upper()
            if hasattr(config_module, upper_name):
                config_dict[field_name] = getattr(config_module, upper_name)

        return cls(**config_dict)
