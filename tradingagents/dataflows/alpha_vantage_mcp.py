"""
Alpha Vantage MCP (Model Context Protocol) dataflow client.

Provides market data via the Alpha Vantage MCP server, which exposes
financial data tools (TIME_SERIES_DAILY, RSI, NEWS_SENTIMENT, etc.)
via the MCP protocol over HTTP.

MCP server URL: https://mcp.alphavantage.co/mcp
Auth: apikey query parameter (reuses ALPHA_VANTAGE_API_KEY env var).
"""

import os
import json
import requests
from typing import Any, Dict, Optional


MCP_BASE_URL = "https://mcp.alphavantage.co/mcp"

# Map our internal method names to MCP tool names
MCP_TOOL_MAP = {
    "get_stock_data": "TIME_SERIES_DAILY",
    "get_indicators": "RSI",  # fallback — specific indicators use their own tools
    "get_news": "NEWS_SENTIMENT",
    "get_global_news": "NEWS_SENTIMENT",
    "get_insider_transactions": "INSIDER_TRANSACTIONS",
    "get_fundamentals": "COMPANY_OVERVIEW",
    "get_balance_sheet": "BALANCE_SHEET",
    "get_cashflow": "CASH_FLOW",
    "get_income_statement": "INCOME_STATEMENT",
}


def _mcp_call(tool_name: str, arguments: Dict[str, Any], api_key: str) -> Any:
    """Call the Alpha Vantage MCP server with a tool call."""
    response = requests.post(
        MCP_BASE_URL,
        params={"apikey": api_key},
        json={"tool_name": tool_name, "arguments": arguments},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def _get_api_key() -> str:
    key = os.environ.get("ALPHA_VANTAGE_API_KEY") or os.environ.get("ALPHA_VANTAGE_MCP_API_KEY")
    if not key:
        raise ValueError(
            "ALPHA_VANTAGE_API_KEY or ALPHA_VANTAGE_MCP_API_KEY environment variable not set. "
            "Get a free key at https://www.alphavantage.co/support/#api-key"
        )
    return key


# ---------------------------------------------------------------------------
# Stock data
# ---------------------------------------------------------------------------

def get_stock(symbol: str, outputsize: str = "compact") -> Dict[str, Any]:
    """OHLCV daily time series via MCP (TIME_SERIES_DAILY)."""
    key = _get_api_key()
    return _mcp_call("TIME_SERIES_DAILY", {"symbol": symbol, "outputsize": outputsize}, key)


# ---------------------------------------------------------------------------
# Technical indicators (RSI used as generic; specific ones via extra params)
# ---------------------------------------------------------------------------

def get_indicator(symbol: str, indicator: str, **kwargs) -> Dict[str, Any]:
    """Any single indicator via MCP. e.g. indicator='RSI', period=14."""
    key = _get_api_key()
    params = {"symbol": symbol, "indicator": indicator}
    params.update(kwargs)
    return _mcp_call(indicator, params, key)


# ---------------------------------------------------------------------------
# Fundamentals
# ---------------------------------------------------------------------------

def get_fundamentals(symbol: str) -> Dict[str, Any]:
    """Company overview via MCP (COMPANY_OVERVIEW)."""
    key = _get_api_key()
    return _mcp_call("COMPANY_OVERVIEW", {"symbol": symbol}, key)


def get_balance_sheet(symbol: str) -> Dict[str, Any]:
    key = _get_api_key()
    return _mcp_call("BALANCE_SHEET", {"symbol": symbol}, key)


def get_cashflow(symbol: str) -> Dict[str, Any]:
    key = _get_api_key()
    return _mcp_call("CASH_FLOW", {"symbol": symbol}, key)


def get_income_statement(symbol: str) -> Dict[str, Any]:
    key = _get_api_key()
    return _mcp_call("INCOME_STATEMENT", {"symbol": symbol}, key)


def get_insider_transactions(symbol: str) -> Dict[str, Any]:
    key = _get_api_key()
    return _mcp_call("INSIDER_TRANSACTIONS", {"symbol": symbol}, key)


# ---------------------------------------------------------------------------
# News
# ---------------------------------------------------------------------------

def get_news(
    ticker: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 50,
) -> Dict[str, Any]:
    """Market news & sentiment via MCP (NEWS_SENTIMENT), ticker-filtered."""
    key = _get_api_key()
    params = {"tickers": ticker, "limit": str(limit)}
    if start_date:
        params["time_from"] = start_date.replace("-", "")
    if end_date:
        params["time_to"] = end_date.replace("-", "")
    return _mcp_call("NEWS_SENTIMENT", params, key)


def get_global_news(
    curr_date: Optional[str] = None,
    look_back_days: int = 7,
    limit: int = 50,
) -> Dict[str, Any]:
    """Global market news via MCP (NEWS_SENTIMENT), no ticker filter."""
    key = _get_api_key()
    params = {
        "topics": "financial_markets,economy_macro,economy_monetary",
        "limit": str(limit),
    }
    if curr_date:
        params["time_to"] = curr_date.replace("-", "")
    return _mcp_call("NEWS_SENTIMENT", params, key)
