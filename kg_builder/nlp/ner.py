"""
Knowledge Graph Builder - Named Entity Recognition
Uses spaCy for NER with custom enhancements
"""

import spacy
from typing import List, Dict, Any
from pathlib import Path
import json

from kg_builder.config import KGConfig
from kg_builder.utils.logger import get_logger


logger = get_logger(__name__)


class NERProcessor:
    """Named Entity Recognition using spaCy"""

    def __init__(self, config: KGConfig):
        """
        Initialize NER processor

        Args:
            config: Configuration object
        """
        self.config = config
        self.logger = get_logger(self.__class__.__name__)

        self.logger.info("Loading spaCy model...")
        try:
            self.nlp = spacy.load("en_core_web_lg")
            self.logger.info("✓ spaCy model loaded (en_core_web_lg)")
        except OSError:
            self.logger.error("✗ spaCy model not found!")
            self.logger.info("Run: python -m spacy download en_core_web_lg")
            raise

        # Add custom entity patterns if needed
        self._setup_custom_components()

    def _setup_custom_components(self):
        """Setup custom NER components (patterns, rules)"""
        # Future: Add EntityRuler for domain-specific entities
        pass

    def process_chunk(self, chunk: Dict, doc_title: str) -> Dict:
        """
        Process a single text chunk

        Args:
            chunk: Chunk dictionary with chunk_id and text
            doc_title: Document title

        Returns:
            Processed chunk with entities
        """
        text = chunk['text']
        doc = self.nlp(text)

        # Extract sentences
        sentences = [
            {
                "text": sent.text.strip(),
                "start_char": sent.start_char,
                "end_char": sent.end_char
            }
            for sent in doc.sents
        ]

        # Extract entities
        entities = [
            {
                "text": ent.text,
                "label": ent.label_,
                "start": ent.start_char,
                "end": ent.end_char,
                "kb_id": None  # To be resolved later
            }
            for ent in doc.ents
        ]

        # Token features (for potential ML enhancement)
        tokens = [
            {
                "text": token.text,
                "lemma": token.lemma_,
                "pos": token.pos_,
                "tag": token.tag_,
                "dep": token.dep_,
                "is_stop": token.is_stop
            }
            for token in doc
            if not token.is_space
        ]

        return {
            "doc_title": doc_title,
            "chunk_id": chunk['chunk_id'],
            "original_text": text,
            "sentences": sentences,
            "entities": entities,
            "tokens": tokens[:100],  # Limit tokens to reduce size
            "token_count": len(doc)
        }

    def process_documents(
        self,
        processed_docs: List[Dict]
    ) -> List[Dict]:
        """
        Process all documents

        Args:
            processed_docs: List of processed documents with chunks

        Returns:
            Documents with NER results
        """
        self.logger.info(f"Running NER on {len(processed_docs)} documents")

        results = []
        output_dir = Path(self.config.nlp_processed_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for doc_idx, doc in enumerate(processed_docs, 1):
            title = doc['title']
            self.logger.info(f"[{doc_idx}/{len(processed_docs)}] {title}")

            processed_chunks = []
            total_entities = 0

            for chunk in doc['chunks']:
                processed_chunk = self.process_chunk(chunk, title)
                processed_chunks.append(processed_chunk)
                total_entities += len(processed_chunk['entities'])

            doc_result = {
                "title": title,
                "url": doc.get('url', ''),
                "total_chunks": len(processed_chunks),
                "total_entities": total_entities,
                "chunks": processed_chunks
            }
            results.append(doc_result)

            # Save individual document
            safe_title = self._sanitize_name(title)
            doc_file = output_dir / f"{safe_title}_ner.json"
            with open(doc_file, 'w', encoding='utf-8') as f:
                json.dump(doc_result, f, ensure_ascii=False, indent=2)

            self.logger.info(f"  ✓ {total_entities} entities found")

        # Save all results
        all_file = output_dir / "all_ner_results.json"
        with open(all_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)

        self.logger.info(f"NER complete: processed {len(results)} documents")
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
    ner = NERProcessor(config)

    # Load processed docs
    docs_file = Path(config.processed_text_dir) / "processed_documents.json"
    if docs_file.exists():
        with open(docs_file, 'r', encoding='utf-8') as f:
            docs = json.load(f)

        # Process first document
        results = ner.process_documents(docs[:1])
        print(f"\nProcessed {len(results)} document(s)")
        if results:
            print(f"Entities in first doc: {results[0]['total_entities']}")
    else:
        print("No processed documents found. Run text processor first.")
