"""
Equity screen: drills into individual equities from selected sectors.

Stage 2 of the sector→equity flow.
Takes top rotated sectors from sector scan, runs TradingAgents on top holdings.
"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from .sector_config import SectorFlowConfig
from .sector_scanner import SectorResult, SectorScanReport

logger = logging.getLogger(__name__)


@dataclass
class EquityResult:
    """Result for a single equity candidate scan."""
    ticker: str
    sector_etf: str
    sector_name: str
    conviction_score: float
    signal: str
    market_report: str
    fundamentals_report: str
    news_report: str
    sentiment_report: str
    error: Optional[str] = None

    def to_markdown(self) -> str:
        lines = [
            f"### {self.ticker} [{self.sector_name}]",
            f"**Signal:** {self.signal} | **Conviction:** {self.conviction_score:.2f}",
            f"### Market Analysis\n{self.market_report or '_no data_'}",
            f"### Fundamentals\n{self.fundamentals_report or '_no data_'}",
            f"### News\n{self.news_report or '_no data_'}",
            f"### Sentiment\n{self.sentiment_report or '_no data_'}",
        ]
        return "\n\n".join(lines)


@dataclass
class EquityScreenReport:
    """Aggregated report for equity drill-down."""
    results: List[EquityResult]
    sector_scan: SectorScanReport  # keep reference to parent scan
    trade_date: str
    scanned_at: str

    @property
    def ranked_equities(self) -> List[EquityResult]:
        return sorted(self.results, key=lambda r: r.conviction_score, reverse=True)

    @property
    def watchlist(self) -> List[EquityResult]:
        """Top BUY-signaled equities across all sectors."""
        return [
            r for r in self.ranked_equities
            if r.signal in ("BUY", "STRONG BUY")
        ]

    def to_markdown(self) -> str:
        lines = [
            f"# Equity Screen Report — {self.trade_date}",
            f"_Scanned at: {self.scanned_at}_\n",
            "",
            "## Sector Summary",
            self.sector_scan.to_markdown(),
            "",
            "## Equity Watchlist",
        ]
        if self.watchlist:
            lines.append("")
            lines.append("| Ticker | Sector | Signal | Conviction |")
            lines.append("|---|---|---|---:|")
            for r in self.watchlist:
                lines.append(
                    f"| {r.ticker} | {r.sector_name} | {r.signal} | {r.conviction_score:.2f} |"
                )
        else:
            lines.append("_No BUY signals in this screen._")
        lines.append("")
        # Detail sections for all results
        for r in self.ranked_equities:
            lines.append(r.to_markdown())
        return "\n\n".join(lines)


def _run_single_equity(
    ticker: str,
    sector_etf: str,
    sector_name: str,
    trade_date: str,
    config: SectorFlowConfig,
    parallel: bool = True,
) -> EquityResult:
    """Run TradingAgents for a single equity."""
    from tradingagents.graph.trading_graph import TradingAgentsGraph
    from tradingagents.default_config import DEFAULT_CONFIG

    ta_config = DEFAULT_CONFIG.copy()
    ta_config["parallel_analysts"] = parallel

    try:
        ta = TradingAgentsGraph(
            selected_analysts=["market", "fundamentals", "news"],
            debug=False,
            config=ta_config,
        )
        state, final_decision = ta.propagate(ticker, trade_date)

        text = final_decision.upper()
        if "BUY" in text:
            signal = "BUY"
        elif "SELL" in text:
            signal = "SELL"
        else:
            signal = "HOLD"
        score = 0.85 if "STRONG" in text or "HIGH" in text else (
            0.65 if "BUY" in text else (
                0.25 if "SELL" in text else 0.45
            )
        )

        return EquityResult(
            ticker=ticker,
            sector_etf=sector_etf,
            sector_name=sector_name,
            conviction_score=score,
            signal=signal,
            market_report=state.get("market_report", ""),
            fundamentals_report=state.get("fundamentals_report", ""),
            news_report=state.get("news_report", ""),
            sentiment_report=state.get("sentiment_report", ""),
        )
    except Exception as e:
        logger.warning("Equity scan failed for %s: %s", ticker, e)
        return EquityResult(
            ticker=ticker,
            sector_etf=sector_etf,
            sector_name=sector_name,
            conviction_score=0.0,
            signal="HOLD",
            market_report="",
            fundamentals_report="",
            news_report="",
            sentiment_report="",
            error=str(e),
        )


class EquityScreen:
    """Drills from top rotated sectors into individual equity candidates."""

    def __init__(
        self,
        config: Optional[SectorFlowConfig] = None,
        max_workers: int = 4,
        parallel_analysts: bool = True,
    ):
        self.config = config or SectorFlowConfig()
        self.max_workers = max_workers
        self.parallel_analysts = parallel_analysts

    def screen(
        self,
        sector_scan: SectorScanReport,
        top_n: Optional[int] = None,
        candidates_per_sector: Optional[int] = None,
        trade_date: Optional[str] = None,
    ) -> EquityScreenReport:
        """Run equity scans for top rotated sectors.

        Args:
            sector_scan: Output from SectorScanner.scan()
            top_n: Number of top sectors to follow up on
            candidates_per_sector: How many candidates per sector
            trade_date: Date string yyyy-mm-dd
        """
        trade_date = trade_date or datetime.now().strftime("%Y-%m-%d")
        scanned_at = datetime.now().isoformat()
        top_n = top_n or self.config.top_n_sectors
        candidates_per_sector = (
            candidates_per_sector or self.config.candidates_per_sector
        )

        top_sector_results = sector_scan.ranked_sectors[:top_n]
        tasks: List[Tuple[str, str, str]] = []  # (ticker, sector_etf, sector_name)

        for sector_res in top_sector_results:
            tickers = self.config.get_candidates_for_sector(sector_res.ticker)[
                :candidates_per_sector
            ]
            for ticker in tickers:
                tasks.append((ticker, sector_res.ticker, sector_res.sector_name))

        results: List[EquityResult] = []
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(
                    _run_single_equity,
                    ticker,
                    sector_etf,
                    sector_name,
                    trade_date,
                    self.config,
                    self.parallel_analysts,
                ): ticker
                for ticker, sector_etf, sector_name in tasks
            }

            for future in as_completed(futures):
                result = future.result()
                results.append(result)
                logger.info(
                    "Equity screen complete: %s [%s] → %s (%.2f)",
                    result.ticker,
                    result.sector_etf,
                    result.signal,
                    result.conviction_score,
                )

        return EquityScreenReport(
            results=results,
            sector_scan=sector_scan,
            trade_date=trade_date,
            scanned_at=scanned_at,
        )
