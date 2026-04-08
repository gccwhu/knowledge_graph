"""
Knowledge Graph Builder - Text Processor
Cleans and chunks raw Wikipedia text for further processing
"""

import json
import re
from typing import List, Dict
from pathlib import Path

from kg_builder.config import KGConfig
from kg_builder.utils.logger import get_logger


logger = get_logger(__name__)


class TextProcessor:
    """Text cleaning and chunking processor"""

    def __init__(self, config: KGConfig):
        """
        Initialize processor

        Args:
            config: Configuration object
        """
        self.config = config
        self.logger = get_logger(self.__class__.__name__)

    def clean_text(self, raw_content: str) -> str:
        """
        Clean Wikipedia raw content

        Args:
            raw_content: Raw Wikipedia content

        Returns:
            Cleaned plain text
        """
        lines = raw_content.split('\n')
        clean_lines = []

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Skip section headers (== Title ==)
            if re.match(r'^=+.*=+$', line):
                continue

            # Skip templates {{...}}
            if re.search(r'\{\{[^}]*\}\}', line):
                continue

            # Skip HTML tags
            if re.search(r'<[^>]+>', line):
                continue

            # Skip file/image references
            if re.search(r'\[\[(File|Image|Category):[^\]]+\]\]', line, re.IGNORECASE):
                continue

            # Remove inline references <ref>...</ref>
            line = re.sub(r'<ref[^>]*>.*?</ref>', '', line, flags=re.DOTALL)

            # Remove wiki links [[...]]
            line = re.sub(r'\[\[[^\]]+\]\]', '', line)

            # Remove bold/italic markers
            line = re.sub(r"'''", '', line)
            line = re.sub(r"''", '', line)

            clean_lines.append(line)

        return ' '.join(clean_lines)

    def chunk_text(self, text: str) -> List[Dict]:
        """
        Split text into overlapping chunks

        Args:
            text: Clean text to chunk

        Returns:
            List of chunk dictionaries with id and text
        """
        chunk_size = self.config.chunk_size
        overlap = self.config.chunk_overlap

        # Split by sentences
        sentences = re.split(r'(?<=[.!?])\s+', text)

        chunks = []
        current_chunk = []
        current_length = 0

        for sentence in sentences:
            sentence_len = len(sentence)

            if current_length + sentence_len > chunk_size and current_chunk:
                # Save current chunk
                chunks.append({
                    "chunk_id": len(chunks),
                    "text": ' '.join(current_chunk)
                })

                # Keep overlap sentences
                overlap_sentences = max(1, overlap // 50)
                if len(current_chunk) > overlap_sentences:
                    current_chunk = current_chunk[-overlap_sentences:] + [sentence]
                    current_length = sum(len(s) for s in current_chunk)
                else:
                    current_chunk = [sentence]
                    current_length = sentence_len
            else:
                current_chunk.append(sentence)
                current_length += sentence_len

        # Don't forget last chunk
        if current_chunk:
            chunks.append({
                "chunk_id": len(chunks),
                "text": ' '.join(current_chunk)
            })

        return chunks

    def process_documents(
        self,
        pages_data: List[Dict]
    ) -> List[Dict]:
        """
        Process all crawled pages

        Args:
            pages_data: List of raw page data

        Returns:
            List of processed documents with chunks
        """
        self.logger.info(f"Processing {len(pages_data)} documents")

        processed_docs = []
        output_dir = Path(self.config.processed_text_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for page in pages_data:
            title = page['title']
            self.logger.info(f"Processing: {title}")

            # Clean text
            clean_text = self.clean_text(page['content'])

            # Chunk
            chunks = self.chunk_text(clean_text)

            doc = {
                "title": title,
                "url": page.get('url', ''),
                "total_chunks": len(chunks),
                "total_chars": len(clean_text),
                "chunks": chunks
            }

            processed_docs.append(doc)

            # Save individual document
            safe_title = self._sanitize_name(title)
            doc_file = output_dir / f"{safe_title}.json"
            with open(doc_file, 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, indent=2)

            self.logger.info(f"  ✓ {len(chunks)} chunks, {len(clean_text)} chars")

        # Save all documents metadata
        metadata_file = output_dir / "processed_documents.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(processed_docs, f, ensure_ascii=False, indent=2)

        self.logger.info(f"Text processing complete: {len(processed_docs)} documents")
        return processed_docs

    def process_all(self, pages_data: List[Dict]) -> List[Dict]:
        """Alias for process_documents for pipeline compatibility."""
        return self.process_documents(pages_data)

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
    processor = TextProcessor(config)

    # Load test data
    raw_file = Path(config.raw_wikipedia_dir) / "pages_metadata.json"
    if raw_file.exists():
        with open(raw_file, 'r', encoding='utf-8') as f:
            pages = json.load(f)
        processed = processor.process_documents(pages[:1])  # Just one
        print(f"Processed {len(processed)} document(s)")
    else:
        print("No raw data found. Run crawler first.")
