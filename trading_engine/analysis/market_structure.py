"""Market structure analysis data models and enumerations."""

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Dict, Any
import numpy as np


class StructureType(Enum):
    """Market structure point types."""
    SWING_HIGH = "SwingHigh"
    SWING_LOW = "SwingLow"
    BOS = "BOS"  # Break of Structure
    CHOCH = "CHoCH"  # Change of Character
    TRENDLINE_BREAK = "TrendlineBreak"
    NONE = "None"


class TrendDirection(Enum):
    """Trend direction enumeration."""
    BULLISH = "Bullish"
    BEARISH = "Bearish"
    SIDEWAYS = "Sideways"
    UNKNOWN = "Unknown"


@dataclass
class StructurePoint:
    """
    Represents a significant point in market structure.
    
    Attributes:
        structure_type: Type of structure point
        timestamp: Timestamp of the point
        price: Price level of the point
        index: Index in the candle array
        strength: Strength/significance of the point (0-1)
        confirmed: Whether the point is confirmed
    """
    structure_type: StructureType
    timestamp: str
    price: float
    index: int
    strength: float = 1.0
    confirmed: bool = False
    
    def __post_init__(self):
        """Validate structure point parameters."""
        if self.price <= 0:
            raise ValueError("Price must be positive")
        if self.index < 0:
            raise ValueError("Index must be non-negative")
        if not 0 <= self.strength <= 1:
            raise ValueError("Strength must be between 0 and 1")
    
    @property
    def is_swing_high(self) -> bool:
        """Check if this is a swing high."""
        return self.structure_type == StructureType.SWING_HIGH
    
    @property
    def is_swing_low(self) -> bool:
        """Check if this is a swing low."""
        return self.structure_type == StructureType.SWING_LOW
    
    @property
    def is_bos(self) -> bool:
        """Check if this is a Break of Structure."""
        return self.structure_type == StructureType.BOS
    
    @property
    def is_choch(self) -> bool:
        """Check if this is a Change of Character."""
        return self.structure_type == StructureType.CHOCH
    
    @property
    def is_trendline_break(self) -> bool:
        """Check if this is a trendline break."""
        return self.structure_type == StructureType.TRENDLINE_BREAK
    
    def to_dict(self) -> dict:
        """Convert structure point to dictionary."""
        return {
            'structure_type': self.structure_type.value,
            'timestamp': self.timestamp,
            'price': self.price,
            'index': self.index,
            'strength': self.strength,
            'confirmed': self.confirmed
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'StructurePoint':
        """Create structure point from dictionary."""
        return cls(
            structure_type=StructureType(data['structure_type']),
            timestamp=data['timestamp'],
            price=data['price'],
            index=data['index'],
            strength=data.get('strength', 1.0),
            confirmed=data.get('confirmed', False)
        )
    
    def __str__(self) -> str:
        """String representation of the structure point."""
        type_emoji = {
            StructureType.SWING_HIGH: "⬆️",
            StructureType.SWING_LOW: "⬇️",
            StructureType.BOS: "💥",
            StructureType.CHOCH: "🔄",
            StructureType.TRENDLINE_BREAK: "📈",
            StructureType.NONE: "❓"
        }
        
        emoji = type_emoji.get(self.structure_type, "❓")
        status = "✅" if self.confirmed else "⏳"
        
        return (f"{emoji} {status} {self.structure_type.value} | "
                f"{self.timestamp} | Price: {self.price:.4f} | "
                f"Strength: {self.strength:.2f}")


@dataclass
class StructureEvent:
    """
    Represents a market structure event.
    
    Attributes:
        event_type: Type of structure event
        timestamp: When the event occurred
        price: Price level where event occurred
        strength: Strength of the event signal
        context: Additional context about the event
    """
    event_type: StructureType
    timestamp: str
    price: float
    strength: float = 1.0
    context: Optional[Dict[str, Any]] = None
    
    def __post_init__(self):
        """Initialize context if not provided."""
        if self.context is None:
            self.context = {}
    
    def to_dict(self) -> dict:
        """Convert structure event to dictionary."""
        return {
            'event_type': self.event_type.value,
            'timestamp': self.timestamp,
            'price': self.price,
            'strength': self.strength,
            'context': self.context or {}
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'StructureEvent':
        """Create structure event from dictionary."""
        return cls(
            event_type=StructureType(data['event_type']),
            timestamp=data['timestamp'],
            price=data['price'],
            strength=data.get('strength', 1.0),
            context=data.get('context')
        )


@dataclass
class TrendLine:
    """
    Represents a trend line in market structure.
    
    Attributes:
        start_point: Starting structure point
        end_point: Ending structure point
        slope: Slope of the trend line
        strength: Strength of the trend line
        touches: Number of times price touched the line
        breaks: Number of times price broke the line
    """
    start_point: StructurePoint
    end_point: StructurePoint
    slope: float = 0.0
    strength: float = 1.0
    touches: int = 2
    breaks: int = 0
    
    def __post_init__(self):
        """Calculate slope if not provided."""
        if self.slope == 0.0:
            self.calculate_slope()
    
    def calculate_slope(self) -> None:
        """Calculate the slope of the trend line."""
        if self.end_point.index == self.start_point.index:
            self.slope = 0.0
        else:
            price_diff = self.end_point.price - self.start_point.price
            time_diff = self.end_point.index - self.start_point.index
            self.slope = price_diff / time_diff
    
    def get_price_at_index(self, index: int) -> float:
        """Get the trend line price at a specific index."""
        if index < self.start_point.index:
            return self.start_point.price
        
        time_diff = index - self.start_point.index
        return self.start_point.price + (self.slope * time_diff)
    
    def is_support_line(self) -> bool:
        """Check if this is a support trend line (upward sloping)."""
        return self.slope > 0
    
    def is_resistance_line(self) -> bool:
        """Check if this is a resistance trend line (downward sloping)."""
        return self.slope < 0
    
    def is_horizontal(self, tolerance: float = 1e-6) -> bool:
        """Check if the trend line is approximately horizontal."""
        return abs(self.slope) < tolerance
    
    def to_dict(self) -> dict:
        """Convert trend line to dictionary."""
        return {
            'start_point': self.start_point.to_dict(),
            'end_point': self.end_point.to_dict(),
            'slope': self.slope,
            'strength': self.strength,
            'touches': self.touches,
            'breaks': self.breaks
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'TrendLine':
        """Create trend line from dictionary."""
        return cls(
            start_point=StructurePoint.from_dict(data['start_point']),
            end_point=StructurePoint.from_dict(data['end_point']),
            slope=data.get('slope', 0.0),
            strength=data.get('strength', 1.0),
            touches=data.get('touches', 2),
            breaks=data.get('breaks', 0)
        )


class MarketStructure:
    """
    Main class for market structure analysis and management.
    
    This class maintains the current market structure state including
    swing points, trend lines, and structure events.
    """
    
    def __init__(self):
        self.swing_highs: List[StructurePoint] = []
        self.swing_lows: List[StructurePoint] = []
        self.bos_points: List[StructurePoint] = []
        self.choch_points: List[StructurePoint] = []
        self.trendline_breaks: List[StructurePoint] = []
        self.trend_lines: List[TrendLine] = []
        self.structure_events: List[StructureEvent] = []
        self.current_trend: TrendDirection = TrendDirection.UNKNOWN
        
    def add_swing_point(self, point: StructurePoint) -> None:
        """Add a swing point to the structure."""
        if point.is_swing_high:
            self.swing_highs.append(point)
        elif point.is_swing_low:
            self.swing_lows.append(point)
        
        # Sort by index to maintain chronological order
        self.swing_highs.sort(key=lambda x: x.index)
        self.swing_lows.sort(key=lambda x: x.index)
    
    def add_structure_event(self, event: StructureEvent) -> None:
        """Add a structure event."""
        self.structure_events.append(event)
        self.structure_events.sort(key=lambda x: x.timestamp)
    
    def get_latest_swing_high(self) -> Optional[StructurePoint]:
        """Get the most recent swing high."""
        return self.swing_highs[-1] if self.swing_highs else None
    
    def get_latest_swing_low(self) -> Optional[StructurePoint]:
        """Get the most recent swing low."""
        return self.swing_lows[-1] if self.swing_lows else None
    
    def get_higher_highs(self, lookback: int = 5) -> List[StructurePoint]:
        """Get recent higher highs."""
        if len(self.swing_highs) < 2:
            return []
        
        recent_highs = self.swing_highs[-lookback:] if lookback > 0 else self.swing_highs
        higher_highs = []
        
        for i in range(1, len(recent_highs)):
            if recent_highs[i].price > recent_highs[i-1].price:
                higher_highs.append(recent_highs[i])
        
        return higher_highs
    
    def get_lower_lows(self, lookback: int = 5) -> List[StructurePoint]:
        """Get recent lower lows."""
        if len(self.swing_lows) < 2:
            return []
        
        recent_lows = self.swing_lows[-lookback:] if lookback > 0 else self.swing_lows
        lower_lows = []
        
        for i in range(1, len(recent_lows)):
            if recent_lows[i].price < recent_lows[i-1].price:
                lower_lows.append(recent_lows[i])
        
        return lower_lows
    
    def detect_trend_direction(self, lookback: int = 5) -> TrendDirection:
        """Detect current trend direction based on swing points."""
        higher_highs = self.get_higher_highs(lookback)
        lower_lows = self.get_lower_lows(lookback)
        
        if len(higher_highs) >= 2 and len(self.get_higher_lows(lookback)) >= 1:
            self.current_trend = TrendDirection.BULLISH
        elif len(lower_lows) >= 2 and len(self.get_lower_highs(lookback)) >= 1:
            self.current_trend = TrendDirection.BEARISH
        else:
            self.current_trend = TrendDirection.SIDEWAYS
        
        return self.current_trend
    
    def get_higher_lows(self, lookback: int = 5) -> List[StructurePoint]:
        """Get recent higher lows."""
        if len(self.swing_lows) < 2:
            return []
        
        recent_lows = self.swing_lows[-lookback:] if lookback > 0 else self.swing_lows
        higher_lows = []
        
        for i in range(1, len(recent_lows)):
            if recent_lows[i].price > recent_lows[i-1].price:
                higher_lows.append(recent_lows[i])
        
        return higher_lows
    
    def get_lower_highs(self, lookback: int = 5) -> List[StructurePoint]:
        """Get recent lower highs."""
        if len(self.swing_highs) < 2:
            return []
        
        recent_highs = self.swing_highs[-lookback:] if lookback > 0 else self.swing_highs
        lower_highs = []
        
        for i in range(1, len(recent_highs)):
            if recent_highs[i].price < recent_highs[i-1].price:
                lower_highs.append(recent_highs[i])
        
        return lower_highs
    
    def get_key_levels(self) -> Dict[str, List[float]]:
        """Get key support and resistance levels."""
        support_levels = [point.price for point in self.swing_lows[-5:]]
        resistance_levels = [point.price for point in self.swing_highs[-5:]]
        
        return {
            'support': sorted(support_levels),
            'resistance': sorted(resistance_levels, reverse=True)
        }
    
    def clear(self) -> None:
        """Clear all structure data."""
        self.swing_highs.clear()
        self.swing_lows.clear()
        self.bos_points.clear()
        self.choch_points.clear()
        self.trendline_breaks.clear()
        self.trend_lines.clear()
        self.structure_events.clear()
        self.current_trend = TrendDirection.UNKNOWN
    
    def to_dict(self) -> dict:
        """Convert market structure to dictionary."""
        return {
            'swing_highs': [point.to_dict() for point in self.swing_highs],
            'swing_lows': [point.to_dict() for point in self.swing_lows],
            'bos_points': [point.to_dict() for point in self.bos_points],
            'choch_points': [point.to_dict() for point in self.choch_points],
            'trendline_breaks': [point.to_dict() for point in self.trendline_breaks],
            'trend_lines': [line.to_dict() for line in self.trend_lines],
            'structure_events': [event.to_dict() for event in self.structure_events],
            'current_trend': self.current_trend.value
        }
    
    def get_summary(self) -> dict:
        """Get a summary of the current market structure."""
        return {
            'total_swing_highs': len(self.swing_highs),
            'total_swing_lows': len(self.swing_lows),
            'total_bos': len(self.bos_points),
            'total_choch': len(self.choch_points),
            'total_trendline_breaks': len(self.trendline_breaks),
            'current_trend': self.current_trend.value,
            'latest_swing_high': self.get_latest_swing_high().price if self.get_latest_swing_high() else None,
            'latest_swing_low': self.get_latest_swing_low().price if self.get_latest_swing_low() else None,
            'key_levels': self.get_key_levels()
        }
