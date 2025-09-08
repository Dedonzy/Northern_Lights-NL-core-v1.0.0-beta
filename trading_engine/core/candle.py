"""Candle data structure for OHLCV market data."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional
import math


@dataclass
class Candle:
    """
    Represents a single candlestick/OHLCV data point.
    
    Attributes:
        timestamp: ISO format timestamp string or datetime object
        open: Opening price
        high: Highest price during the period
        low: Lowest price during the period
        close: Closing price
        volume: Trading volume during the period
        change_percent: Percentage change from open to close
    """
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    change_percent: float = 0.0
    
    def __post_init__(self):
        """Calculate change_percent if not provided."""
        if self.change_percent == 0.0 and self.open != 0:
            self.change_percent = ((self.close - self.open) / self.open) * 100
    
    @property
    def is_bullish(self) -> bool:
        """Check if the candle is bullish (close > open)."""
        return self.close > self.open
    
    @property
    def is_bearish(self) -> bool:
        """Check if the candle is bearish (open > close)."""
        return self.open > self.close
    
    @property
    def is_doji(self) -> bool:
        """Check if the candle is a doji (open ≈ close)."""
        return abs(self.close - self.open) < 1e-8
    
    @property
    def body_size(self) -> float:
        """Get the size of the candle body."""
        return abs(self.close - self.open)
    
    @property
    def candle_range(self) -> float:
        """Get the full range of the candle (high - low)."""
        return self.high - self.low
    
    @property
    def upper_wick(self) -> float:
        """Get the size of the upper wick."""
        if self.is_bullish:
            return self.high - self.close
        else:
            return self.high - self.open
    
    @property
    def lower_wick(self) -> float:
        """Get the size of the lower wick."""
        if self.is_bullish:
            return self.open - self.low
        else:
            return self.close - self.low
    
    @property
    def body_to_range_ratio(self) -> float:
        """Get the ratio of body size to total range."""
        if self.candle_range == 0:
            return 0.0
        return self.body_size / self.candle_range
    
    @property
    def upper_wick_to_range_ratio(self) -> float:
        """Get the ratio of upper wick to total range."""
        if self.candle_range == 0:
            return 0.0
        return self.upper_wick / self.candle_range
    
    @property
    def lower_wick_to_range_ratio(self) -> float:
        """Get the ratio of lower wick to total range."""
        if self.candle_range == 0:
            return 0.0
        return self.lower_wick / self.candle_range
    
    def has_long_upper_wick(self, threshold: float = 0.6) -> bool:
        """Check if the candle has a long upper wick."""
        return self.upper_wick_to_range_ratio > threshold
    
    def has_long_lower_wick(self, threshold: float = 0.6) -> bool:
        """Check if the candle has a long lower wick."""
        return self.lower_wick_to_range_ratio > threshold
    
    def is_hammer(self, body_threshold: float = 0.3, wick_threshold: float = 2.0) -> bool:
        """Check if the candle is a hammer pattern."""
        if self.candle_range == 0:
            return False
        
        body_ratio = self.body_size / self.candle_range
        lower_wick_ratio = self.lower_wick / self.body_size if self.body_size > 0 else 0
        upper_wick_ratio = self.upper_wick / self.body_size if self.body_size > 0 else 0
        
        return (body_ratio <= body_threshold and 
                lower_wick_ratio >= wick_threshold and 
                upper_wick_ratio <= 0.5)
    
    def is_shooting_star(self, body_threshold: float = 0.3, wick_threshold: float = 2.0) -> bool:
        """Check if the candle is a shooting star pattern."""
        if self.candle_range == 0:
            return False
        
        body_ratio = self.body_size / self.candle_range
        upper_wick_ratio = self.upper_wick / self.body_size if self.body_size > 0 else 0
        lower_wick_ratio = self.lower_wick / self.body_size if self.body_size > 0 else 0
        
        return (body_ratio <= body_threshold and 
                upper_wick_ratio >= wick_threshold and 
                lower_wick_ratio <= 0.5)
    
    def get_typical_price(self) -> float:
        """Get the typical price (HLC/3)."""
        return (self.high + self.low + self.close) / 3
    
    def get_weighted_close(self) -> float:
        """Get the weighted close price (OHLC/4)."""
        return (self.open + self.high + self.low + self.close) / 4
    
    def to_dict(self) -> dict:
        """Convert candle to dictionary."""
        return {
            'timestamp': self.timestamp,
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'volume': self.volume,
            'change_percent': self.change_percent
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Candle':
        """Create candle from dictionary."""
        return cls(
            timestamp=data['timestamp'],
            open=float(data['open']),
            high=float(data['high']),
            low=float(data['low']),
            close=float(data['close']),
            volume=int(data['volume']),
            change_percent=float(data.get('change_percent', 0.0))
        )
    
    def __str__(self) -> str:
        """String representation of the candle."""
        direction = "🟢" if self.is_bullish else "🔴" if self.is_bearish else "⚪"
        return (f"{direction} {self.timestamp} | "
                f"O:{self.open:.4f} H:{self.high:.4f} L:{self.low:.4f} C:{self.close:.4f} | "
                f"V:{self.volume} | Δ:{self.change_percent:.2f}%")
    
    def __repr__(self) -> str:
        """Detailed representation of the candle."""
        return (f"Candle(timestamp='{self.timestamp}', open={self.open}, high={self.high}, "
                f"low={self.low}, close={self.close}, volume={self.volume}, "
                f"change_percent={self.change_percent})")
