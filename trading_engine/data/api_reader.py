"""Async API data reader for external market data sources."""

import asyncio
import aiohttp
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from urllib.parse import quote
import pandas as pd

from ..core.candle import Candle
from ..core.exceptions import APIError, DataError
from loguru import logger


class APIReader:
    """
    Async API reader for fetching market data from various sources.
    
    Supports:
    - Binance API
    - TwelveData API
    - Generic REST APIs returning OHLCV data
    """
    
    def __init__(self, timeout: int = 30, max_retries: int = 3):
        """
        Initialize API reader.
        
        Args:
            timeout: Request timeout in seconds
            max_retries: Maximum number of retry attempts
        """
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.max_retries = max_retries
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        self.session = aiohttp.ClientSession(timeout=self.timeout)
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.close()
    
    async def _make_request(self, url: str, headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Make HTTP request with retry logic.
        
        Args:
            url: Request URL
            headers: Optional request headers
            
        Returns:
            JSON response data
            
        Raises:
            APIError: If request fails after retries
        """
        if not self.session:
            raise APIError("Session not initialized. Use async context manager.")
        
        last_error = None
        
        for attempt in range(self.max_retries + 1):
            try:
                logger.debug(f"Making API request (attempt {attempt + 1}): {url}")
                
                async with self.session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        logger.debug(f"API request successful: {len(str(data))} bytes received")
                        return data
                    else:
                        error_text = await response.text()
                        raise APIError(
                            f"API request failed: {response.status}",
                            status_code=response.status,
                            details=error_text
                        )
            
            except aiohttp.ClientError as e:
                last_error = APIError(f"Network error: {str(e)}")
                if attempt < self.max_retries:
                    wait_time = 2 ** attempt  # Exponential backoff
                    logger.warning(f"Request failed, retrying in {wait_time}s: {str(e)}")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Request failed after {self.max_retries + 1} attempts")
            
            except Exception as e:
                last_error = APIError(f"Unexpected error: {str(e)}")
                break
        
        raise last_error or APIError("Request failed for unknown reason")
    
    async def read_binance(
        self,
        symbol: str,
        interval: str,
        limit: int = 100,
        endpoint: str = "https://api.binance.com/api/v3/klines",
        api_key: Optional[str] = None
    ) -> List[Candle]:
        """
        Fetch data from Binance API.
        
        Args:
            symbol: Trading symbol (e.g., "BTCUSDT")
            interval: Candle interval (e.g., "4h")
            limit: Number of candles to fetch
            endpoint: Binance API endpoint
            api_key: Optional API key for higher rate limits
            
        Returns:
            List of Candle objects
            
        Raises:
            APIError: If API request fails
            DataError: If data parsing fails
        """
        try:
            # Build request URL
            url = f"{endpoint}?symbol={symbol}&interval={interval}&limit={limit}"
            
            # Add headers if API key provided
            headers = {}
            if api_key:
                headers['X-MBX-APIKEY'] = api_key
            
            # Make request
            data = await self._make_request(url, headers)
            
            # Parse Binance response format
            candles = []
            for item in data:
                if len(item) < 6:
                    logger.warning(f"Incomplete candle data: {item}")
                    continue
                
                # Binance format: [timestamp, open, high, low, close, volume, ...]
                timestamp = datetime.fromtimestamp(int(item[0]) / 1000).isoformat()
                
                candle = Candle(
                    timestamp=timestamp,
                    open=float(item[1]),
                    high=float(item[2]),
                    low=float(item[3]),
                    close=float(item[4]),
                    volume=int(float(item[5]))
                )
                candles.append(candle)
            
            logger.info(f"Successfully fetched {len(candles)} candles from Binance for {symbol}")
            return candles
            
        except APIError:
            raise
        except Exception as e:
            raise DataError(f"Failed to parse Binance data: {str(e)}")
    
    async def read_twelvedata(
        self,
        symbol: str,
        interval: str,
        output_size: int = 500,
        endpoint: str = "https://api.twelvedata.com/time_series",
        api_key: str = ""
    ) -> List[Candle]:
        """
        Fetch data from TwelveData API.
        
        Args:
            symbol: Trading symbol (e.g., "BTC/USD")
            interval: Candle interval (e.g., "4h")
            output_size: Number of candles to fetch
            endpoint: TwelveData API endpoint
            api_key: TwelveData API key (required)
            
        Returns:
            List of Candle objects
            
        Raises:
            APIError: If API request fails
            DataError: If data parsing fails
        """
        if not api_key:
            raise APIError("TwelveData API key is required")
        
        try:
            # Encode symbol for URL
            encoded_symbol = quote(symbol)
            
            # Build request URL
            url = (f"{endpoint}?symbol={encoded_symbol}&interval={interval}"
                   f"&outputsize={output_size}&apikey={api_key}")
            
            # Make request
            data = await self._make_request(url)
            
            # Check for API errors
            if 'status' in data and data['status'] == 'error':
                raise APIError(f"TwelveData API error: {data.get('message', 'Unknown error')}")
            
            # Parse TwelveData response format
            candles = []
            values = data.get('values', [])
            
            for item in values:
                timestamp = item.get('datetime', '')
                
                # Convert timestamp to ISO format
                if timestamp:
                    try:
                        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                        timestamp = dt.isoformat()
                    except ValueError:
                        logger.warning(f"Invalid timestamp format: {timestamp}")
                        continue
                
                candle = Candle(
                    timestamp=timestamp,
                    open=float(item.get('open', 0)),
                    high=float(item.get('high', 0)),
                    low=float(item.get('low', 0)),
                    close=float(item.get('close', 0)),
                    volume=int(float(item.get('volume', 0)))
                )
                candles.append(candle)
            
            # TwelveData returns newest first, reverse for chronological order
            candles.reverse()
            
            logger.info(f"Successfully fetched {len(candles)} candles from TwelveData for {symbol}")
            return candles
            
        except APIError:
            raise
        except Exception as e:
            raise DataError(f"Failed to parse TwelveData data: {str(e)}")
    
    async def read_generic_ohlcv(
        self,
        url: str,
        headers: Optional[Dict[str, str]] = None,
        parser_func: Optional[callable] = None
    ) -> List[Candle]:
        """
        Fetch data from a generic OHLCV API.
        
        Args:
            url: API endpoint URL
            headers: Optional request headers
            parser_func: Optional custom parser function
            
        Returns:
            List of Candle objects
            
        Raises:
            APIError: If API request fails
            DataError: If data parsing fails
        """
        try:
            data = await self._make_request(url, headers)
            
            if parser_func:
                return parser_func(data)
            else:
                # Default parser - assumes standard OHLCV format
                return self._parse_generic_ohlcv(data)
                
        except APIError:
            raise
        except Exception as e:
            raise DataError(f"Failed to fetch generic OHLCV data: {str(e)}")
    
    def _parse_generic_ohlcv(self, data: Dict[str, Any]) -> List[Candle]:
        """
        Parse generic OHLCV data format.
        
        Args:
            data: Raw API response data
            
        Returns:
            List of Candle objects
        """
        candles = []
        
        # Try to find OHLCV data in common formats
        if isinstance(data, list):
            # Array format
            for item in data:
                if isinstance(item, dict):
                    candle = self._parse_ohlcv_dict(item)
                    if candle:
                        candles.append(candle)
        elif isinstance(data, dict):
            # Object format - look for common keys
            for key in ['data', 'candles', 'ohlcv', 'values']:
                if key in data and isinstance(data[key], list):
                    for item in data[key]:
                        candle = self._parse_ohlcv_dict(item)
                        if candle:
                            candles.append(candle)
                    break
        
        return candles
    
    def _parse_ohlcv_dict(self, item: Dict[str, Any]) -> Optional[Candle]:
        """
        Parse a single OHLCV dictionary.
        
        Args:
            item: Dictionary containing OHLCV data
            
        Returns:
            Candle object or None if parsing fails
        """
        try:
            # Common timestamp keys
            timestamp = None
            for ts_key in ['timestamp', 'datetime', 'time', 'date']:
                if ts_key in item:
                    timestamp = str(item[ts_key])
                    break
            
            if not timestamp:
                return None
            
            # Common OHLCV keys
            open_val = float(item.get('open', item.get('o', 0)))
            high_val = float(item.get('high', item.get('h', 0)))
            low_val = float(item.get('low', item.get('l', 0)))
            close_val = float(item.get('close', item.get('c', 0)))
            volume_val = int(float(item.get('volume', item.get('v', 0))))
            
            return Candle(
                timestamp=timestamp,
                open=open_val,
                high=high_val,
                low=low_val,
                close=close_val,
                volume=volume_val
            )
            
        except (ValueError, KeyError, TypeError) as e:
            logger.warning(f"Failed to parse OHLCV item: {e}")
            return None


# Convenience functions for backward compatibility
async def read_binance_data(
    symbol: str,
    interval: str,
    limit: int = 100,
    endpoint: str = "https://api.binance.com/api/v3/klines",
    api_key: Optional[str] = None
) -> List[Candle]:
    """Convenience function to read Binance data."""
    async with APIReader() as reader:
        return await reader.read_binance(symbol, interval, limit, endpoint, api_key)


async def read_twelvedata_data(
    symbol: str,
    interval: str,
    output_size: int = 500,
    endpoint: str = "https://api.twelvedata.com/time_series",
    api_key: str = ""
) -> List[Candle]:
    """Convenience function to read TwelveData data."""
    async with APIReader() as reader:
        return await reader.read_twelvedata(symbol, interval, output_size, endpoint, api_key)
