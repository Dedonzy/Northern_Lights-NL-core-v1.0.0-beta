"""Order Block data structures and analysis models."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, List
import hashlib


class OBType(Enum):
    """Order Block type enumeration."""
    BULLISH = "Bullish"
    BEARISH = "Bearish"
    UNKNOWN = "Unknown"


class ConfirmationType(Enum):
    """Order Block confirmation type."""
    NONE = "None"
    CHOCH = "CHoCH"
    BOS = "BOS"


class OBStrength(Enum):
    """Order Block strength classification."""
    VALID = "Valid"
    WEAK = "Weak"
    MEDIUM = "Medium"
    INVALIDATED = "Invalidated"


class StructureEventType(Enum):
    """Market structure event types."""
    BOS_BEARISH = "BOS_Bearish"
    BOS_BULLISH = "BOS_Bullish"
    CHOCH_BULLISH = "CHoCH_Bullish"
    CHOCH_BEARISH = "CHoCH_Bearish"
    TRENDLINE_BREAK = "TrendlineBreak"
    NONE = "None"


@dataclass
class OBZone:
    """
    Represents an Order Block zone.
    
    Attributes:
        top: Upper boundary of the OB zone
        bottom: Lower boundary of the OB zone
        timestamp: Timestamp when the OB was formed
        ob_type: Type of order block (Bullish/Bearish)
        score: Quality score of the order block
    """
    top: float
    bottom: float
    timestamp: str
    ob_type: OBType
    score: float = 0.0
    
    def __post_init__(self):
        """Validate OB zone parameters."""
        if self.top <= self.bottom:
            raise ValueError("OB zone top must be greater than bottom")
        if self.score < 0:
            raise ValueError("OB score cannot be negative")
    
    @property
    def height(self) -> float:
        """Get the height of the OB zone."""
        return self.top - self.bottom
    
    @property
    def midpoint(self) -> float:
        """Get the midpoint of the OB zone."""
        return (self.top + self.bottom) / 2
    
    def contains_price(self, price: float) -> bool:
        """Check if a price is within the OB zone."""
        return self.bottom <= price <= self.top
    
    def price_distance_from_zone(self, price: float) -> float:
        """
        Calculate distance from price to the OB zone.
        Returns 0 if price is within the zone.
        """
        if self.contains_price(price):
            return 0.0
        elif price > self.top:
            return price - self.top
        else:
            return self.bottom - price
    
    def get_entry_price(self, buffer_percent: float = 0.005) -> float:
        """Get optimal entry price with buffer."""
        if self.ob_type == OBType.BULLISH:
            # For bullish OB, enter slightly above the bottom
            return self.bottom + (self.height * buffer_percent)
        else:
            # For bearish OB, enter slightly below the top
            return self.top - (self.height * buffer_percent)
    
    def to_dict(self) -> dict:
        """Convert OB zone to dictionary."""
        return {
            'top': self.top,
            'bottom': self.bottom,
            'timestamp': self.timestamp,
            'ob_type': self.ob_type.value,
            'score': self.score
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'OBZone':
        """Create OB zone from dictionary."""
        return cls(
            top=data['top'],
            bottom=data['bottom'],
            timestamp=data['timestamp'],
            ob_type=OBType(data['ob_type']),
            score=data.get('score', 0.0)
        )


@dataclass
class ConfirmedOB:
    """Represents a confirmed Order Block."""
    zone: OBZone
    direction: str
    confirmation: ConfirmationType
    confirmation_date: str
    
    def to_dict(self) -> dict:
        """Convert confirmed OB to dictionary."""
        return {
            'zone': self.zone.to_dict(),
            'direction': self.direction,
            'confirmation': self.confirmation.value,
            'confirmation_date': self.confirmation_date
        }


@dataclass
class StructureEvent:
    """Represents a market structure event."""
    event_type: StructureEventType = StructureEventType.NONE
    timestamp: str = ""
    price: float = 0.0
    
    def to_dict(self) -> dict:
        """Convert structure event to dictionary."""
        return {
            'event_type': self.event_type.value,
            'timestamp': self.timestamp,
            'price': self.price
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'StructureEvent':
        """Create structure event from dictionary."""
        return cls(
            event_type=StructureEventType(data.get('event_type', 'None')),
            timestamp=data.get('timestamp', ''),
            price=data.get('price', 0.0)
        )


class OrderBlock:
    """
    Represents a complete Order Block with analysis and scoring.
    
    This class encapsulates all the information about an identified order block
    including its zone, strength, scoring, and analysis results.
    """
    
    def __init__(
        self,
        timestamp: str,
        top: float,
        bottom: float,
        entry_price: float,
        ob_type: OBType,
        score: float = 0.0
    ):
        self.timestamp = timestamp
        self.top = top
        self.bottom = bottom
        self.entry_price = entry_price
        self.ob_type = ob_type
        self.strength = OBStrength.VALID
        self.score = score
        
        # Analysis results
        self.has_imbalance = False
        self.structure_confirmation = False
        self.liquidity_sweep_score = 0.0
        self.volume_analysis = {}
        self.confluence_factors = []
        
        # Validation
        if self.top <= self.bottom:
            raise ValueError("Order Block top must be greater than bottom")
    
    @classmethod
    def from_zone(cls, zone: OBZone, entry_price: float) -> 'OrderBlock':
        """Create OrderBlock from OBZone."""
        return cls(
            timestamp=zone.timestamp,
            top=zone.top,
            bottom=zone.bottom,
            entry_price=entry_price,
            ob_type=zone.ob_type,
            score=zone.score
        )
    
    @property
    def zone(self) -> OBZone:
        """Get the OB zone."""
        return OBZone(
            top=self.top,
            bottom=self.bottom,
            timestamp=self.timestamp,
            ob_type=self.ob_type,
            score=self.score
        )
    
    @property
    def height(self) -> float:
        """Get the height of the order block."""
        return self.top - self.bottom
    
    @property
    def midpoint(self) -> float:
        """Get the midpoint of the order block."""
        return (self.top + self.bottom) / 2
    
    @property
    def is_bullish(self) -> bool:
        """Check if this is a bullish order block."""
        return self.ob_type == OBType.BULLISH
    
    @property
    def is_bearish(self) -> bool:
        """Check if this is a bearish order block."""
        return self.ob_type == OBType.BEARISH
    
    def update_strength(self) -> None:
        """Update strength classification based on score."""
        if self.score >= 4.0:
            self.strength = OBStrength.VALID
        elif self.score >= 2.5:
            self.strength = OBStrength.MEDIUM
        elif self.score >= 1.0:
            self.strength = OBStrength.WEAK
        else:
            self.strength = OBStrength.INVALIDATED
    
    def add_confluence_factor(self, factor: str, weight: float = 1.0) -> None:
        """Add a confluence factor to the analysis."""
        self.confluence_factors.append({
            'factor': factor,
            'weight': weight
        })
        self.score += weight
        self.update_strength()
    
    def calculate_risk_reward(self, stop_loss: float, take_profit: float) -> float:
        """Calculate risk-reward ratio."""
        if self.entry_price == stop_loss:
            return float('inf')
        
        risk = abs(self.entry_price - stop_loss)
        reward = abs(take_profit - self.entry_price)
        
        return reward / risk if risk > 0 else 0.0
    
    def generate_hash(self) -> str:
        """Generate unique hash for the order block."""
        hash_string = f"{self.timestamp}_{self.top}_{self.bottom}_{self.ob_type.value}"
        return hashlib.md5(hash_string.encode()).hexdigest()[:16]
    
    def is_price_in_zone(self, price: float, buffer_percent: float = 0.0) -> bool:
        """Check if price is within the order block zone with optional buffer."""
        buffer = self.height * buffer_percent
        return (self.bottom - buffer) <= price <= (self.top + buffer)
    
    def get_optimal_entry(self, buffer_percent: float = 0.005) -> float:
        """Get optimal entry price with buffer."""
        return self.zone.get_entry_price(buffer_percent)
    
    def get_stop_loss_suggestion(self, buffer_percent: float = 0.01) -> float:
        """Get suggested stop loss level."""
        buffer = self.height * buffer_percent
        if self.is_bullish:
            return self.bottom - buffer
        else:
            return self.top + buffer
    
    def to_dict(self) -> dict:
        """Convert order block to dictionary."""
        return {
            'timestamp': self.timestamp,
            'top': self.top,
            'bottom': self.bottom,
            'entry_price': self.entry_price,
            'ob_type': self.ob_type.value,
            'strength': self.strength.value,
            'score': self.score,
            'has_imbalance': self.has_imbalance,
            'structure_confirmation': self.structure_confirmation,
            'liquidity_sweep_score': self.liquidity_sweep_score,
            'volume_analysis': self.volume_analysis,
            'confluence_factors': self.confluence_factors,
            'hash': self.generate_hash()
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'OrderBlock':
        """Create order block from dictionary."""
        ob = cls(
            timestamp=data['timestamp'],
            top=data['top'],
            bottom=data['bottom'],
            entry_price=data['entry_price'],
            ob_type=OBType(data['ob_type']),
            score=data.get('score', 0.0)
        )
        
        ob.strength = OBStrength(data.get('strength', 'Valid'))
        ob.has_imbalance = data.get('has_imbalance', False)
        ob.structure_confirmation = data.get('structure_confirmation', False)
        ob.liquidity_sweep_score = data.get('liquidity_sweep_score', 0.0)
        ob.volume_analysis = data.get('volume_analysis', {})
        ob.confluence_factors = data.get('confluence_factors', [])
        
        return ob
    
    def __str__(self) -> str:
        """String representation of the order block."""
        type_emoji = "🟢" if self.is_bullish else "🔴"
        strength_emoji = {
            OBStrength.VALID: "💪",
            OBStrength.MEDIUM: "👍",
            OBStrength.WEAK: "👎",
            OBStrength.INVALIDATED: "❌"
        }
        
        return (f"{type_emoji} {strength_emoji.get(self.strength, '❓')} "
                f"OB {self.ob_type.value} | {self.timestamp} | "
                f"Zone: {self.bottom:.4f} - {self.top:.4f} | "
                f"Entry: {self.entry_price:.4f} | Score: {self.score:.2f}")
    
    def __repr__(self) -> str:
        """Detailed representation of the order block."""
        return (f"OrderBlock(timestamp='{self.timestamp}', top={self.top}, "
                f"bottom={self.bottom}, ob_type={self.ob_type}, score={self.score})")
