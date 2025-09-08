#!/usr/bin/env python3
"""
Dual Source Data Reader - Intelligently uses Binance for crypto and TwelveData for forex
"""

import asyncio
from typing import List, Dict, Any, Optional
from trading_engine.data.data_reader import DataReader
from trading_engine.core.config import TradingConfig


class DualSourceReader:
    """Smart data reader that uses appropriate source based on symbol type."""
    
    def __init__(self, config: TradingConfig):
        self.config = config
        self.data_reader = DataReader(config)
        
        # Define symbol patterns
        self.crypto_patterns = [
            'USDT', 'USDC', 'BTC', 'ETH', 'BNB', 'ADA', 'XRP', 'SOL', 
            'DOGE', 'AVAX', 'DOT', 'MATIC', 'LINK', 'UNI', 'LTC'
        ]
        
        self.forex_patterns = [
            'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'CHF', 'NZD',
            'EUR/USD', 'GBP/USD', 'USD/JPY', 'AUD/USD', 'USD/CAD'
        ]
    
    def detect_symbol_type(self, symbol: str) -> str:
        """Detect if symbol is crypto or forex."""
        symbol_upper = symbol.upper()

        # Check for crypto patterns first (more specific)
        if 'USDT' in symbol_upper or 'USDC' in symbol_upper:
            return 'crypto'

        # Check for forex patterns (contains slash or known forex pairs)
        if '/' in symbol_upper:
            for pattern in self.forex_patterns:
                if pattern in symbol_upper:
                    return 'forex'

        # Check for other crypto patterns
        for pattern in self.crypto_patterns:
            if pattern in symbol_upper:
                return 'crypto'

        # Default to crypto for unknown symbols
        return 'crypto'

    def convert_interval_for_twelvedata(self, interval: str) -> str:
        """Convert interval format for TwelveData API."""
        # TwelveData interval mapping
        interval_map = {
            '1m': '1min',
            '3m': '3min',  # Not supported by TwelveData, fallback to 5min
            '5m': '5min',
            '15m': '15min',
            '30m': '30min',
            '1h': '1h',
            '2h': '2h',
            '4h': '4h',
            '6h': '6h',    # Not supported, fallback to 4h
            '8h': '8h',
            '12h': '12h',  # Not supported, fallback to 8h
            '1d': '1day',
            '3d': '3day',  # Not supported, fallback to 1day
            '1w': '1week',
            '1M': '1month'
        }

        # Handle unsupported intervals with fallbacks
        if interval == '3m':
            print(f"⚠️  TwelveData doesn't support 3m, using 5min instead")
            return '5min'
        elif interval == '6h':
            print(f"⚠️  TwelveData doesn't support 6h, using 4h instead")
            return '4h'
        elif interval == '12h':
            print(f"⚠️  TwelveData doesn't support 12h, using 8h instead")
            return '8h'
        elif interval == '3d':
            print(f"⚠️  TwelveData doesn't support 3d, using 1day instead")
            return '1day'

        return interval_map.get(interval, interval)
    
    def get_optimal_source(self, symbol: str) -> str:
        """Get the optimal data source for a given symbol."""
        symbol_type = self.detect_symbol_type(symbol)
        
        if symbol_type == 'crypto':
            return 'binance'
        elif symbol_type == 'forex':
            return 'twelvedata'
        else:
            return self.config.dual.default_source if hasattr(self.config, 'dual') else 'binance'
    
    async def read_data_smart(self, symbol: str = None, source: str = None) -> List:
        """Read data using the optimal source for the symbol."""
        if symbol is None:
            symbol = self.config.symbol

        if source is None:
            source = self.get_optimal_source(symbol)

        print(f"🎯 Smart Source Selection:")
        print(f"   Symbol: {symbol}")
        print(f"   Detected Type: {self.detect_symbol_type(symbol)}")
        print(f"   Using Source: {source.upper()}")

        # Create a new DataReader with the correct source
        from trading_engine.core.config import TradingConfig

        # Create temporary config for this request (preserve original interval)
        temp_config = TradingConfig.load_from_toml('config/config.toml')
        temp_config.source = source
        temp_config.symbol = symbol
        temp_config.interval = self.config.interval  # Preserve the original interval!

        # Also set the source-specific interval to override any defaults
        if source == 'twelvedata':
            # Convert interval format for TwelveData API
            converted_interval = self.convert_interval_for_twelvedata(self.config.interval)
            temp_config.interval = converted_interval
            temp_config.twelvedata.interval = converted_interval
        elif source == 'binance':
            # Binance doesn't have a separate interval setting, uses main config
            pass

        # Adjust symbol format and override source-specific symbol for TwelveData
        if source == 'twelvedata':
            # For forex pairs, use the symbol as-is
            if '/' in symbol:
                temp_config.twelvedata.symbol = symbol
            # Convert crypto symbols to TwelveData format
            elif 'USDT' in symbol:
                converted_symbol = symbol.replace('USDT', '/USD')
                temp_config.symbol = converted_symbol
                temp_config.twelvedata.symbol = converted_symbol
            elif 'BTC' in symbol and symbol != 'BTC':
                converted_symbol = symbol.replace('BTC', '/BTC')
                temp_config.symbol = converted_symbol
                temp_config.twelvedata.symbol = converted_symbol
            else:
                # For other forex symbols, use as-is
                temp_config.twelvedata.symbol = symbol

        # Create new data reader with correct config
        temp_reader = DataReader(temp_config)
        candles = await temp_reader.read_data()
        return candles
    
    async def compare_sources(self, symbol: str) -> Dict[str, Any]:
        """Compare data from both sources for the same symbol."""
        results = {}
        
        # Try Binance
        try:
            binance_data = await self.read_data_smart(symbol, 'binance')
            results['binance'] = {
                'success': True,
                'candles': len(binance_data),
                'latest_price': binance_data[-1].close if binance_data else None,
                'data': binance_data
            }
        except Exception as e:
            results['binance'] = {
                'success': False,
                'error': str(e),
                'candles': 0,
                'latest_price': None
            }
        
        # Try TwelveData
        try:
            # Convert symbol for TwelveData
            td_symbol = symbol
            if 'USDT' in symbol:
                td_symbol = symbol.replace('USDT', '/USD')
            
            twelvedata_data = await self.read_data_smart(td_symbol, 'twelvedata')
            results['twelvedata'] = {
                'success': True,
                'candles': len(twelvedata_data),
                'latest_price': twelvedata_data[-1].close if twelvedata_data else None,
                'data': twelvedata_data
            }
        except Exception as e:
            results['twelvedata'] = {
                'success': False,
                'error': str(e),
                'candles': 0,
                'latest_price': None
            }
        
        return results


async def test_dual_sources():
    """Test the dual source system."""
    print("🌟 DUAL SOURCE DATA READER TEST")
    print("=" * 60)
    
    # Load config
    config = TradingConfig.load_from_toml('config/config.toml')
    reader = DualSourceReader(config)
    
    # Test symbols
    test_symbols = [
        'BTCUSDT',    # Crypto - should use Binance
        'EUR/USD',    # Forex - should use TwelveData
        'ETHUSDT',    # Crypto - should use Binance
        'GBP/USD',    # Forex - should use TwelveData
    ]
    
    for symbol in test_symbols:
        print(f"\n📊 TESTING SYMBOL: {symbol}")
        print("-" * 40)
        
        try:
            candles = await reader.read_data_smart(symbol)
            if candles:
                print(f"✅ Success: {len(candles)} candles")
                print(f"💰 Latest Price: ${candles[-1].close:,.2f}")
                print(f"📈 Price Range: ${candles[-1].low:,.2f} - ${candles[-1].high:,.2f}")
            else:
                print("❌ No data received")
                
        except Exception as e:
            print(f"❌ Error: {e}")
    
    # Test source comparison
    print(f"\n🔍 SOURCE COMPARISON: BTCUSDT")
    print("-" * 40)
    
    try:
        comparison = await reader.compare_sources('BTCUSDT')
        
        for source, data in comparison.items():
            print(f"\n{source.upper()}:")
            if data['success']:
                print(f"   ✅ Success: {data['candles']} candles")
                print(f"   💰 Price: ${data['latest_price']:,.2f}")
            else:
                print(f"   ❌ Failed: {data['error']}")
                
    except Exception as e:
        print(f"❌ Comparison error: {e}")


if __name__ == "__main__":
    asyncio.run(test_dual_sources())
