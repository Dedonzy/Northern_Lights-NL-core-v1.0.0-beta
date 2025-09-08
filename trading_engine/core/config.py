"""Configuration models using Pydantic for validation."""

from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings
import os
import toml
from pathlib import Path


class BinanceConfig(BaseModel):
    """Binance API configuration."""
    endpoint: str = "https://api.binance.com/api/v3/klines"
    api_key: str = ""
    api_secret: str = ""
    
    @validator('endpoint')
    def validate_endpoint(cls, v):
        if not v.startswith('https://'):
            raise ValueError('Binance endpoint must use HTTPS')
        return v


class TwelveDataConfig(BaseModel):
    """TwelveData API configuration."""
    endpoint: str = "https://api.twelvedata.com/time_series"
    symbol: str = ""
    interval: str = "4h"
    apikey: str = ""
    
    @validator('endpoint')
    def validate_endpoint(cls, v):
        if not v.startswith('https://'):
            raise ValueError('TwelveData endpoint must use HTTPS')
        return v


class CSVConfig(BaseModel):
    """CSV data source configuration."""
    path: str = ""
    
    @validator('path')
    def validate_path(cls, v):
        # Only validate if path is provided and not empty
        if v and v.strip() and not Path(v).exists():
            raise ValueError(f'CSV file does not exist: {v}')
        return v


class DualConfig(BaseModel):
    """Dual source configuration for using both Binance and TwelveData."""
    crypto_source: str = "binance"
    forex_source: str = "twelvedata"
    default_source: str = "binance"


class CacheConfig(BaseModel):
    """Cache configuration."""
    cache_dir: str = "data/cache"
    trade_cache_file: str = "data/cache/trade_logs/all_trades.jsonl"
    status_cache_file: str = "data/cache/ob_status_cache.json"
    max_cache_size: int = 1000

    def __post_init__(self):
        """Ensure cache directories exist."""
        Path(self.cache_dir).mkdir(parents=True, exist_ok=True)
        Path(self.trade_cache_file).parent.mkdir(parents=True, exist_ok=True)


class AnalysisConfig(BaseModel):
    """Analysis configuration parameters."""
    min_candle_count: int = 75
    tail_analysis_candles: int = 100
    swing_lookback: int = 5
    
    # Order Block configuration
    impulse_body_ratio: float = 0.6
    volume_threshold_ratio: float = 0.85
    buffer_percent: float = 0.005
    score_valid_threshold: float = 4.0
    score_medium_threshold: float = 2.5
    score_min_threshold: float = 1.0
    wick_zone_bonus: float = 0.5


class DashboardConfig(BaseModel):
    """Dashboard display configuration."""
    refresh_interval: int = 900  # 15 minutes in seconds
    progress_bar_width: int = 40
    max_ob_log_count: int = 1
    orderbook_top_levels: int = 10


class LoggingConfig(BaseModel):
    """Logging configuration."""
    level: str = "INFO"
    format: str = "rich"
    file: Optional[str] = None
    
    @validator('level')
    def validate_level(cls, v):
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'Log level must be one of: {valid_levels}')
        return v.upper()


class TradingConfig(BaseSettings):
    """Main trading engine configuration."""
    
    # Data source settings
    source: str = Field(default="binance", description="Data source: csv, binance, or twelvedata")
    symbol: str = Field(default="BTCUSDT", description="Trading symbol")
    interval: str = Field(default="4h", description="Candle interval")
    limit: int = Field(default=100, description="Number of candles to fetch")
    output_size: int = Field(default=500, description="Output size for TwelveData")
    
    # API configurations
    binance: BinanceConfig = Field(default_factory=BinanceConfig)
    twelvedata: TwelveDataConfig = Field(default_factory=TwelveDataConfig)
    csv: CSVConfig = Field(default_factory=CSVConfig)
    dual: DualConfig = Field(default_factory=DualConfig)

    # Engine configurations
    cache: CacheConfig = Field(default_factory=CacheConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    dashboard: DashboardConfig = Field(default_factory=DashboardConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    
    class Config:
        env_prefix = "TRADING_"
        env_nested_delimiter = "_"
        case_sensitive = False
    
    @validator('source')
    def validate_source(cls, v):
        valid_sources = ['csv', 'binance', 'twelvedata', 'dual']
        if v.lower() not in valid_sources:
            raise ValueError(f'Source must be one of: {valid_sources}')
        return v.lower()
    
    @validator('interval')
    def validate_interval(cls, v):
        valid_intervals = ['1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '6h', '8h', '12h', '1d', '3d', '1w', '1M']
        if v not in valid_intervals:
            raise ValueError(f'Interval must be one of: {valid_intervals}')
        return v
    
    @classmethod
    def load_from_toml(cls, config_path: str, overrides: Optional[Dict[str, Any]] = None) -> 'TradingConfig':
        """Load configuration from TOML file with optional overrides."""
        config_file = Path(config_path)
        
        if not config_file.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        try:
            with open(config_file, 'r') as f:
                toml_data = toml.load(f)
        except Exception as e:
            raise ValueError(f"Failed to parse TOML configuration: {e}")
        
        # Apply overrides if provided
        if overrides:
            toml_data.update(overrides)
        
        # Handle nested configurations
        config_data = {}
        
        # Extract main data settings
        if 'data' in toml_data:
            data_section = toml_data['data']
            config_data.update({
                'source': data_section.get('source', 'binance'),
                'symbol': data_section.get('symbol', 'BTCUSDT'),
                'interval': data_section.get('interval', '4h'),
                'limit': data_section.get('limit', 100),
                'output_size': data_section.get('output_size', 500),
            })
        
        # Extract API configurations
        for api_name in ['binance', 'twelvedata', 'csv']:
            if api_name in toml_data:
                config_data[api_name] = toml_data[api_name]
        
        # Extract other configurations
        for section_name in ['cache', 'analysis', 'dashboard', 'logging']:
            if section_name in toml_data:
                config_data[section_name] = toml_data[section_name]
        
        return cls(**config_data)
    
    @classmethod
    def load_from_env(cls) -> 'TradingConfig':
        """Load configuration from environment variables."""
        return cls()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return self.dict()
    
    def save_to_toml(self, config_path: str) -> None:
        """Save configuration to TOML file."""
        config_dict = self.to_dict()
        
        # Restructure for TOML format
        toml_data = {
            'data': {
                'source': config_dict['source'],
                'symbol': config_dict['symbol'],
                'interval': config_dict['interval'],
                'limit': config_dict['limit'],
                'output_size': config_dict['output_size'],
            },
            'binance': config_dict['binance'],
            'twelvedata': config_dict['twelvedata'],
            'csv': config_dict['csv'],
            'cache': config_dict['cache'],
            'analysis': config_dict['analysis'],
            'dashboard': config_dict['dashboard'],
            'logging': config_dict['logging'],
        }
        
        with open(config_path, 'w') as f:
            toml.dump(toml_data, f)


def load_config(config_path: Optional[str] = None, overrides: Optional[Dict[str, Any]] = None) -> TradingConfig:
    """
    Load configuration from file or environment variables.
    
    Args:
        config_path: Path to TOML configuration file
        overrides: Dictionary of configuration overrides
        
    Returns:
        TradingConfig instance
    """
    if config_path and Path(config_path).exists():
        return TradingConfig.load_from_toml(config_path, overrides)
    else:
        config = TradingConfig.load_from_env()
        if overrides:
            # Apply overrides to environment-loaded config
            for key, value in overrides.items():
                if hasattr(config, key):
                    setattr(config, key, value)
        return config
