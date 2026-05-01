"""
Sector scanner: runs parallel TradingAgents analysis across a sector ETF universe.

Stage 1 of the sector→equity flow.
Outputs a ranked list of sectors by conviction score.
"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents.default_config import DEFAULT_CONFIG

from .sector_config import SectorFlowConfig, SECTOR_NAMES

logger = logging.getLogger(__name__)


@dataclass
class SectorResult:
    """Result for a single sector ETF scan."""
    ticker: str
    sector_name: str
    conviction_score: float
    signal: str  # "BUY" | "HOLD" | "SELL"
    market_report: str
    sentiment_report: str
    news_report: str
    fundamentals_report: str
    error: Optional[str] = None

    def to_markdown(self) -> str:
        """Render as a markdown section."""
        lines = [
            f"## {self.sector_name} ({self.ticker})",
            f"**Signal:** {self.signal} | **Conviction:** {self.conviction_score:.2f}",
            "",
            f"### Market Analysis\n{self.market_report or '_no data_'}",
            f"### Sentiment\n{self.sentiment_report or '_no data_'}",
            f"### News\n{self.news_report or '_no data_'}",
            f"### Fundamentals / ETF Data\n{self.fundamentals_report or '_no data_'}",
        ]
        return "\n\n".join(lines)


@dataclass
class SectorScanReport:
    """Aggregated report for a full sector scan."""
    results: List[SectorResult]
    trade_date: str
    scanned_at: str  # ISO timestamp

    @property
    def ranked_sectors(self) -> List[SectorResult]:
        """Sectors sorted by conviction score descending."""
        return sorted(self.results, key=lambda r: r.conviction_score, reverse=True)

    @property
    def top_sectors(self) -> List[SectorResult]:
        """Top N rotated sectors."""
        return self.ranked_sectors[: self._top_n]

    @property
    def _top_n(self) -> int:
        # Heuristic: grab top half if score spread is wide
        if not self.results:
            return 0
        scores = [r.conviction_score for r in self.results if r.error is None]
        if not scores:
            return 0
        return max(1, len(scores) // 2)

    def to_markdown(self) -> str:
        lines = [
            f"# Sector Scan Report — {self.trade_date}",
            f"_Scanned at: {self.scanned_at}_\n",
        ]
        # Summary table
        lines.append("| Sector | ETF | Signal | Conviction |")
        lines.append("|---|---|---|---:|")
        for r in self.ranked_sectors:
            lines.append(f"| {r.sector_name} | {r.ticker} | {r.signal} | {r.conviction_score:.2f} |")
        lines.append("")
        # Detail sections
        for r in self.top_sectors:
            lines.append(r.to_markdown())
        return "\n\n".join(lines)


def _score_signal(final_decision: str) -> Tuple[float, str]:
    """Extract conviction score (0–1) and signal label from decision string."""
    text = final_decision.upper()
    if "BUY" in text:
        signal = "BUY"
    elif "SELL" in text:
        signal = "SELL"
    else:
        signal = "HOLD"
    # Heuristic: look for confidence words
    if "STRONG BUY" in text or "HIGH CONFIDENCE" in text:
        score = 0.85
    elif "BUY" in text:
        score = 0.65
    elif "HOLD" in text:
        score = 0.45
    elif "SELL" in text:
        score = 0.25
    else:
        score = 0.50
    return score, signal


def _run_single_sector(
    sector_etf: str,
    trade_date: str,
    config: SectorFlowConfig,
    parallel: bool = True,
) -> SectorResult:
    """Run TradingAgents for a single sector ETF."""
    from datetime import datetime
    import traceback

    ta_config = DEFAULT_CONFIG.copy()
    ta_config["parallel_analysts"] = parallel

    try:
        ta = TradingAgentsGraph(
            selected_analysts=["market", "social", "news", "fundamentals"],
            debug=False,
            config=ta_config,
        )
        state, final_decision = ta.propagate(sector_etf, trade_date)
        score, signal = _score_signal(final_decision)

        return SectorResult(
            ticker=sector_etf,
            sector_name=SECTOR_NAMES.get(sector_etf, sector_etf),
            conviction_score=score,
            signal=signal,
            market_report=state.get("market_report", ""),
            sentiment_report=state.get("sentiment_report", ""),
            news_report=state.get("news_report", ""),
            fundamentals_report=state.get("fundamentals_report", ""),
        )
    except Exception as e:
        logger.warning("Sector scan failed for %s: %s", sector_etf, e)
        return SectorResult(
            ticker=sector_etf,
            sector_name=SECTOR_NAMES.get(sector_etf, sector_etf),
            conviction_score=0.0,
            signal="HOLD",
            market_report="",
            sentiment_report="",
            news_report="",
            fundamentals_report="",
            error=str(e),
        )


class SectorScanner:
    """Scans a universe of sector ETFs in parallel."""

    def __init__(
        self,
        config: Optional[SectorFlowConfig] = None,
        max_workers: int = 4,
        parallel_analysts: bool = True,
    ):
        self.config = config or SectorFlowConfig()
        self.max_workers = max_workers
        self.parallel_analysts = parallel_analysts

    def scan(
        self,
        sectors: Optional[List[str]] = None,
        trade_date: Optional[str] = None,
    ) -> SectorScanReport:
        """Run sector scans in parallel and return a ranked report.

        Args:
            sectors: List of sector ETF tickers. Defaults to config default universe.
            trade_date: Date string yyyy-mm-dd. Defaults to today.
        """
        from datetime import datetime

        sectors = sectors or self.config.sectors
        trade_date = trade_date or datetime.now().strftime("%Y-%m-%d")
        scanned_at = datetime.now().isoformat()

        results: List[SectorResult] = []

        # Fan out across sectors in parallel
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(
                    _run_single_sector,
                    sector_etf,
                    trade_date,
                    self.config,
                    self.parallel_analysts,
                ): sector_etf
                for sector_etf in sectors
            }

            for future in as_completed(futures):
                result = future.result()
                results.append(result)
                logger.info(
                    "Sector scan complete: %s → %s (%.2f)",
                    result.ticker,
                    result.signal,
                    result.conviction_score,
                )

        return SectorScanReport(
            results=results,
            trade_date=trade_date,
            scanned_at=scanned_at,
        )
