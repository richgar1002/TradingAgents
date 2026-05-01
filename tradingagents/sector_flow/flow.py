"""
Two-step sector→equity workflow orchestrator.

Step 1: SectorScanner — scan sector ETF universe, identify rotated sectors
Step 2: EquityScreen  — drill into top rotated sectors, find equity candidates

Usage:
    from tradingagents.sector_flow import run_sector_flow

    report = run_sector_flow("2026-05-01")
    print(report.to_markdown())
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from .sector_config import SectorFlowConfig
from .sector_scanner import SectorScanner, SectorScanReport
from .equity_screen import EquityScreen, EquityScreenReport

logger = logging.getLogger(__name__)

__all__ = [
    "SectorFlowConfig",
    "SectorScanner",
    "SectorScanReport",
    "SectorResult",
    "EquityScreen",
    "EquityScreenReport",
    "EquityResult",
    "run_sector_flow",
    "TwoStepFlow",
]


@dataclass
class SectorFlowResult:
    """Combined result from the full two-step sector→equity flow."""
    sector_scan: SectorScanReport
    equity_screen: Optional[EquityScreenReport]
    trade_date: str
    completed_at: str

    def to_markdown(self) -> str:
        sections = [
            f"# Sector→Equity Flow Report — {self.trade_date}",
            f"_Completed at: {self.completed_at}_\n",
            "",
            "## Stage 1: Sector Scan",
            self.sector_scan.to_markdown(),
        ]
        if self.equity_screen:
            sections += [
                "",
                "## Stage 2: Equity Drill-Down",
                self.equity_screen.to_markdown(),
            ]
        return "\n\n".join(sections)


class TwoStepFlow:
    """Two-step sector rotation → equity discovery workflow.

    Step 1 runs a parallel scan across all sector ETFs.
    Step 2 is conditional — it only runs if the sector scan shows
    clearly rotated sectors (not all HOLD/HOLD).

    Args:
        config: SectorFlowConfig defining universe and thresholds
        scanner_max_workers: parallel sector scans (keep <= 4 to avoid API limits)
        screen_max_workers: parallel equity scans (keep <= 4)
        parallel_analysts: pass through to TradingAgents parallel mode
    """

    def __init__(
        self,
        config: Optional[SectorFlowConfig] = None,
        scanner_max_workers: int = 4,
        screen_max_workers: int = 4,
        parallel_analysts: bool = True,
    ):
        self.config = config or SectorFlowConfig()
        self.scanner = SectorScanner(
            config=self.config,
            max_workers=scanner_max_workers,
            parallel_analysts=parallel_analysts,
        )
        self.screen = EquityScreen(
            config=self.config,
            max_workers=screen_max_workers,
            parallel_analysts=parallel_analysts,
        )

    def run(
        self,
        trade_date: Optional[str] = None,
        skip_equity_screen: bool = False,
        min_buy_score: float = 0.60,
    ) -> SectorFlowResult:
        """Execute the full two-step flow.

        Args:
            trade_date: yyyy-mm-dd date string. Defaults to today.
            skip_equity_screen: If True, stops after sector scan.
            min_buy_score: Minimum sector conviction score to trigger equity screen.
                Sectors below this are skipped in stage 2.
        """
        import traceback

        trade_date = trade_date or datetime.now().strftime("%Y-%m-%d")

        # Stage 1: sector scan
        logger.info("Starting sector scan for %s", trade_date)
        sector_scan = self.scanner.scan(trade_date=trade_date)

        # Check for clearly rotated sectors
        buy_sectors = [
            r for r in sector_scan.ranked_sectors
            if r.signal == "BUY" and r.conviction_score >= min_buy_score
        ]

        equity_screen: Optional[EquityScreenReport] = None

        if not skip_equity_screen and buy_sectors:
            logger.info(
                "Sector scan found %d rotated sectors — proceeding to equity screen",
                len(buy_sectors),
            )
            try:
                equity_screen = self.screen.screen(
                    sector_scan=sector_scan,
                    trade_date=trade_date,
                )
            except Exception as e:
                logger.error("Equity screen failed: %s\n%s", e, traceback.format_exc())
                equity_screen = None
        else:
            logger.info(
                "No clearly rotated sectors (min_buy_score=%.2f) — skipping equity screen",
                min_buy_score,
            )

        return SectorFlowResult(
            sector_scan=sector_scan,
            equity_screen=equity_screen,
            trade_date=trade_date,
            completed_at=datetime.now().isoformat(),
        )


def run_sector_flow(
    trade_date: Optional[str] = None,
    sectors: Optional[List[str]] = None,
    config: Optional[SectorFlowConfig] = None,
    skip_equity_screen: bool = False,
    min_buy_score: float = 0.60,
) -> SectorFlowResult:
    """Convenience function to run the full two-step flow.

    Args:
        trade_date: yyyy-mm-dd. Defaults to today.
        sectors: Override sector universe.
        config: Override default config.
        skip_equity_screen: Stop after sector scan.
        min_buy_score: Minimum sector conviction to trigger equity drill-down.
    """
    # Build config with optional overrides
    flow_config = config or SectorFlowConfig()
    if sectors:
        flow_config.sectors = sectors

    flow = TwoStepFlow(config=flow_config)
    return flow.run(
        trade_date=trade_date,
        skip_equity_screen=skip_equity_screen,
        min_buy_score=min_buy_score,
    )
