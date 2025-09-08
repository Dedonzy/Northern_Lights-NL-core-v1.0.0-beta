"""Order management and execution models."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


class OrderType(Enum):
    """Order type enumeration."""
    BUY = "BUY"
    SELL = "SELL"
    LIMIT = "LIMIT"
    MARKET = "MARKET"


class OrderStatus(Enum):
    """Order status enumeration."""
    PENDING = "PENDING"
    EXECUTED = "EXECUTED"
    CANCELLED = "CANCELLED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    REJECTED = "REJECTED"


class OrderSide(Enum):
    """Order side enumeration for order book."""
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class Order:
    """
    Represents a trading order.
    
    Attributes:
        order_type: Type of order (BUY/SELL)
        entry_price: Entry price for the order
        order_date: Date when order was created
        stop_loss: Stop loss price
        take_profit1: First take profit level
        take_profit2: Second take profit level
        symbol: Trading symbol
        order_id: Unique order identifier
        status: Current order status
        result: Order execution result description
        quantity: Order quantity (optional)
        filled_quantity: Quantity that has been filled
    """
    order_type: OrderType
    entry_price: float
    order_date: str
    stop_loss: float
    take_profit1: float
    take_profit2: float
    symbol: str
    order_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: OrderStatus = OrderStatus.PENDING
    result: str = "Pending"
    quantity: float = 1.0
    filled_quantity: float = 0.0
    
    def __post_init__(self):
        """Validate order parameters after initialization."""
        if self.entry_price <= 0:
            raise ValueError("Entry price must be positive")
        if self.stop_loss <= 0:
            raise ValueError("Stop loss must be positive")
        if self.take_profit1 <= 0:
            raise ValueError("Take profit 1 must be positive")
        if self.take_profit2 <= 0:
            raise ValueError("Take profit 2 must be positive")
        if self.quantity <= 0:
            raise ValueError("Quantity must be positive")
    
    @property
    def is_buy_order(self) -> bool:
        """Check if this is a buy order."""
        return self.order_type == OrderType.BUY
    
    @property
    def is_sell_order(self) -> bool:
        """Check if this is a sell order."""
        return self.order_type == OrderType.SELL
    
    @property
    def is_pending(self) -> bool:
        """Check if order is pending."""
        return self.status == OrderStatus.PENDING
    
    @property
    def is_executed(self) -> bool:
        """Check if order is fully executed."""
        return self.status == OrderStatus.EXECUTED
    
    @property
    def is_cancelled(self) -> bool:
        """Check if order is cancelled."""
        return self.status == OrderStatus.CANCELLED
    
    @property
    def is_partially_filled(self) -> bool:
        """Check if order is partially filled."""
        return self.status == OrderStatus.PARTIALLY_FILLED
    
    @property
    def remaining_quantity(self) -> float:
        """Get remaining quantity to be filled."""
        return self.quantity - self.filled_quantity
    
    @property
    def fill_percentage(self) -> float:
        """Get fill percentage."""
        if self.quantity == 0:
            return 0.0
        return (self.filled_quantity / self.quantity) * 100
    
    def set_status(self, new_status: OrderStatus) -> None:
        """Update order status."""
        self.status = new_status
    
    def set_result(self, result: str) -> None:
        """Update order result description."""
        self.result = result
    
    def update_take_profits(self, tp1: Optional[float] = None, tp2: Optional[float] = None) -> None:
        """Update take profit levels."""
        if tp1 is not None:
            if tp1 <= 0:
                raise ValueError("Take profit 1 must be positive")
            self.take_profit1 = tp1
        
        if tp2 is not None:
            if tp2 <= 0:
                raise ValueError("Take profit 2 must be positive")
            self.take_profit2 = tp2
    
    def partial_fill(self, filled_qty: float) -> None:
        """Process partial fill of the order."""
        if filled_qty <= 0:
            raise ValueError("Filled quantity must be positive")
        
        if self.filled_quantity + filled_qty > self.quantity:
            raise ValueError("Filled quantity exceeds order quantity")
        
        self.filled_quantity += filled_qty
        
        if self.filled_quantity >= self.quantity:
            self.status = OrderStatus.EXECUTED
            self.result = "Fully executed"
        else:
            self.status = OrderStatus.PARTIALLY_FILLED
            self.result = f"Partially filled: {self.fill_percentage:.1f}%"
    
    def cancel(self, reason: str = "Cancelled by user") -> None:
        """Cancel the order."""
        if self.status in [OrderStatus.EXECUTED, OrderStatus.CANCELLED]:
            raise ValueError(f"Cannot cancel order with status: {self.status.value}")
        
        self.status = OrderStatus.CANCELLED
        self.result = reason
    
    def calculate_pnl(self, current_price: float) -> float:
        """
        Calculate unrealized P&L based on current price.
        
        Args:
            current_price: Current market price
            
        Returns:
            Unrealized P&L amount
        """
        if not self.is_executed:
            return 0.0
        
        if self.is_buy_order:
            return (current_price - self.entry_price) * self.filled_quantity
        else:
            return (self.entry_price - current_price) * self.filled_quantity
    
    def calculate_pnl_percentage(self, current_price: float) -> float:
        """
        Calculate unrealized P&L percentage based on current price.
        
        Args:
            current_price: Current market price
            
        Returns:
            Unrealized P&L percentage
        """
        if not self.is_executed or self.entry_price == 0:
            return 0.0
        
        pnl = self.calculate_pnl(current_price)
        investment = self.entry_price * self.filled_quantity
        
        return (pnl / investment) * 100 if investment != 0 else 0.0
    
    def should_trigger_stop_loss(self, current_price: float) -> bool:
        """Check if stop loss should be triggered."""
        if not self.is_executed:
            return False
        
        if self.is_buy_order:
            return current_price <= self.stop_loss
        else:
            return current_price >= self.stop_loss
    
    def should_trigger_take_profit(self, current_price: float) -> tuple[bool, int]:
        """
        Check if take profit should be triggered.
        
        Returns:
            Tuple of (should_trigger, tp_level) where tp_level is 1 or 2
        """
        if not self.is_executed:
            return False, 0
        
        if self.is_buy_order:
            if current_price >= self.take_profit2:
                return True, 2
            elif current_price >= self.take_profit1:
                return True, 1
        else:
            if current_price <= self.take_profit2:
                return True, 2
            elif current_price <= self.take_profit1:
                return True, 1
        
        return False, 0
    
    def to_dict(self) -> dict:
        """Convert order to dictionary."""
        return {
            'order_id': self.order_id,
            'order_type': self.order_type.value,
            'entry_price': self.entry_price,
            'order_date': self.order_date,
            'stop_loss': self.stop_loss,
            'take_profit1': self.take_profit1,
            'take_profit2': self.take_profit2,
            'symbol': self.symbol,
            'status': self.status.value,
            'result': self.result,
            'quantity': self.quantity,
            'filled_quantity': self.filled_quantity,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Order':
        """Create order from dictionary."""
        return cls(
            order_type=OrderType(data['order_type']),
            entry_price=data['entry_price'],
            order_date=data['order_date'],
            stop_loss=data['stop_loss'],
            take_profit1=data['take_profit1'],
            take_profit2=data['take_profit2'],
            symbol=data['symbol'],
            order_id=data.get('order_id', str(uuid.uuid4())),
            status=OrderStatus(data.get('status', 'PENDING')),
            result=data.get('result', 'Pending'),
            quantity=data.get('quantity', 1.0),
            filled_quantity=data.get('filled_quantity', 0.0),
        )
    
    def __str__(self) -> str:
        """String representation of the order."""
        status_emoji = {
            OrderStatus.PENDING: "⏳",
            OrderStatus.EXECUTED: "✅",
            OrderStatus.CANCELLED: "❌",
            OrderStatus.PARTIALLY_FILLED: "🔄",
            OrderStatus.REJECTED: "🚫"
        }
        
        emoji = status_emoji.get(self.status, "❓")
        type_emoji = "📈" if self.is_buy_order else "📉"
        
        return (f"{emoji} {type_emoji} Order #{self.order_id[:8]} | "
                f"{self.symbol} @ {self.entry_price:.4f} | "
                f"SL: {self.stop_loss:.4f} | TP1: {self.take_profit1:.4f} | TP2: {self.take_profit2:.4f} | "
                f"Qty: {self.filled_quantity:.2f}/{self.quantity:.2f} | "
                f"Status: {self.status.value} | {self.result}")
    
    def __repr__(self) -> str:
        """Detailed representation of the order."""
        return (f"Order(order_id='{self.order_id}', order_type={self.order_type}, "
                f"entry_price={self.entry_price}, symbol='{self.symbol}', "
                f"status={self.status}, quantity={self.quantity})")
