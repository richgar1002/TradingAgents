#!/usr/bin/env python3
"""
Sector Flow CLI — run the two-step sector rotation → equity discovery workflow.

Usage:
    # Stage 1 only (sector scan)
    python scripts/run_sector_flow.py --date 2026-05-01 --stage1-only

    # Full two-step flow
    python scripts/run_sector_flow.py --date 2026-05-01 --top-sectors 2 --candidates 5

    # Custom sector universe
    python scripts/run_sector_flow.py --sectors XLK,XLV,XLF --date 2026-05-01

    # With OpenAI / any LLM (uses OPENAI_API_KEY etc.)
    python scripts/run_sector_flow.py --date 2026-05-01 --parallel

Environment variables:
    OPENAI_API_KEY, ANTHROPIC_API_KEY, etc. — standard TradingAgents env
    ALPHA_VANTAGE_API_KEY — for Alpha Vantage data (optional)
"""

import argparse
import logging
import sys
from datetime import datetime

# Load .env before any tradingagents imports
from dotenv import load_dotenv
load_dotenv()
load_dotenv(".env.enterprise", override=False)

from tradingagents.sector_flow import (
    run_sector_flow,
    SectorFlowConfig,
    TwoStepFlow,
)
from tradingagents.default_config import DEFAULT_CONFIG


def main():
    parser = argparse.ArgumentParser(description="TradingAgents Sector Flow CLI")
    parser.add_argument(
        "--date", "-d", default=None,
        help="Trade date (yyyy-mm-dd). Defaults to today.",
    )
    parser.add_argument(
        "--sectors",
        default=None,
        help="Comma-separated sector ETF list. Defaults to full universe.",
    )
    parser.add_argument(
        "--top-sectors", "-n", type=int, default=2,
        help="Number of top rotated sectors to drill into (default: 2).",
    )
    parser.add_argument(
        "--candidates", "-c", type=int, default=5,
        help="Equity candidates per sector (default: 5).",
    )
    parser.add_argument(
        "--stage1-only", action="store_true",
        help="Run sector scan only — skip equity drill-down.",
    )
    parser.add_argument(
        "--min-buy-score", type=float, default=0.60,
        help="Minimum sector BUY conviction to trigger equity screen (default: 0.60).",
    )
    parser.add_argument(
        "--workers", "-w", type=int, default=4,
        help="Max parallel sector scans (default: 4).",
    )
    parser.add_argument(
        "--no-parallel", action="store_true",
        help="Disable parallel analyst mode (slower but sequential semantics).",
    )
    parser.add_argument(
        "--output", "-o",
        help="Write markdown report to file.",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="Enable debug logging.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )

    # Build config
    sectors = [s.strip().upper() for s in args.sectors.split(",")] if args.sectors else None
    config = SectorFlowConfig(
        sectors=sectors or [],
        top_n_sectors=args.top_sectors,
        candidates_per_sector=args.candidates,
    )

    # Run flow
    print(f"🚀 Sector Flow — {args.date or 'today'} — parallel={not args.no_parallel}", file=sys.stderr)
    print(f"   Sectors: {config.sectors}", file=sys.stderr)
    print(f"   Stage 1 only: {args.stage1_only}", file=sys.stderr)

    result = run_sector_flow(
        trade_date=args.date,
        config=config,
        skip_equity_screen=args.stage1_only,
        min_buy_score=args.min_buy_score,
    )

    # Render report
    report = result.to_markdown()

    if args.output:
        with open(args.output, "w") as f:
            f.write(report)
        print(f"\n📄 Report written to {args.output}", file=sys.stderr)
    else:
        print("\n" + "=" * 80)
        print(report)
        print("=" * 80)

    # Summary to stderr
    sector_scan = result.sector_scan
    top_sector = sector_scan.ranked_sectors[0] if sector_scan.ranked_sectors else None
    print(
        f"\n✅ Flow complete — Scanned {len(config.sectors)} sectors, "
        f"Top sector: {top_sector.ticker if top_sector else 'none'} → {top_sector.signal if top_sector else '-'} "
        f"({top_sector.conviction_score if top_sector else 0:.2f})",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
