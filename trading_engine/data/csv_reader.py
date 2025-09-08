"""CSV data reader for historical market data."""

import pandas as pd
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import datetime
import asyncio

from ..core.candle import Candle
from ..core.exceptions import DataError
from loguru import logger


class CSVReader:
    """
    CSV reader for loading historical OHLCV data from files.
    
    Supports various CSV formats and provides flexible column mapping.
    """
    
    def __init__(self, file_path: str):
        """
        Initialize CSV reader.
        
        Args:
            file_path: Path to the CSV file
        """
        self.file_path = Path(file_path)
        if not self.file_path.exists():
            raise DataError(f"CSV file does not exist: {file_path}")
    
    def read(self, **kwargs) -> List[Candle]:
        """
        Read candles from CSV file synchronously.
        
        Args:
            **kwargs: Additional arguments for pandas.read_csv()
            
        Returns:
            List of Candle objects
            
        Raises:
            DataError: If CSV reading or parsing fails
        """
        try:
            logger.info(f"Reading CSV file: {self.file_path}")
            
            # Default CSV reading parameters
            csv_params = {
                'parse_dates': False,  # We'll handle date parsing manually
                'index_col': None,
                **kwargs
            }
            
            # Read CSV file
            df = pd.read_csv(self.file_path, **csv_params)
            
            if df.empty:
                logger.warning("CSV file is empty")
                return []
            
            # Parse candles from DataFrame
            candles = self._parse_dataframe(df)
            
            logger.info(f"Successfully loaded {len(candles)} candles from CSV")
            return candles
            
        except Exception as e:
            raise DataError(f"Failed to read CSV file: {str(e)}")
    
    async def read_async(self, **kwargs) -> List[Candle]:
        """
        Read candles from CSV file asynchronously.
        
        Args:
            **kwargs: Additional arguments for pandas.read_csv()
            
        Returns:
            List of Candle objects
        """
        # Run synchronous read in thread pool
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.read, **kwargs)
    
    def _parse_dataframe(self, df: pd.DataFrame) -> List[Candle]:
        """
        Parse DataFrame into Candle objects.
        
        Args:
            df: Pandas DataFrame with OHLCV data
            
        Returns:
            List of Candle objects
        """
        # Detect column mapping
        column_mapping = self._detect_columns(df)
        
        if not column_mapping:
            raise DataError("Could not detect OHLCV columns in CSV file")
        
        candles = []
        
        for _, row in df.iterrows():
            try:
                # Extract values using column mapping
                timestamp = self._parse_timestamp(row[column_mapping['timestamp']])
                open_val = float(row[column_mapping['open']])
                high_val = float(row[column_mapping['high']])
                low_val = float(row[column_mapping['low']])
                close_val = float(row[column_mapping['close']])
                volume_val = int(float(row[column_mapping['volume']]))
                
                # Calculate change percent if not provided
                change_percent = 0.0
                if 'change_percent' in column_mapping:
                    change_percent = float(row[column_mapping['change_percent']])
                elif open_val != 0:
                    change_percent = ((close_val - open_val) / open_val) * 100
                
                candle = Candle(
                    timestamp=timestamp,
                    open=open_val,
                    high=high_val,
                    low=low_val,
                    close=close_val,
                    volume=volume_val,
                    change_percent=change_percent
                )
                
                candles.append(candle)
                
            except (ValueError, KeyError, TypeError) as e:
                logger.warning(f"Skipping invalid row: {e}")
                continue
        
        # Sort by timestamp to ensure chronological order
        candles.sort(key=lambda x: x.timestamp)
        
        return candles
    
    def _detect_columns(self, df: pd.DataFrame) -> Optional[Dict[str, str]]:
        """
        Detect column names for OHLCV data.
        
        Args:
            df: Pandas DataFrame
            
        Returns:
            Dictionary mapping data types to column names
        """
        columns = [col.lower().strip() for col in df.columns]
        mapping = {}
        
        # Timestamp/Date column patterns
        timestamp_patterns = [
            'timestamp', 'datetime', 'date', 'time', 'date_time',
            'ts', 'dt', 'created_at', 'candle_begin_time'
        ]
        
        # OHLCV column patterns
        ohlcv_patterns = {
            'open': ['open', 'o', 'open_price', 'opening'],
            'high': ['high', 'h', 'high_price', 'highest'],
            'low': ['low', 'l', 'low_price', 'lowest'],
            'close': ['close', 'c', 'close_price', 'closing', 'last'],
            'volume': ['volume', 'vol', 'v', 'base_volume', 'volume_traded']
        }
        
        # Optional columns
        optional_patterns = {
            'change_percent': ['change_percent', 'change%', 'pct_change', 'percent_change']
        }
        
        # Find timestamp column
        for pattern in timestamp_patterns:
            for i, col in enumerate(columns):
                if pattern in col:
                    mapping['timestamp'] = df.columns[i]
                    break
            if 'timestamp' in mapping:
                break
        
        # Find OHLCV columns
        for data_type, patterns in ohlcv_patterns.items():
            for pattern in patterns:
                for i, col in enumerate(columns):
                    if pattern == col or pattern in col:
                        mapping[data_type] = df.columns[i]
                        break
                if data_type in mapping:
                    break
        
        # Find optional columns
        for data_type, patterns in optional_patterns.items():
            for pattern in patterns:
                for i, col in enumerate(columns):
                    if pattern in col:
                        mapping[data_type] = df.columns[i]
                        break
                if data_type in mapping:
                    break
        
        # Check if we have all required columns
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        if not all(col in mapping for col in required_columns):
            logger.error(f"Missing required columns. Found: {list(mapping.keys())}")
            logger.error(f"Available columns: {list(df.columns)}")
            return None
        
        return mapping
    
    def _parse_timestamp(self, timestamp_value: Any) -> str:
        """
        Parse timestamp value to ISO format string.
        
        Args:
            timestamp_value: Raw timestamp value from CSV
            
        Returns:
            ISO format timestamp string
        """
        if pd.isna(timestamp_value):
            raise ValueError("Timestamp is NaN")
        
        # If already a string, try to parse it
        if isinstance(timestamp_value, str):
            try:
                # Try common formats
                for fmt in [
                    '%Y-%m-%d %H:%M:%S',
                    '%Y-%m-%d',
                    '%d/%m/%Y %H:%M:%S',
                    '%d/%m/%Y',
                    '%m/%d/%Y %H:%M:%S',
                    '%m/%d/%Y',
                    '%Y-%m-%dT%H:%M:%S',
                    '%Y-%m-%dT%H:%M:%SZ'
                ]:
                    try:
                        dt = datetime.strptime(timestamp_value, fmt)
                        return dt.isoformat()
                    except ValueError:
                        continue
                
                # Try pandas parsing as fallback
                dt = pd.to_datetime(timestamp_value)
                return dt.isoformat()
                
            except Exception:
                # If all parsing fails, return as-is
                return str(timestamp_value)
        
        # If it's a number, assume it's a Unix timestamp
        elif isinstance(timestamp_value, (int, float)):
            try:
                # Handle both seconds and milliseconds
                if timestamp_value > 1e10:  # Milliseconds
                    dt = datetime.fromtimestamp(timestamp_value / 1000)
                else:  # Seconds
                    dt = datetime.fromtimestamp(timestamp_value)
                return dt.isoformat()
            except (ValueError, OSError):
                return str(timestamp_value)
        
        # For pandas Timestamp objects
        elif hasattr(timestamp_value, 'isoformat'):
            return timestamp_value.isoformat()
        
        # Fallback
        return str(timestamp_value)
    
    def get_info(self) -> Dict[str, Any]:
        """
        Get information about the CSV file.
        
        Returns:
            Dictionary with file information
        """
        try:
            df = pd.read_csv(self.file_path, nrows=5)  # Read first 5 rows for info
            
            return {
                'file_path': str(self.file_path),
                'file_size': self.file_path.stat().st_size,
                'columns': list(df.columns),
                'detected_columns': self._detect_columns(df),
                'sample_data': df.head().to_dict('records')
            }
        except Exception as e:
            return {
                'file_path': str(self.file_path),
                'error': str(e)
            }
    
    @staticmethod
    def create_sample_csv(file_path: str, num_candles: int = 100) -> None:
        """
        Create a sample CSV file with dummy OHLCV data.
        
        Args:
            file_path: Path where to create the sample file
            num_candles: Number of sample candles to generate
        """
        import random
        from datetime import timedelta
        
        # Generate sample data
        data = []
        base_price = 50000.0
        current_time = datetime.now()
        
        for i in range(num_candles):
            # Generate realistic OHLCV data
            open_price = base_price + random.uniform(-1000, 1000)
            close_price = open_price + random.uniform(-500, 500)
            high_price = max(open_price, close_price) + random.uniform(0, 200)
            low_price = min(open_price, close_price) - random.uniform(0, 200)
            volume = random.randint(1000, 10000)
            
            change_percent = ((close_price - open_price) / open_price) * 100
            
            data.append({
                'timestamp': (current_time - timedelta(hours=4*i)).isoformat(),
                'open': round(open_price, 2),
                'high': round(high_price, 2),
                'low': round(low_price, 2),
                'close': round(close_price, 2),
                'volume': volume,
                'change_percent': round(change_percent, 2)
            })
            
            base_price = close_price  # Use close as next base
        
        # Reverse to get chronological order
        data.reverse()
        
        # Create DataFrame and save
        df = pd.DataFrame(data)
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(file_path, index=False)
        
        logger.info(f"Created sample CSV file with {num_candles} candles: {file_path}")


# Convenience function
async def read_csv_data(file_path: str, **kwargs) -> List[Candle]:
    """
    Convenience function to read CSV data asynchronously.
    
    Args:
        file_path: Path to CSV file
        **kwargs: Additional arguments for pandas.read_csv()
        
    Returns:
        List of Candle objects
    """
    reader = CSVReader(file_path)
    return await reader.read_async(**kwargs)
