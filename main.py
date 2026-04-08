#!/usr/bin/env python3
"""
Knowledge Graph Builder v2.0 - Main Entry Point

Usage:
    python main.py                    # Resume from existing artifacts
    python main.py --refresh           # Re-run everything
    python main.py --refresh ner coreference   # Re-run only specific phases
    python main.py --help

Phases: acquisition, processing, ner, coreference, relation,
        fusion, dedup, visualize
"""

import sys
import time
import argparse
from pathlib import Path

from kg_builder.utils.logger import setup_global_logging, get_logger
from kg_builder.pipeline import KnowledgeGraphPipeline, PipelinePhase

setup_global_logging(log_file="logs/kg_builder.log")
logger = get_logger(__name__)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Knowledge Graph Builder v2.0",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--refresh", "-r",
        nargs="*",
        default=None,
        metavar="PHASE",
        help=(
            "Re-run specified phase(s). With no arguments, refreshes all phases. "
            "Without this flag the pipeline resumes from existing artifacts."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show which phases would run without executing them.",
    )
    return parser.parse_args()


def plan_run(pipeline: KnowledgeGraphPipeline, force_refresh) -> dict:
    """Show what would run without executing."""
    plans = {}
    all_phases = PipelinePhase.all()

    if "all" in (force_refresh or []):
        refresh_set = set(all_phases)
    else:
        refresh_set = set(force_refresh or [])

    for phase in all_phases:
        skipped = phase not in refresh_set and pipeline._artifacts_exist(phase)
        plans[phase] = "SKIP" if skipped else "RUN"

    return plans


def main():
    args = parse_args()

    # Resolve force_refresh
    if args.refresh is None:
        force_refresh = None  # Resume: skip phases with existing artifacts
    elif len(args.refresh) == 0:
        force_refresh = {"all"}  # --refresh with no args = full refresh
    else:
        force_refresh = set(args.refresh)

    logger.info("=" * 70)
    logger.info("Knowledge Graph Builder v2.0")
    logger.info("=" * 70)

    try:
        from kg_builder.config import KGConfig
        from kg_builder.pipeline import PHASE_ARTIFACTS

        config = KGConfig.from_file("config.py")
        logger.info("  Configuration loaded and validated")

        config.ensure_directories()

        # Dry run — show plan
        if args.dry_run:
            pipeline = KnowledgeGraphPipeline(config)
            plans = plan_run(pipeline, force_refresh)
            logger.info("\nDry-run plan:")
            for phase, action in plans.items():
                artifacts = PHASE_ARTIFACTS.get(phase, [])
                exists = "EXISTS" if pipeline._artifacts_exist(phase) else "MISSING"
                logger.info(f"  [{action:4s}] {phase:15s}  ({exists})")
            logger.info(
                "\nRun without --dry-run to execute. "
                "Use --refresh [phase...] to force specific phases."
            )
            return 0

        pipeline = KnowledgeGraphPipeline(config)

        logger.info(f"\nPipeline mode: {'FULL REFRESH' if force_refresh == {'all'} else 'RESUME'}")
        if force_refresh and force_refresh != {"all"}:
            logger.info(f"Force-refresh phases: {', '.join(sorted(force_refresh))}")

        start_time = time.time()
        result = pipeline.run_full_pipeline(force_refresh=force_refresh or set())
        elapsed = time.time() - start_time

        # Report
        stats = result['statistics']
        skipped = result.get('phases_skipped', 0)

        logger.info("\n" + "=" * 70)
        logger.info("Results")
        logger.info("=" * 70)
        logger.info(f"  Execution time : {elapsed/60:.2f} minutes")
        logger.info(f"  Phases skipped  : {skipped}")
        logger.info(f"  Pages crawled   : {stats.get('pages_crawled', 0)}")
        logger.info(f"  NER entities    : {stats.get('total_entities_ner', 0)}")
        logger.info(f"  LLM triples     : {stats.get('llm_extracted_triples', 0)}")
        logger.info(f"  Final triples   : {stats.get('final_triples', 0)}")
        logger.info(f"  Unique entities : {stats.get('total_unique_entities', 0)}")
        logger.info(f"  SPARQL triples  : {stats.get('sparql_triples', 0)}")

        logger.info("\nGenerated files:")
        for f in result['output_files']:
            logger.info(f"  - {f}")

        generate_final_report(result)

        logger.info("\nNext steps:")
        logger.info("  1. Open 'knowledge_graph.html' in a web browser")
        logger.info("  2. Toggle 简略/完整 mode in the top-right corner")
        logger.info("  3. Use 'knowledge_graph.jsonld' for semantic web applications")

        return 0

    except ImportError as e:
        logger.error(f"\nImport error: {e}")
        logger.error("Make sure all dependencies are installed:")
        logger.error("  pip install -r requirements.txt")
        logger.error("  python -m spacy download en_core_web_lg")
        return 1
    except KeyboardInterrupt:
        logger.warning("\nPipeline interrupted by user (Ctrl+C)")
        return 130
    except Exception as e:
        logger.error(f"\nPipeline failed: {e}", exc_info=True)
        return 1


def generate_final_report(result: dict):
    """Write a human-readable statistics report."""
    stats = result.get('statistics', {})

    lines = [
        "=" * 70,
        "KNOWLEDGE GRAPH STATISTICS REPORT",
        "=" * 70,
        f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Execution time: {result.get('execution_time_seconds', 0)/60:.2f} minutes",
        f"Phases skipped: {result.get('phases_skipped', 0)}",
        "",
        "DATA SUMMARY",
        "-" * 70,
        f"Wikipedia pages crawled:     {stats.get('pages_crawled', 0):>6}",
        f"Documents processed:         {stats.get('documents_processed', 0):>6}",
        f"NER entities identified:    {stats.get('total_entities_ner', 0):>6}",
        "",
        "KNOWLEDGE GRAPH",
        "-" * 70,
        f"Final triples:               {stats.get('final_triples', 0):>6}",
        f"Unique entities:             {stats.get('total_unique_entities', 0):>6}",
        "",
        "DATA SOURCES",
        "-" * 70,
        f"From SPARQL (Wikidata):      {stats.get('sparql_triples', 0):>6}",
        f"From LLM extraction:         {stats.get('llm_triples', 0):>6}",
        "",
        "ENTITY TYPES (from NER)",
        "-" * 70,
    ]

    for etype, count in sorted(
            [(k, v) for k, v in stats.get('entity_types', {}).items() if k],
            key=lambda x: -x[1]
    )[:10]:
        lines.append(f"  {etype:15s}: {count:>6}")

    lines.extend(["", "TOP PREDICATES", "-" * 70])

    for pred, count in sorted(stats.get('predicates', {}).items(), key=lambda x: -x[1])[:15]:
        display = pred.replace('wdt:', '').replace('wd:', '')
        lines.append(f"  {display[:30]:30s}: {count:>6}")

    lines.extend(["", "=" * 70])

    report_file = "knowledge_graph_report.txt"
    Path(report_file).write_text('\n'.join(lines), encoding='utf-8')
    print('\n'.join(lines))
    logger.info(f"\nDetailed report saved: {report_file}")


if __name__ == "__main__":
    sys.exit(main())
