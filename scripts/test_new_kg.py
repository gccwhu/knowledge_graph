#!/usr/bin/env python3
"""
Test script for Knowledge Graph Builder
Validates imports, configuration, and basic functionality
"""

import sys
from pathlib import Path

# Add current directory to path for kg_builder imports
sys.path.insert(0, str(Path(__file__).parent))

def test_imports():
    """Test all module imports"""
    print("="*70)
    print("Testing imports...")
    print("="*70)

    errors = []

    modules = [
        ("kg_builder.config", "KGConfig"),
        ("kg_builder.utils.logger", "get_logger"),
        ("kg_builder.utils.helpers", "save_json"),
        ("kg_builder.crawlers.wikipedia", "WikipediaCrawler"),
        ("kg_builder.processors.text_processor", "TextProcessor"),
        ("kg_builder.nlp.ner", "NERProcessor"),
        ("kg_builder.nlp.entity_merger", "EntityMerger"),
        ("kg_builder.nlp.relation_extractor", "RelationExtractor"),
        ("kg_builder.fusion.deduplicator", "TripleDeduplicator"),
        ("kg_builder.fusion.kg_merger", "KGMerger"),
        ("kg_builder.output.visualizer", "GraphVisualizer"),
        ("kg_builder.pipeline", "KnowledgeGraphPipeline"),
    ]

    successful = []
    failed = []

    for module_name, class_name in modules:
        try:
            module = __import__(module_name, fromlist=[class_name])
            cls = getattr(module, class_name)
            print(f"  [OK] {module_name}.{class_name}")
            successful.append((module_name, class_name))
        except ImportError as e:
            # Check if it's an optional dependency
            if "No module named" in str(e):
                missing_module = str(e).split("'")[1] if "'" in str(e) else str(e)[:30]
                print(f"  [SKIP] {module_name}.{class_name} (missing: {missing_module})")
                errors.append((module_name, class_name, str(e)))
            else:
                print(f"  [FAIL] {module_name}.{class_name}: {str(e)[:60]}")
                errors.append((module_name, class_name, str(e)))
            failed.append((module_name, class_name, str(e)))
        except Exception as e:
            print(f"  [FAIL] {module_name}.{class_name}: {str(e)[:60]}")
            errors.append((module_name, class_name, str(e)))
            failed.append((module_name, class_name, str(e)))

    print(f"\nImport summary: {len(successful)}/{len(modules)} successful")
    return len(errors) == 0


def test_config():
    """Test configuration loading and validation"""
    print("\n" + "="*70)
    print("Testing configuration...")
    print("="*70)

    try:
        from kg_builder.config import KGConfig

        # Test with default
        config = KGConfig()
        print("  ✓ Default config loaded")

        # Test validation
        config._validate()
        print("  [OK] Config validation passed")

        # Test directory creation
        config.ensure_directories()
        print("  [OK] Directories created")

        # Check API key
        if config.api_key in ["your-key-here", "YOUR_api_key_HERE"]:
            print("  [WARN] api_key not set (LLM features will fail)")
        else:
            print("  [OK] API key configured")

        print(f"\n  Pages to crawl: {len(config.wikipedia_pages)}")
        print(f"  Chunk size: {config.chunk_size}")
        print(f"  LLM model: {config.llm_model}")

        return True

    except Exception as e:
        print(f"  ✗ Config error: {e}")
        return False


def test_pipeline_initialization():
    """Test pipeline component initialization (without running)"""
    print("\n" + "="*70)
    print("Testing pipeline initialization...")
    print("="*70)

    try:
        from kg_builder.config import KGConfig
        from kg_builder.pipeline import KnowledgeGraphPipeline

        # Load config
        config = KGConfig()
        print("  ✓ Config loaded")

        # Initialize pipeline (doesn't run, just creates objects)
        # This will test that all dependencies are available
        print("  Initializing pipeline (this may load spacy model)...")
        pipeline = KnowledgeGraphPipeline(config)
        print("  ✓ Pipeline initialized successfully")

        # List components
        components = [
            ('crawler', pipeline.crawler),
            ('text_processor', pipeline.text_processor),
            ('ner_processor', pipeline.ner_processor),
            ('entity_merger', pipeline.entity_merger),
            ('relation_extractor', pipeline.relation_extractor),
            ('deduplicator', pipeline.deduplicator),
            ('kg_merger', pipeline.kg_merger),
            ('visualizer', pipeline.visualizer),
        ]

        print("\n  Pipeline components:")
        for name, component in components:
            print(f"    [OK] {name}: {component.__class__.__name__}")

        return True

    except ImportError as e:
        print(f"  ✗ Import error: {e}")
        print("  Make sure all dependencies are installed:")
        print("    pip install -r requirements.txt")
        print("    python -m spacy download en_core_web_lg")
        return False
    except Exception as e:
        print(f"  ✗ Initialization error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    print("\n" + "="*70)
    print("KNOWLEDGE GRAPH BUILDER - TEST SUITE")
    print("="*70 + "\n")

    results = []

    # Test 1: Imports
    imports_ok = test_imports()
    results.append(("Imports", imports_ok))

    # Test 2: Configuration
    config_ok = test_config()
    results.append(("Configuration", config_ok))

    # Test 3: Pipeline initialization
    pipeline_ok = test_pipeline_initialization()
    results.append(("Pipeline Init", pipeline_ok))

    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    for name, success in results:
        status = "[PASS]" if success else "[FAIL]"
        print(f"  {status}: {name}")

    all_passed = all(success for _, success in results)
    print("\n" + "="*70)

    if all_passed:
        print("All tests passed!")
        print("\nYou can now run:")
        print("  python main.py")
        return 0
    else:
        print("Some tests failed. Fix issues before running pipeline.")
        print("\nMissing dependencies? Run:")
        print("  pip install -r requirements.txt")
        print("  python -m spacy download en_core_web_lg")
        return 1


if __name__ == "__main__":
    sys.exit(main())
