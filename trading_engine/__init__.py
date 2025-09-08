"""
Northern Lights Trading Engine

A sophisticated algorithmic trading engine implementing Order Block (OB) trading strategies
with real-time market data ingestion, advanced market structure analysis, and trade simulation.

This package provides:
- Real-time market data ingestion (Binance, TwelveData, CSV)
- Advanced market structure analysis (BOS/CHoCH detection)
- CVD (Cumulative Volume Delta) analysis
- Liquidity sweep detection with confidence scoring
- Order block identification and scoring
- Trade simulation and performance tracking
- Live dashboard with colored terminal output
"""

__version__ = "1.0.0-beta"
__author__ = "Northern Lights Trading"
__email__ = "dev@northernlights.trading"

# Core imports for easy access
from .core.candle import Candle
from .core.config import TradingConfig
# from .analysis.order_block_analyzer import OrderBlockAnalyzer  # TODO: Implement
from .data.data_reader import DataReader

__all__ = [
    "Candle",
    "TradingConfig",
    "DataReader",
    "__version__",
    "__author__",
    "__email__",
]
