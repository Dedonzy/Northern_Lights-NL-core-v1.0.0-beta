"""Main data reader that orchestrates different data sources."""

import asyncio
from typing import List, Optional
from enum import Enum

from ..core.candle import Candle
from ..core.config import TradingConfig
from ..core.exceptions import DataError, ConfigurationError
from .api_reader import APIReader
from .csv_reader import CSVReader
from loguru import logger


class DataSourceType(Enum):
    """Data source type enumeration."""
    CSV = "csv"
    BINANCE = "binance"
    TWELVEDATA = "twelvedata"
    DUAL = "dual"


class DataReader:
    """
    Main data reader that handles different data sources.
    
    This class acts as a facade for various data sources and provides
    a unified interface for fetching market data.
    """
    
    def __init__(self, config: TradingConfig):
        """
        Initialize data reader with configuration.
        
        Args:
            config: Trading configuration
        """
        self.config = config
        self.source_type = DataSourceType(config.source.lower())
        
        # Validate configuration based on source type
        self._validate_config()
    
    def _validate_config(self) -> None:
        """Validate configuration for the selected data source."""
        if self.source_type == DataSourceType.CSV:
            if not self.config.csv.path:
                raise ConfigurationError("CSV path is required for CSV data source")
        
        elif self.source_type == DataSourceType.BINANCE:
            if not self.config.binance.endpoint:
                raise ConfigurationError("Binance endpoint is required")
        
        elif self.source_type == DataSourceType.TWELVEDATA:
            if not self.config.twelvedata.endpoint:
                raise ConfigurationError("TwelveData endpoint is required")
            if not self.config.twelvedata.apikey:
                raise ConfigurationError("TwelveData API key is required")
    
    async def read_data(self) -> List[Candle]:
        """
        Read data from the configured source.
        
        Returns:
            List of Candle objects
            
        Raises:
            DataError: If data reading fails
            ConfigurationError: If configuration is invalid
        """
        try:
            logger.info(f"Reading data from {self.source_type.value} source")
            
            if self.source_type == DataSourceType.CSV:
                return await self._read_csv_data()

            elif self.source_type == DataSourceType.BINANCE:
                return await self._read_binance_data()

            elif self.source_type == DataSourceType.TWELVEDATA:
                return await self._read_twelvedata_data()

            elif self.source_type == DataSourceType.DUAL:
                # For dual mode, default to binance unless symbol suggests otherwise
                return await self._read_binance_data()

            else:
                raise DataError(f"Unsupported data source: {self.source_type.value}")
                
        except Exception as e:
            logger.error(f"Failed to read data from {self.source_type.value}: {str(e)}")
            raise
    
    async def _read_csv_data(self) -> List[Candle]:
        """Read data from CSV file."""
        try:
            reader = CSVReader(self.config.csv.path)
            candles = await reader.read_async()
            
            logger.info(f"Successfully read {len(candles)} candles from CSV")
            return candles
            
        except Exception as e:
            raise DataError(f"Failed to read CSV data: {str(e)}")
    
    async def _read_binance_data(self) -> List[Candle]:
        """Read data from Binance API."""
        try:
            async with APIReader() as api_reader:
                candles = await api_reader.read_binance(
                    symbol=self.config.symbol,
                    interval=self.config.interval,
                    limit=self.config.limit,
                    endpoint=self.config.binance.endpoint,
                    api_key=self.config.binance.api_key or None
                )
            
            logger.info(f"Successfully read {len(candles)} candles from Binance")
            return candles
            
        except Exception as e:
            raise DataError(f"Failed to read Binance data: {str(e)}")
    
    async def _read_twelvedata_data(self) -> List[Candle]:
        """Read data from TwelveData API."""
        try:
            async with APIReader() as api_reader:
                candles = await api_reader.read_twelvedata(
                    symbol=self.config.twelvedata.symbol or self.config.symbol,
                    interval=self.config.twelvedata.interval or self.config.interval,
                    output_size=self.config.output_size,
                    endpoint=self.config.twelvedata.endpoint,
                    api_key=self.config.twelvedata.apikey
                )
            
            logger.info(f"Successfully read {len(candles)} candles from TwelveData")
            return candles
            
        except Exception as e:
            raise DataError(f"Failed to read TwelveData data: {str(e)}")
    
    def read_data_sync(self) -> List[Candle]:
        """
        Read data synchronously (blocking).
        
        Returns:
            List of Candle objects
        """
        return asyncio.run(self.read_data())
    
    async def test_connection(self) -> bool:
        """
        Test connection to the data source.
        
        Returns:
            True if connection is successful, False otherwise
        """
        try:
            logger.info(f"Testing connection to {self.source_type.value}")
            
            if self.source_type == DataSourceType.CSV:
                # For CSV, just check if file exists and is readable
                reader = CSVReader(self.config.csv.path)
                info = reader.get_info()
                return 'error' not in info
            
            elif self.source_type == DataSourceType.BINANCE:
                # Try to fetch a small amount of data
                async with APIReader() as api_reader:
                    candles = await api_reader.read_binance(
                        symbol=self.config.symbol,
                        interval=self.config.interval,
                        limit=1,  # Just one candle for testing
                        endpoint=self.config.binance.endpoint,
                        api_key=self.config.binance.api_key or None
                    )
                return len(candles) > 0
            
            elif self.source_type == DataSourceType.TWELVEDATA:
                # Try to fetch a small amount of data
                async with APIReader() as api_reader:
                    candles = await api_reader.read_twelvedata(
                        symbol=self.config.twelvedata.symbol or self.config.symbol,
                        interval=self.config.twelvedata.interval or self.config.interval,
                        output_size=1,  # Just one candle for testing
                        endpoint=self.config.twelvedata.endpoint,
                        api_key=self.config.twelvedata.apikey
                    )
                return len(candles) > 0
            
            return False
            
        except Exception as e:
            logger.error(f"Connection test failed: {str(e)}")
            return False
    
    def get_source_info(self) -> dict:
        """
        Get information about the current data source.
        
        Returns:
            Dictionary with source information
        """
        info = {
            'source_type': self.source_type.value,
            'symbol': self.config.symbol,
            'interval': self.config.interval,
        }
        
        if self.source_type == DataSourceType.CSV:
            info.update({
                'file_path': self.config.csv.path,
            })
        
        elif self.source_type == DataSourceType.BINANCE:
            info.update({
                'endpoint': self.config.binance.endpoint,
                'limit': self.config.limit,
                'has_api_key': bool(self.config.binance.api_key),
            })
        
        elif self.source_type == DataSourceType.TWELVEDATA:
            info.update({
                'endpoint': self.config.twelvedata.endpoint,
                'output_size': self.config.output_size,
                'has_api_key': bool(self.config.twelvedata.apikey),
            })
        
        return info
    
    async def get_latest_candle(self) -> Optional[Candle]:
        """
        Get the most recent candle from the data source.
        
        Returns:
            Latest Candle object or None if no data available
        """
        try:
            if self.source_type == DataSourceType.CSV:
                # For CSV, read all data and return the last candle
                candles = await self.read_data()
                return candles[-1] if candles else None
            
            elif self.source_type == DataSourceType.BINANCE:
                # For Binance, fetch just one candle
                async with APIReader() as api_reader:
                    candles = await api_reader.read_binance(
                        symbol=self.config.symbol,
                        interval=self.config.interval,
                        limit=1,
                        endpoint=self.config.binance.endpoint,
                        api_key=self.config.binance.api_key or None
                    )
                return candles[-1] if candles else None
            
            elif self.source_type == DataSourceType.TWELVEDATA:
                # For TwelveData, fetch just one candle
                async with APIReader() as api_reader:
                    candles = await api_reader.read_twelvedata(
                        symbol=self.config.twelvedata.symbol or self.config.symbol,
                        interval=self.config.twelvedata.interval or self.config.interval,
                        output_size=1,
                        endpoint=self.config.twelvedata.endpoint,
                        api_key=self.config.twelvedata.apikey
                    )
                return candles[-1] if candles else None
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get latest candle: {str(e)}")
            return None
    
    def __str__(self) -> str:
        """String representation of the data reader."""
        return f"DataReader(source={self.source_type.value}, symbol={self.config.symbol})"
    
    def __repr__(self) -> str:
        """Detailed representation of the data reader."""
        return (f"DataReader(source_type={self.source_type}, "
                f"symbol='{self.config.symbol}', interval='{self.config.interval}')")


# Convenience functions
async def read_market_data(config: TradingConfig) -> List[Candle]:
    """
    Convenience function to read market data.
    
    Args:
        config: Trading configuration
        
    Returns:
        List of Candle objects
    """
    reader = DataReader(config)
    return await reader.read_data()


def read_market_data_sync(config: TradingConfig) -> List[Candle]:
    """
    Convenience function to read market data synchronously.
    
    Args:
        config: Trading configuration
        
    Returns:
        List of Candle objects
    """
    reader = DataReader(config)
    return reader.read_data_sync()
