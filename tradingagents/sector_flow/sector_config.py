"""
Sector flow configuration.

Defines the sector universe, equity screen candidates, and scoring weights.
"""

from dataclasses import dataclass, field
from typing import Dict, List

# Primary sector ETFs covering major market segments
DEFAULT_SECTORS: List[str] = [
    "XLK",  # Technology
    "XLV",  # Healthcare
    "XLF",  # Financials
    "XLE",  # Energy
    "XLY",  # Consumer Discretionary
    "XLP",  # Consumer Staples
    "XLI",  # Industrials
    "XLB",  # Materials
    "XLRE", # Real Estate
    "XLC",  # Communication Services
    "XBI",  # Biotech/Pharma
    "SMH",  # Semiconductors ( thematic)
    "ARKK", # Innovation ( thematic)
]

# Sector → index fund holdings (fallback when live holdings unavailable)
# These are top holdings by weight — used for equity screen candidates
SECTOR_HOLDINGS: Dict[str, List[str]] = {
    "XLK":   ["AAPL", "MSFT", "NVDA", "AVGO", "ORCL", "CRM", "AMD", "CSCO"],
    "XLV":   ["LLY", "UNH", "JNJ", "PFE", "ABBV", "MRK", "TMO", "ABT"],
    "XLF":   ["JPM", "BAC", "WFC", "GS", "MS", "C", "BLK", "AXP"],
    "XLE":   ["XOM", "CVX", "COP", "SLB", "EOG", "MPC", "PXD", "VLO"],
    "XLY":   ["AMZN", "TSLA", "HD", "BKNG", "NKE", "LOW", "MAR", "GM"],
    "XLP":   ["PG", "KO", "PEP", "WMT", "PM", "MO", "COST", "MDLZ"],
    "XLI":   ["HON", "CAT", "UPS", "RTX", "LMT", "BA", "DE", "MMM"],
    "XLB":   ["LIN", "SHW", "APD", "ECL", "NEM", "FCX", "NUE", "DOW"],
    "XLRE":  ["PLD", "AMT", "EQIX", "PSA", "SPG", "CCI", "WELL", "DLR"],
    "XLC":   ["META", "GOOGL", "NFLX", "TMUS", "EA", "CHTR", "LYV", "WBD"],
    "XBI":   ["REGN", "VRTX", "MRNA", "BIIB", "BMY", "AMGN", "GILD", "IQV"],
    "SMH":   ["NVDA", "TSM", "ASML", "AMAT", "LRCX", "KLAC", "TER", "INDI"],
    "ARKK":  ["COIN", "PLTR", "SQ", "HOOD", "RBLX", "PATH", "SOFI", "ABNB"],
}

# Sector display names for reporting
SECTOR_NAMES: Dict[str, str] = {
    "XLK":   "Technology",
    "XLV":   "Healthcare",
    "XLF":   "Financials",
    "XLE":   "Energy",
    "XLY":   "Consumer Discretionary",
    "XLP":   "Consumer Staples",
    "XLI":   "Industrials",
    "XLB":   "Materials",
    "XLRE":  "Real Estate",
    "XLC":   "Communication Services",
    "XBI":   "Biotech/Pharma",
    "SMH":   "Semiconductors",
    "ARKK":  "Innovation / Disruptive Tech",
}

# How many top rotated sectors to drill into with equity screen
DEFAULT_TOP_N_SECTORS = 2

# How many equity candidates per selected sector
DEFAULT_CANDIDATES_PER_SECTOR = 5


@dataclass
class SectorFlowConfig:
    """Configuration for the two-step sector→equity flow."""

    # Sector ETFs to scan
    sectors: List[str] = field(default_factory=lambda: DEFAULT_SECTORS.copy())

    # Number of rotated sectors to follow up on
    top_n_sectors: int = DEFAULT_TOP_N_SECTORS

    # Candidates per sector (top holdings by default)
    candidates_per_sector: int = DEFAULT_CANDIDATES_PER_SECTOR

    # Use static holdings map instead of live ETF holdings lookup
    use_static_holdings: bool = True

    # Scoring weight keys (future: make configurable)
    # score_weights: Dict[str, float] = field(default_factory=lambda: {
    #     "momentum": 0.3,
    #     "trend": 0.25,
    #     "sentiment": 0.25,
    #     "fundamentals": 0.2,
    # })

    def get_candidates_for_sector(self, sector_etf: str) -> List[str]:
        """Get equity candidates for a sector ETF."""
        return SECTOR_HOLDINGS.get(sector_etf, [])[: self.candidates_per_sector]

    def all_candidates(self) -> List[str]:
        """Get all equity candidates across all sectors."""
        candidates = []
        seen = set()
        for sector in self.sectors:
            for ticker in self.get_candidates_for_sector(sector):
                if ticker not in seen:
                    seen.add(ticker)
                    candidates.append(ticker)
        return candidates
