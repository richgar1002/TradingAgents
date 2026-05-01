"""
TradingAgents Sector Flow — Two-step sector rotation → equity discovery.

Stage 1: Scan sector ETF universe in parallel, identify rotated sectors
Stage 2: Drill into top sectors, screen individual equity candidates

Usage:
    from tradingagents.sector_flow import run_sector_flow, SectorFlowConfig

    # Simple run
    result = run_sector_flow("2026-05-01")
    print(result.to_markdown())

    # Custom sector universe
    config = SectorFlowConfig(sectors=["XLK", "XLV", "XLF"])
    result = run_sector_flow("2026-05-01", config=config, skip_equity_screen=False)

    # Two-step flow with full control
    from tradingagents.sector_flow import TwoStepFlow, SectorFlowConfig

    config = SectorFlowConfig(top_n_sectors=2, candidates_per_sector=6)
    flow = TwoStepFlow(config=config)
    result = flow.run(trade_date="2026-05-01", min_buy_score=0.60)
"""

from .sector_config import (
    SectorFlowConfig,
    DEFAULT_SECTORS,
    SECTOR_HOLDINGS,
    SECTOR_NAMES,
)
from .sector_scanner import (
    SectorScanner,
    SectorScanReport,
    SectorResult,
)
from .equity_screen import (
    EquityScreen,
    EquityScreenReport,
    EquityResult,
)
from .flow import (
    TwoStepFlow,
    SectorFlowResult,
    run_sector_flow,
)

__all__ = [
    # Config
    "SectorFlowConfig",
    "DEFAULT_SECTORS",
    "SECTOR_HOLDINGS",
    "SECTOR_NAMES",
    # Stage 1
    "SectorScanner",
    "SectorScanReport",
    "SectorResult",
    # Stage 2
    "EquityScreen",
    "EquityScreenReport",
    "EquityResult",
    # Orchestrator
    "TwoStepFlow",
    "SectorFlowResult",
    "run_sector_flow",
]
