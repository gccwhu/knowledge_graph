"""
Knowledge Graph Builder - Wikipedia Crawler
Robust Wikipedia page crawler with disambiguation handling
"""

import json
import time
from pathlib import Path
from typing import List, Dict
import wikipedia

from kg_builder.config import KGConfig
from kg_builder.utils.logger import get_logger


logger = get_logger(__name__)


class WikipediaCrawler:
    """Wikipedia page crawler"""

    def __init__(self, config: KGConfig):
        """
        Initialize crawler

        Args:
            config: Configuration object
        """
        self.config = config
        self.logger = get_logger(self.__class__.__name__)

    def crawl_page(self, title: str) -> Dict:
        """
        Crawl a single Wikipedia page

        Args:
            title: Page title

        Returns:
            Dictionary with page data
        """
        try:
            self.logger.info(f"Crawling: {title}")
            page = wikipedia.page(title, auto_suggest=False)

            page_data = {
                "title": page.title,
                "url": page.url,
                "content": page.content,
                "summary": page.summary,
                "links": page.links[:100],
                "references": page.references[:50] if page.references else [],
                "categories": page.categories[:20] if hasattr(page, 'categories') else [],
                "crawled_at": time.strftime("%Y-%m-%d %H:%M:%S")
            }

            self.logger.info(f"  ✓ {len(page.content)} chars, {len(page.links)} links")
            return page_data

        except wikipedia.exceptions.PageError as e:
            self.logger.error(f"  ✗ Page does not exist: {title} - {e}")
            return None
        except wikipedia.exceptions.DisambiguationError as e:
            self.logger.warning(f"  ⚠ Disambiguation page: {title}")
            self.logger.info(f"     Options: {e.options[:3]}")
            # Try first option
            if e.options:
                return self._try_disambiguation_option(e.options[0], title)
            return None
        except Exception as e:
            self.logger.error(f"  ✗ Crawl failed: {title} - {str(e)[:100]}")
            return None

    def _try_disambiguation_option(self, option_title: str, original_title: str) -> Dict:
        """
        Try to crawl a disambiguation option

        Args:
            option_title: Option title to try
            original_title: Original search term

        Returns:
            Page data or None
        """
        try:
            self.logger.info(f"     Trying: {option_title}")
            time.sleep(1)  # Be polite
            page = wikipedia.page(option_title)
            page_data = {
                "title": page.title,
                "url": page.url,
                "content": page.content,
                "summary": page.summary,
                "links": page.links[:100],
                "references": page.references[:50] if page.references else [],
                "categories": page.categories[:20] if hasattr(page, 'categories') else [],
                "crawled_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "disambiguation_from": original_title
            }
            self.logger.info(f"    ✓ Success: {page.title}")
            return page_data
        except Exception as e:
            self.logger.error(f"    ✗ Failed: {option_title} - {str(e)[:50]}")
            return None

    def crawl(self) -> List[Dict]:
        """
        Crawl all configured Wikipedia pages

        Returns:
            List of page data dictionaries
        """
        self.logger.info(f"Starting crawl of {len(self.config.wikipedia_pages)} pages")

        pages_data = []
        output_dir = Path(self.config.raw_wikipedia_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for i, title in enumerate(self.config.wikipedia_pages, 1):
            self.logger.info(f"[{i}/{len(self.config.wikipedia_pages)}] {title}")

            page_data = self.crawl_page(title)

            if page_data:
                pages_data.append(page_data)

                # Save individual page
                safe_title = self._sanitize_filename(title)
                page_file = output_dir / f"{safe_title}.json"
                with open(page_file, 'w', encoding='utf-8') as f:
                    json.dump(page_data, f, ensure_ascii=False, indent=2)

            # Be polite: delay between requests
            if i < len(self.config.wikipedia_pages):
                time.sleep(self.config.crawl_delay)

        # Save metadata for all pages
        metadata_file = output_dir / "pages_metadata.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(pages_data, f, ensure_ascii=False, indent=2)

        self.logger.info(f"\nCrawl complete: {len(pages_data)}/{len(self.config.wikipedia_pages)} pages")
        return pages_data

    @staticmethod
    def _sanitize_filename(title: str) -> str:
        """
        Sanitize title for use as filename

        Args:
            title: Original title

        Returns:
            Safe filename
        """
        safe = title.replace(' ', '_').replace('/', '_')
        safe = safe.replace('?', '').replace('&', '').replace('=', '')
        safe = safe.replace('"', '').replace("'", '').replace('<', '').replace('>', '')
        return safe[:100]  # Limit length


if __name__ == "__main__":
    from kg_builder.config import KGConfig

    config = KGConfig()
    crawler = WikipediaCrawler(config)
    pages = crawler.crawl()

    print(f"\nCrawled {len(pages)} pages")
    for page in pages:
        print(f"  - {page['title']}: {len(page['content'])} chars")
