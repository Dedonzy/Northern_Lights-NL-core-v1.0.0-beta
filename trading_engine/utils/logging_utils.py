"""Logging utilities and configuration."""

import sys
from pathlib import Path
from typing import Optional, Dict, Any
from loguru import logger


def setup_logging(
    level: str = "INFO",
    format_type: str = "rich",
    log_file: Optional[str] = None,
    rotation: str = "10 MB",
    retention: str = "1 week"
) -> None:
    """
    Setup logging configuration using loguru.
    
    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        format_type: Format type ("rich" for colored, "json" for structured)
        log_file: Optional log file path
        rotation: Log rotation size
        retention: Log retention period
    """
    # Remove default handler
    logger.remove()
    
    # Setup console handler
    if format_type.lower() == "rich":
        # Rich colored format for console
        console_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        )
    elif format_type.lower() == "json":
        # JSON format for structured logging
        console_format = (
            "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}"
        )
    else:
        # Simple format
        console_format = "{time:HH:mm:ss} | {level: <8} | {message}"
    
    # Add console handler
    logger.add(
        sys.stderr,
        format=console_format,
        level=level.upper(),
        colorize=format_type.lower() == "rich",
        backtrace=True,
        diagnose=True
    )
    
    # Add file handler if specified
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # File format (always structured)
        file_format = (
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}"
        )
        
        logger.add(
            log_file,
            format=file_format,
            level=level.upper(),
            rotation=rotation,
            retention=retention,
            compression="gz",
            backtrace=True,
            diagnose=True
        )
    
    logger.info(f"Logging initialized - Level: {level.upper()}, Format: {format_type}")


def get_logger(name: str) -> logger:
    """
    Get a logger instance with the specified name.
    
    Args:
        name: Logger name (usually __name__)
        
    Returns:
        Logger instance
    """
    return logger.bind(name=name)


def log_performance(func_name: str, duration: float, **kwargs) -> None:
    """
    Log performance metrics.
    
    Args:
        func_name: Function name
        duration: Execution duration in seconds
        **kwargs: Additional metrics to log
    """
    metrics = {
        'function': func_name,
        'duration_ms': round(duration * 1000, 2),
        **kwargs
    }
    
    logger.info(f"Performance: {func_name} completed in {duration:.3f}s", **metrics)


def log_trade_event(event_type: str, symbol: str, **details) -> None:
    """
    Log trading events with structured data.
    
    Args:
        event_type: Type of trading event
        symbol: Trading symbol
        **details: Additional event details
    """
    event_data = {
        'event_type': event_type,
        'symbol': symbol,
        **details
    }
    
    logger.info(f"Trade Event: {event_type} for {symbol}", **event_data)


def log_analysis_result(
    analyzer: str,
    symbol: str,
    result: Dict[str, Any],
    duration: Optional[float] = None
) -> None:
    """
    Log analysis results.
    
    Args:
        analyzer: Name of the analyzer
        symbol: Trading symbol
        result: Analysis result dictionary
        duration: Optional execution duration
    """
    log_data = {
        'analyzer': analyzer,
        'symbol': symbol,
        'result': result
    }
    
    if duration:
        log_data['duration_ms'] = round(duration * 1000, 2)
    
    logger.info(f"Analysis: {analyzer} completed for {symbol}", **log_data)


def log_error_with_context(
    error: Exception,
    context: str,
    **additional_context
) -> None:
    """
    Log errors with additional context.
    
    Args:
        error: Exception that occurred
        context: Context description
        **additional_context: Additional context data
    """
    error_data = {
        'error_type': type(error).__name__,
        'error_message': str(error),
        'context': context,
        **additional_context
    }
    
    logger.error(f"Error in {context}: {error}", **error_data)


def log_market_data_update(
    source: str,
    symbol: str,
    candle_count: int,
    latest_price: float,
    **metadata
) -> None:
    """
    Log market data updates.
    
    Args:
        source: Data source name
        symbol: Trading symbol
        candle_count: Number of candles received
        latest_price: Latest price
        **metadata: Additional metadata
    """
    data_info = {
        'source': source,
        'symbol': symbol,
        'candle_count': candle_count,
        'latest_price': latest_price,
        **metadata
    }
    
    logger.info(f"Market Data: {candle_count} candles from {source} for {symbol}", **data_info)


def log_order_block_detection(
    symbol: str,
    ob_type: str,
    price_zone: tuple,
    score: float,
    timestamp: str,
    **details
) -> None:
    """
    Log order block detection events.
    
    Args:
        symbol: Trading symbol
        ob_type: Order block type (Bullish/Bearish)
        price_zone: Tuple of (bottom, top) prices
        score: Order block score
        timestamp: Detection timestamp
        **details: Additional details
    """
    ob_data = {
        'symbol': symbol,
        'ob_type': ob_type,
        'price_bottom': price_zone[0],
        'price_top': price_zone[1],
        'score': score,
        'timestamp': timestamp,
        **details
    }
    
    logger.info(f"Order Block: {ob_type} detected for {symbol} at {price_zone}", **ob_data)


def log_structure_event(
    symbol: str,
    event_type: str,
    price: float,
    timestamp: str,
    **context
) -> None:
    """
    Log market structure events.
    
    Args:
        symbol: Trading symbol
        event_type: Structure event type (BOS, CHoCH, etc.)
        price: Price level
        timestamp: Event timestamp
        **context: Additional context
    """
    structure_data = {
        'symbol': symbol,
        'event_type': event_type,
        'price': price,
        'timestamp': timestamp,
        **context
    }
    
    logger.info(f"Structure: {event_type} at {price} for {symbol}", **structure_data)


def log_dashboard_update(
    iteration: int,
    symbol: str,
    analysis_duration: float,
    **metrics
) -> None:
    """
    Log dashboard update events.
    
    Args:
        iteration: Analysis iteration number
        symbol: Trading symbol
        analysis_duration: Duration of analysis
        **metrics: Additional metrics
    """
    dashboard_data = {
        'iteration': iteration,
        'symbol': symbol,
        'analysis_duration_ms': round(analysis_duration * 1000, 2),
        **metrics
    }
    
    logger.info(f"Dashboard: Iteration {iteration} for {symbol} completed", **dashboard_data)


class PerformanceLogger:
    """Context manager for performance logging."""
    
    def __init__(self, operation_name: str, **context):
        self.operation_name = operation_name
        self.context = context
        self.start_time = None
    
    def __enter__(self):
        import time
        self.start_time = time.time()
        logger.debug(f"Starting: {self.operation_name}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        import time
        duration = time.time() - self.start_time
        
        if exc_type is None:
            log_performance(self.operation_name, duration, **self.context)
        else:
            logger.error(f"Failed: {self.operation_name} after {duration:.3f}s - {exc_val}")


# Convenience function for backward compatibility
def setup_logger(level: str = "INFO", log_file: Optional[str] = None) -> None:
    """
    Setup logger with basic configuration.
    
    Args:
        level: Log level
        log_file: Optional log file path
    """
    setup_logging(level=level, log_file=log_file)
