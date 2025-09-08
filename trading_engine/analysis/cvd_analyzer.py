"""Cumulative Volume Delta (CVD) analysis implementation."""

import numpy as np
import pandas as pd
from typing import List, Optional, Union

from ..core.candle import Candle
from loguru import logger


def _compute_cvd_numba(opens: np.ndarray, closes: np.ndarray, volumes: np.ndarray) -> np.ndarray:
    """
    Numba-optimized CVD computation for performance.
    
    Args:
        opens: Array of open prices
        closes: Array of close prices
        volumes: Array of volumes
        
    Returns:
        Array of cumulative volume delta values
    """
    n = len(opens)
    cvd_series = np.zeros(n)
    cumulative_delta = 0.0
    
    for i in range(n):
        delta = 0.0
        
        if closes[i] > opens[i]:
            # Bullish candle - buy pressure
            delta = volumes[i]
        elif closes[i] < opens[i]:
            # Bearish candle - sell pressure
            delta = -volumes[i]
        # Neutral candle (close == open): delta remains 0
        
        cumulative_delta += delta
        cvd_series[i] = cumulative_delta
    
    return cvd_series


class CVDAnalyzer:
    """
    Cumulative Volume Delta (CVD) analyzer.
    
    CVD is a technical indicator that tracks the cumulative difference between
    buying and selling pressure based on candle direction and volume.
    
    Features:
    - Basic CVD calculation
    - CVD divergence detection
    - CVD trend analysis
    - Performance optimized with Numba
    """
    
    def __init__(self):
        """Initialize CVD analyzer."""
        self.cumulative_delta = 0.0
        self.reset()
    
    def reset(self) -> None:
        """Reset internal state for fresh calculations."""
        self.cumulative_delta = 0.0
        logger.debug("CVD analyzer state reset")
    
    def compute_cvd(self, candles: Union[List[Candle], pd.DataFrame]) -> np.ndarray:
        """
        Compute Cumulative Volume Delta for a series of candles.
        
        Args:
            candles: List of Candle objects or pandas DataFrame with OHLCV data
            
        Returns:
            NumPy array of CVD values
        """
        if not candles:
            logger.warning("Empty candles list provided to CVD analyzer")
            return np.array([])
        
        # Convert to arrays for processing
        if isinstance(candles, list):
            opens = np.array([c.open for c in candles])
            closes = np.array([c.close for c in candles])
            volumes = np.array([c.volume for c in candles], dtype=np.float64)
        elif isinstance(candles, pd.DataFrame):
            opens = candles['open'].values
            closes = candles['close'].values
            volumes = candles['volume'].values.astype(np.float64)
        else:
            raise ValueError("Candles must be a list of Candle objects or pandas DataFrame")
        
        # Use Numba-optimized computation
        cvd_series = _compute_cvd_numba(opens, closes, volumes)
        
        # Update internal state
        if len(cvd_series) > 0:
            self.cumulative_delta = cvd_series[-1]
        
        logger.debug(f"Computed CVD for {len(cvd_series)} candles, latest CVD: {self.cumulative_delta:.2f}")
        return cvd_series
    
    def latest_cvd(self) -> float:
        """
        Get the latest computed CVD value.
        
        Returns:
            Latest CVD value
        """
        return self.cumulative_delta
    
    def compute_cvd_delta(self, candles: Union[List[Candle], pd.DataFrame]) -> np.ndarray:
        """
        Compute CVD delta (change) for each candle.
        
        Args:
            candles: List of Candle objects or pandas DataFrame
            
        Returns:
            NumPy array of CVD delta values
        """
        cvd_series = self.compute_cvd(candles)
        
        if len(cvd_series) <= 1:
            return np.array([])
        
        # Calculate delta (difference between consecutive CVD values)
        cvd_delta = np.diff(cvd_series)
        
        # Prepend 0 for the first candle (no previous value to compare)
        cvd_delta = np.concatenate([[0], cvd_delta])
        
        return cvd_delta
    
    def detect_cvd_divergence(
        self,
        candles: Union[List[Candle], pd.DataFrame],
        price_series: Optional[np.ndarray] = None,
        lookback: int = 20,
        min_strength: float = 0.7
    ) -> dict:
        """
        Detect CVD divergences with price action.
        
        Args:
            candles: List of Candle objects or pandas DataFrame
            price_series: Optional price series (uses close prices if not provided)
            lookback: Number of periods to look back for divergence
            min_strength: Minimum correlation strength to consider divergence
            
        Returns:
            Dictionary with divergence information
        """
        cvd_series = self.compute_cvd(candles)
        
        if len(cvd_series) < lookback:
            return {'bullish_divergence': False, 'bearish_divergence': False, 'strength': 0.0}
        
        # Use close prices if no price series provided
        if price_series is None:
            if isinstance(candles, list):
                price_series = np.array([c.close for c in candles])
            else:
                price_series = candles['close'].values
        
        # Get recent data
        recent_cvd = cvd_series[-lookback:]
        recent_prices = price_series[-lookback:]
        
        # Calculate correlation
        correlation = np.corrcoef(recent_cvd, recent_prices)[0, 1]
        
        # Detect divergences
        bullish_divergence = False
        bearish_divergence = False
        
        if not np.isnan(correlation):
            # Strong negative correlation suggests divergence
            if correlation < -min_strength:
                # Check if price is making lower lows while CVD makes higher lows
                price_trend = np.polyfit(range(len(recent_prices)), recent_prices, 1)[0]
                cvd_trend = np.polyfit(range(len(recent_cvd)), recent_cvd, 1)[0]
                
                if price_trend < 0 and cvd_trend > 0:
                    bullish_divergence = True
                elif price_trend > 0 and cvd_trend < 0:
                    bearish_divergence = True
        
        return {
            'bullish_divergence': bullish_divergence,
            'bearish_divergence': bearish_divergence,
            'correlation': correlation if not np.isnan(correlation) else 0.0,
            'strength': abs(correlation) if not np.isnan(correlation) else 0.0
        }
    
    def analyze_cvd_trend(
        self,
        candles: Union[List[Candle], pd.DataFrame],
        short_period: int = 10,
        long_period: int = 20
    ) -> dict:
        """
        Analyze CVD trend using moving averages.
        
        Args:
            candles: List of Candle objects or pandas DataFrame
            short_period: Short-term moving average period
            long_period: Long-term moving average period
            
        Returns:
            Dictionary with trend analysis
        """
        cvd_series = self.compute_cvd(candles)
        
        if len(cvd_series) < long_period:
            return {
                'trend': 'insufficient_data',
                'short_ma': 0.0,
                'long_ma': 0.0,
                'signal': 'hold'
            }
        
        # Calculate moving averages
        short_ma = np.mean(cvd_series[-short_period:])
        long_ma = np.mean(cvd_series[-long_period:])
        
        # Determine trend
        if short_ma > long_ma:
            trend = 'bullish'
            signal = 'buy'
        elif short_ma < long_ma:
            trend = 'bearish'
            signal = 'sell'
        else:
            trend = 'neutral'
            signal = 'hold'
        
        # Calculate trend strength
        ma_diff = abs(short_ma - long_ma)
        avg_cvd = np.mean(np.abs(cvd_series[-long_period:]))
        strength = ma_diff / avg_cvd if avg_cvd > 0 else 0.0
        
        return {
            'trend': trend,
            'short_ma': short_ma,
            'long_ma': long_ma,
            'signal': signal,
            'strength': min(strength, 1.0)  # Cap at 1.0
        }
    
    def get_cvd_statistics(self, candles: Union[List[Candle], pd.DataFrame]) -> dict:
        """
        Get comprehensive CVD statistics.
        
        Args:
            candles: List of Candle objects or pandas DataFrame
            
        Returns:
            Dictionary with CVD statistics
        """
        cvd_series = self.compute_cvd(candles)
        cvd_delta = self.compute_cvd_delta(candles)
        
        if len(cvd_series) == 0:
            return {}
        
        stats = {
            'latest_cvd': cvd_series[-1] if len(cvd_series) > 0 else 0.0,
            'min_cvd': np.min(cvd_series),
            'max_cvd': np.max(cvd_series),
            'mean_cvd': np.mean(cvd_series),
            'std_cvd': np.std(cvd_series),
            'total_volume': np.sum([c.volume for c in candles] if isinstance(candles, list) else candles['volume']),
            'positive_deltas': np.sum(cvd_delta > 0),
            'negative_deltas': np.sum(cvd_delta < 0),
            'neutral_deltas': np.sum(cvd_delta == 0),
        }
        
        # Add percentage statistics
        total_candles = len(cvd_series)
        if total_candles > 0:
            stats.update({
                'positive_delta_pct': (stats['positive_deltas'] / total_candles) * 100,
                'negative_delta_pct': (stats['negative_deltas'] / total_candles) * 100,
                'neutral_delta_pct': (stats['neutral_deltas'] / total_candles) * 100,
            })
        
        return stats
    
    def to_dataframe(self, candles: Union[List[Candle], pd.DataFrame]) -> pd.DataFrame:
        """
        Convert CVD analysis to pandas DataFrame.
        
        Args:
            candles: List of Candle objects or pandas DataFrame
            
        Returns:
            DataFrame with CVD analysis
        """
        cvd_series = self.compute_cvd(candles)
        cvd_delta = self.compute_cvd_delta(candles)
        
        if isinstance(candles, list):
            df = pd.DataFrame([c.to_dict() for c in candles])
        else:
            df = candles.copy()
        
        df['cvd'] = cvd_series
        df['cvd_delta'] = cvd_delta
        
        # Add CVD moving averages
        if len(cvd_series) >= 10:
            df['cvd_ma_10'] = pd.Series(cvd_series).rolling(10).mean()
        if len(cvd_series) >= 20:
            df['cvd_ma_20'] = pd.Series(cvd_series).rolling(20).mean()
        
        return df
    
    def __str__(self) -> str:
        """String representation of the CVD analyzer."""
        return f"CVDAnalyzer(latest_cvd={self.cumulative_delta:.2f})"
    
    def __repr__(self) -> str:
        """Detailed representation of the CVD analyzer."""
        return f"CVDAnalyzer(cumulative_delta={self.cumulative_delta})"
