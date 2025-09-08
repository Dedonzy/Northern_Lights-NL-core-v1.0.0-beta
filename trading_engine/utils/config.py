"""Configuration utilities and helper functions."""

import os
from pathlib import Path
from typing import Dict, Any, Optional
from ..core.config import TradingConfig
from ..core.exceptions import ConfigurationError


def load_config(
    config_path: Optional[str] = None,
    overrides: Optional[Dict[str, Any]] = None,
    use_env: bool = True
) -> TradingConfig:
    """
    Load configuration with multiple sources and precedence.
    
    Precedence order (highest to lowest):
    1. CLI overrides (passed as overrides parameter)
    2. Environment variables
    3. Configuration file
    4. Default values
    
    Args:
        config_path: Path to TOML configuration file
        overrides: Dictionary of configuration overrides (typically from CLI)
        use_env: Whether to load environment variables
        
    Returns:
        TradingConfig instance
        
    Raises:
        ConfigurationError: If configuration loading fails
    """
    try:
        # Start with default config
        if config_path and Path(config_path).exists():
            # Load from TOML file
            config = TradingConfig.load_from_toml(config_path)
        elif use_env:
            # Load from environment variables
            config = TradingConfig.load_from_env()
        else:
            # Use defaults
            config = TradingConfig()
        
        # Apply CLI overrides if provided
        if overrides:
            config = apply_overrides(config, overrides)
        
        # Validate configuration
        validate_config(config)
        
        return config
        
    except Exception as e:
        raise ConfigurationError(f"Failed to load configuration: {str(e)}")


def apply_overrides(config: TradingConfig, overrides: Dict[str, Any]) -> TradingConfig:
    """
    Apply configuration overrides to existing config.
    
    Args:
        config: Base configuration
        overrides: Dictionary of overrides
        
    Returns:
        Updated configuration
    """
    config_dict = config.to_dict()
    
    # Apply flat overrides
    for key, value in overrides.items():
        if key in config_dict:
            config_dict[key] = value
        else:
            # Handle nested keys (e.g., "binance.api_key")
            if '.' in key:
                parts = key.split('.')
                if len(parts) == 2 and parts[0] in config_dict:
                    if isinstance(config_dict[parts[0]], dict):
                        config_dict[parts[0]][parts[1]] = value
    
    # Recreate config with updated values
    return TradingConfig(**config_dict)


def validate_config(config: TradingConfig) -> None:
    """
    Validate configuration for common issues.
    
    Args:
        config: Configuration to validate
        
    Raises:
        ConfigurationError: If validation fails
    """
    # Validate data source specific requirements
    if config.source == "csv":
        if not config.csv.path:
            raise ConfigurationError("CSV path is required when using CSV data source")
        if not Path(config.csv.path).exists():
            raise ConfigurationError(f"CSV file does not exist: {config.csv.path}")
    
    elif config.source == "binance":
        if not config.binance.endpoint:
            raise ConfigurationError("Binance endpoint is required")
        # API key is optional for public data
    
    elif config.source == "twelvedata":
        if not config.twelvedata.endpoint:
            raise ConfigurationError("TwelveData endpoint is required")
        if not config.twelvedata.apikey:
            raise ConfigurationError("TwelveData API key is required")
    
    # Validate symbol
    if not config.symbol:
        raise ConfigurationError("Trading symbol is required")
    
    # Validate numerical parameters
    if config.limit <= 0:
        raise ConfigurationError("Limit must be positive")
    
    if config.analysis.min_candle_count <= 0:
        raise ConfigurationError("Minimum candle count must be positive")
    
    if config.dashboard.refresh_interval <= 0:
        raise ConfigurationError("Dashboard refresh interval must be positive")


def create_default_config_file(config_path: str) -> None:
    """
    Create a default configuration file.
    
    Args:
        config_path: Path where to create the config file
    """
    config = TradingConfig()
    
    # Ensure directory exists
    Path(config_path).parent.mkdir(parents=True, exist_ok=True)
    
    # Save default configuration
    config.save_to_toml(config_path)


def get_config_from_env() -> Dict[str, Any]:
    """
    Extract configuration from environment variables.
    
    Returns:
        Dictionary of configuration values from environment
    """
    env_config = {}
    
    # Map environment variables to config keys
    env_mappings = {
        'TRADING_SOURCE': 'source',
        'TRADING_SYMBOL': 'symbol',
        'TRADING_INTERVAL': 'interval',
        'TRADING_LIMIT': ('limit', int),
        'TRADING_OUTPUT_SIZE': ('output_size', int),
        
        # Binance
        'BINANCE_ENDPOINT': 'binance.endpoint',
        'BINANCE_API_KEY': 'binance.api_key',
        'BINANCE_API_SECRET': 'binance.api_secret',
        
        # TwelveData
        'TWELVEDATA_ENDPOINT': 'twelvedata.endpoint',
        'TWELVEDATA_SYMBOL': 'twelvedata.symbol',
        'TWELVEDATA_INTERVAL': 'twelvedata.interval',
        'TWELVEDATA_APIKEY': 'twelvedata.apikey',
        
        # CSV
        'CSV_PATH': 'csv.path',
        
        # Logging
        'LOG_LEVEL': 'logging.level',
        'LOG_FORMAT': 'logging.format',
        'LOG_FILE': 'logging.file',
        
        # Cache
        'CACHE_DIR': 'cache.cache_dir',
        'TRADE_CACHE_FILE': 'cache.trade_cache_file',
        'STATUS_CACHE_FILE': 'cache.status_cache_file',
        'MAX_CACHE_SIZE': ('cache.max_cache_size', int),
        
        # Analysis
        'MIN_CANDLE_COUNT': ('analysis.min_candle_count', int),
        'TAIL_ANALYSIS_CANDLES': ('analysis.tail_analysis_candles', int),
        'SWING_LOOKBACK': ('analysis.swing_lookback', int),
        
        # Dashboard
        'DASHBOARD_REFRESH_INTERVAL': ('dashboard.refresh_interval', int),
        'PROGRESS_BAR_WIDTH': ('dashboard.progress_bar_width', int),
    }
    
    for env_var, config_key in env_mappings.items():
        value = os.getenv(env_var)
        if value is not None:
            # Handle type conversion
            if isinstance(config_key, tuple):
                key, type_func = config_key
                try:
                    value = type_func(value)
                except (ValueError, TypeError):
                    continue
                config_key = key
            
            # Handle nested keys
            if '.' in config_key:
                parts = config_key.split('.')
                if parts[0] not in env_config:
                    env_config[parts[0]] = {}
                env_config[parts[0]][parts[1]] = value
            else:
                env_config[config_key] = value
    
    return env_config


def print_config_summary(config: TradingConfig) -> None:
    """
    Print a summary of the current configuration.
    
    Args:
        config: Configuration to summarize
    """
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    
    console = Console()
    
    # Create main configuration table
    table = Table(title="Trading Engine Configuration", show_header=True, header_style="bold magenta")
    table.add_column("Setting", style="cyan", no_wrap=True)
    table.add_column("Value", style="green")
    
    # Add main settings
    table.add_row("Data Source", config.source.upper())
    table.add_row("Symbol", config.symbol)
    table.add_row("Interval", config.interval)
    table.add_row("Limit", str(config.limit))
    
    # Add source-specific settings
    if config.source == "binance":
        table.add_row("Binance Endpoint", config.binance.endpoint)
        table.add_row("API Key", "***" if config.binance.api_key else "Not set")
    elif config.source == "twelvedata":
        table.add_row("TwelveData Endpoint", config.twelvedata.endpoint)
        table.add_row("API Key", "***" if config.twelvedata.apikey else "Not set")
    elif config.source == "csv":
        table.add_row("CSV Path", config.csv.path)
    
    # Add analysis settings
    table.add_row("Min Candles", str(config.analysis.min_candle_count))
    table.add_row("Tail Analysis", str(config.analysis.tail_analysis_candles))
    table.add_row("Swing Lookback", str(config.analysis.swing_lookback))
    
    # Add dashboard settings
    table.add_row("Refresh Interval", f"{config.dashboard.refresh_interval}s")
    table.add_row("Log Level", config.logging.level)
    
    console.print(Panel(table, title="Configuration Summary", border_style="blue"))


def setup_directories(config: TradingConfig) -> None:
    """
    Create necessary directories based on configuration.
    
    Args:
        config: Configuration containing directory paths
    """
    directories = [
        config.cache.cache_dir,
        Path(config.cache.trade_cache_file).parent,
        Path(config.cache.status_cache_file).parent,
    ]
    
    # Add log file directory if specified
    if config.logging.file:
        directories.append(Path(config.logging.file).parent)
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
