"""
Knowledge Graph Builder - Relation Extractor
Uses LLM (via OpenRouter) to extract entity relationships from text
"""

import openai
import json
import time
from typing import List, Dict, Any
from pathlib import Path

from kg_builder.config import KGConfig
from kg_builder.utils.logger import get_logger


logger = get_logger(__name__)


class RelationExtractor:
    """Relation extraction using LLM via OpenRouter"""

    def __init__(self, config: KGConfig):
        """
        Initialize relation extractor

        Args:
            config: Configuration object
        """
        self.config = config
        self.logger = get_logger(self.__class__.__name__)

        # Initialize OpenAI client with OpenRouter
        self.client = openai.OpenAI(
            api_key=config.api_key,
            base_url=config.request_uRL,
            timeout=300.0,  # 5 minutes timeout
            default_headers={
                "HTTP-Referer": "https://github.com/kg-builder",
                "X-Title": "Knowledge Graph Builder",
            }
        )
        self.model = config.llm_model

        self.logger.info(f"LLM Extractor initialized: model={self.model}")

        # Build system prompt
        self.system_prompt = self._build_system_prompt()

    def _build_system_prompt(self) -> str:
        """
        Build system prompt for relation extraction

        Returns:
            System prompt string
        """
        predicates_list = ", ".join(sorted(self.config.predicate_mapping.keys()))

        return f"""You are an expert in knowledge graph construction. Extract structured relationships as (subject, predicate, object) triples from the given text.

**INSTRUCTIONS:**

1. **Entity Identification**
   - Extract named entities: PERSON, ORGANIZATION, LOCATION, WORK/CONCEPT, DATE, EVENT
   - Resolve pronouns to actual names (e.g., "he" → "Alan Turing")
   - Use full formal names (e.g., "Princeton University", not "Princeton")

2. **Relationship Extraction**
   - Extract EXPLICIT and STRONGLY IMPLIED relationships
   - Preferred predicates (use these when fitting):
     {predicates_list}

3. **Output Format**
   - Valid JSON array of objects
   - Each object must have:
     * "subject": entity name (string)
     * "predicate": one pred from list above (string)
     * "object": entity name or value (string)
     * "subject_type": PERSON/ORGANIZATION/LOCATION/WORK/DATE/EVENT (string)
     * "object_type": same as subject_type (string)
     * "confidence": 0.0-1.0 float (your certainty)

4. **Entity Type Guidelines**
   - PERSON: People (e.g., "Alan Turing", "Alonzo Church")
   - ORGANIZATION: Universities, labs, companies (e.g., "Princeton University")
   - LOCATION: Cities, countries, places (e.g., "London", "Cambridge")
   - WORK/CONCEPT: Theories, machines, papers, concepts (e.g., "Turing machine")
   - DATE: Dates or periods (e.g., "1912", "June 23", "World War II")
   - EVENT: Historical events (e.g., "World War II", "Trial of Alan Turing")

5. **Examples:**

   Input: "Alan Turing was born in London on June 23, 1912."

   Output:
   [
     {{
       "subject": "Alan Turing",
       "predicate": "bornIn",
       "object": "London",
       "subject_type": "PERSON",
       "object_type": "LOCATION",
       "confidence": 0.95
     }},
     {{
       "subject": "Alan Turing",
       "predicate": "bornOn",
       "object": "1912-06-23",
       "subject_type": "PERSON",
       "object_type": "DATE",
       "confidence": 0.95
     }}
   ]

   Input: "Turing studied at Princeton University under his advisor Alonzo Church."

   Output:
   [
     {{
       "subject": "Alan Turing",
       "predicate": "educatedAt",
       "object": "Princeton University",
       "subject_type": "PERSON",
       "object_type": "ORGANIZATION",
       "confidence": 0.9
     }},
     {{
       "subject": "Alan Turing",
       "predicate": "supervisedBy",
       "object": "Alonzo Church",
       "subject_type": "PERSON",
       "object_type": "PERSON",
       "confidence": 0.95
     }}
   ]

6. **Important Rules:**
   - Output ONLY valid JSON array, nothing else
   - Extract multiple triples if needed
   - Do NOT invent information not in the text
   - If no relationships found, output []
   - Use ISO format for dates when possible (YYYY-MM-DD)
   - Choose the most accurate predicate from the list
   - If uncertain, still output with appropriate confidence score
"""

    def _clean_json_response(self, response_text: str) -> str:
        """
        Extract JSON array from LLM response

        Args:
            response_text: Raw LLM response

        Returns:
            Cleaned JSON string
        """
        # Remove markdown code blocks
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0].strip()

        # Find JSON array boundaries
        start = response_text.find('[')
        end = response_text.rfind(']') + 1
        if start != -1 and end != -1:
            response_text = response_text[start:end]

        return response_text.strip()

    def extract_from_chunk(
        self,
        chunk_text: str,
        doc_title: str,
        chunk_id: int,
        max_retries: int = 3
    ) -> List[Dict]:
        """
        Extract relations from a single chunk

        Args:
            chunk_text: Text chunk
            doc_title: Document title
            chunk_id: Chunk ID
            max_retries: Max retry attempts

        Returns:
            List of extracted triples
        """
        if len(chunk_text) > self.config.max_tokens_per_request * 2:
            self.logger.warning(f"Chunk too long: {len(chunk_text)} chars, truncating")
            chunk_text = chunk_text[:self.config.max_tokens_per_request * 2]

        prompt = f"""Document: {doc_title} (chunk {chunk_id})

Text:
{chunk_text}

Extract all subject-predicate-object relationships from this text."""

        for attempt in range(max_retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    max_tokens=min(self.config.max_tokens_per_request, 16000),
                    temperature=0.0,  # Low temperature for consistency
                    messages=[
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": prompt}
                    ]
                )

                # Guard against unexpected response format
                if not hasattr(response, 'choices'):
                    self.logger.warning(f"Unexpected API response type: {type(response)}, response={str(response)[:200]}, retrying...")
                    if attempt < max_retries - 1:
                        time.sleep(2)
                        continue
                    return []

                response_text = response.choices[0].message.content.strip()

                # Clean and parse
                json_str = self._clean_json_response(response_text)

                if not json_str:
                    self.logger.warning(f"Empty response: {response_text[:100]}")
                    return []

                try:
                    triples = json.loads(json_str)
                except json.JSONDecodeError as e:
                    self.logger.warning(f"JSON parse failed (attempt {attempt+1}): {str(e)[:100]}")
                    self.logger.debug(f"Response: {response_text[:200]}")
                    if attempt < max_retries - 1:
                        time.sleep(2)
                        continue
                    return []

                # Validate and enrich triples
                valid_triples = []
                for triple in triples:
                    if not all(k in triple for k in ['subject', 'predicate', 'object']):
                        continue

                    # Normalize predicate
                    raw_pred = triple['predicate']
                    mapped_pred = self.config.predicate_mapping.get(raw_pred, raw_pred)

                    valid_triples.append({
                        'subject': triple['subject'].strip(),
                        'predicate': raw_pred,
                        'predicate_mapped': mapped_pred,
                        'object': str(triple['object']).strip(),
                        'subject_type': triple.get('subject_type', 'UNKNOWN'),
                        'object_type': triple.get('object_type', 'UNKNOWN'),
                        'confidence': float(triple.get('confidence', 0.5)),
                        'source_doc': doc_title,
                        'source_chunk': chunk_id
                    })

                self.logger.info(f"  Chunk {chunk_id}: extracted {len(valid_triples)} triples")
                return valid_triples

            except openai.APIConnectionError as e:
                self.logger.error(f"API connection error: {e}")
                if attempt < max_retries - 1:
                    time.sleep(5)
                    continue
                return []
            except openai.RateLimitError as e:
                self.logger.warning(f"Rate limit: {e}")
                wait_time = 10 * (attempt + 1)
                self.logger.info(f"Waiting {wait_time}s...")
                time.sleep(wait_time)
            except Exception as e:
                err_str = str(e)
                # If response was returned as string (malformed API response)
                if isinstance(e, str) or (hasattr(e, 'args') and e.args and isinstance(e.args[0], str) and 'choices' in e.args[0]):
                    self.logger.warning(f"API returned unexpected format, retrying...")
                else:
                    self.logger.error(f"API error: {err_str[:100]}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                return []

        return []

    def extract_from_document(
        self,
        processed_doc: Dict,
        output_dir: str = None
    ) -> List[Dict]:
        """
        Extract relations from a document

        Args:
            processed_doc: Processed document with chunks
            output_dir: Optional output directory

        Returns:
            List of extracted triples
        """
        if output_dir is None:
            output_dir = self.config.extracted_triples_dir

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        title = processed_doc['title']
        chunks = processed_doc.get('chunks', [])

        self.logger.info(f"Extracting from: {title} ({len(chunks)} chunks)")

        all_triples = []

        for i, chunk in enumerate(chunks):
            # Progress logging
            if len(chunks) > 5 and (i % max(1, len(chunks)//5) == 0):
                self.logger.info(f"  Progress: {i}/{len(chunks)} ({i/len(chunks)*100:.0f}%)")

            triples = self.extract_from_chunk(
                chunk['text'],
                title,
                chunk['chunk_id']
            )
            all_triples.extend(triples)

            # Polite delay
            time.sleep(1)

        # Save document results
        safe_title = self._sanitize_name(title)
        doc_file = output_path / f"{safe_title}_triples.json"
        with open(doc_file, 'w', encoding='utf-8') as f:
            json.dump(all_triples, f, ensure_ascii=False, indent=2)

        self.logger.info(f"  Completed: {len(all_triples)} triples extracted")
        return all_triples

    def extract_all(
        self,
        processed_docs: List[Dict],
        output_file: str = None
    ) -> List[Dict]:
        """
        Extract relations from all documents

        Args:
            processed_docs: List of processed documents
            output_file: Optional output file path

        Returns:
            All extracted triples
        """
        if output_file is None:
            output_file = str(Path(self.config.extracted_triples_dir) / "all_llm_triples.json")

        self.logger.info(f"Starting extraction from {len(processed_docs)} documents")
        self.logger.warning("This step calls external LLM API and may incur costs")

        all_triples = []
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        for i, doc in enumerate(processed_docs, 1):
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"Document {i}/{len(processed_docs)}: {doc['title']}")
            self.logger.info('='*60)

            doc_triples = self.extract_from_document(doc)
            all_triples.extend(doc_triples)

            # Save intermediate results
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(all_triples, f, ensure_ascii=False, indent=2)

            # Delay between documents
            if i < len(processed_docs):
                time.sleep(3)

        self.logger.info(f"\nExtraction complete: {len(all_triples)} total triples")
        self.logger.info(f"Saved to: {output_file}")
        return all_triples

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
    extractor = RelationExtractor(config)

    # Load a test document
    docs_file = Path(config.processed_text_dir) / "processed_documents.json"
    if docs_file.exists():
        with open(docs_file, 'r', encoding='utf-8') as f:
            docs = json.load(f)

        if docs:
            triples = extractor.extract_from_document(docs[0])
            print(f"\nExtracted {len(triples)} triples")
            for t in triples[:5]:
                print(f"  {t['subject']} -[{t['predicate_mapped']}]-> {t['object']}")
