"""Custom exceptions for the trading engine."""

from typing import Optional


class TradingEngineError(Exception):
    """Base exception for all trading engine errors."""
    
    def __init__(self, message: str, details: Optional[str] = None):
        self.message = message
        self.details = details
        super().__init__(self.message)
    
    def __str__(self) -> str:
        if self.details:
            return f"{self.message}: {self.details}"
        return self.message


class ConfigurationError(TradingEngineError):
    """Raised when there's an error in configuration."""
    pass


class DataError(TradingEngineError):
    """Raised when there's an error with data ingestion or processing."""
    pass


class AnalysisError(TradingEngineError):
    """Raised when there's an error during market analysis."""
    pass


class APIError(TradingEngineError):
    """Raised when there's an error with external API calls."""
    
    def __init__(self, message: str, status_code: Optional[int] = None, details: Optional[str] = None):
        self.status_code = status_code
        super().__init__(message, details)
    
    def __str__(self) -> str:
        base_msg = super().__str__()
        if self.status_code:
            return f"{base_msg} (Status: {self.status_code})"
        return base_msg


class ValidationError(TradingEngineError):
    """Raised when data validation fails."""
    pass


class CacheError(TradingEngineError):
    """Raised when there's an error with caching operations."""
    pass
