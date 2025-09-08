#!/usr/bin/env python3
"""
Test script to verify trading signals and backtesting fixes
"""

import asyncio
import sys
from trading_engine.core.config import TradingConfig
from dual_source_reader import DualSourceReader
from order_block_analyzer import OrderBlockAnalyzer
from backtesting_engine import BacktestingEngine

async def test_trading_signals():
    """Test trading signals generation with Order Blocks."""
    print("🧪 TESTING TRADING SIGNALS & BACKTESTING FIXES")
    print("=" * 50)
    
    try:
        # Load config
        config = TradingConfig.load_from_toml('config/config.toml')
        config.symbol = "EUR/USD"
        config.interval = "1h"
        config.limit = 100
        
        print(f"📊 Testing with {config.symbol} on {config.interval} timeframe")
        
        # Get market data
        reader = DualSourceReader(config)
        candles = await reader.read_data_smart("EUR/USD")
        
        if not candles or len(candles) < 50:
            print("❌ Insufficient data for testing")
            return
            
        print(f"✅ Loaded {len(candles)} candles")
        
        # Test Order Block detection
        analyzer = OrderBlockAnalyzer(config)
        order_blocks = analyzer.detect_order_blocks(candles)
        
        print(f"🎯 Detected {len(order_blocks)} Order Blocks")
        
        if order_blocks:
            for i, ob in enumerate(order_blocks[:3], 1):
                print(f"   OB #{i}: {ob.ob_type} | Score: {ob.score:.1f} | Entry: ${ob.entry_price:.4f}")
        
        # Test backtesting with more lenient parameters
        print("\n🔄 Testing Backtesting Engine...")
        engine = BacktestingEngine(config, initial_balance=10000, risk_percent=0.02)
        
        # Run a quick backtest
        results = await engine.run_backtest_with_live_data("EUR/USD")
        
        if results:
            print(f"✅ Backtest Results:")
            print(f"   Total Trades: {results.total_trades}")
            print(f"   Win Rate: {results.win_rate:.1f}%")
            print(f"   Total P&L: ${results.total_pnl:+.2f}")
            
            if results.total_trades == 0:
                print("⚠️  Still no trades generated - investigating signal generation...")
                
                # Test signal generation directly
                from trading_engine.analysis.cvd_analyzer import CVDAnalyzer
                cvd_analyzer = CVDAnalyzer(config)
                cvd_analysis = cvd_analyzer.analyze(candles)
                
                # Test signal generation for last few candles
                for i in range(max(20, len(candles)-10), len(candles)):
                    signal = engine.generate_trading_signals(candles, cvd_analysis, order_blocks, i)
                    if signal['signal'] != 'HOLD':
                        print(f"   Signal at candle {i}: {signal['signal']} (Strength: {signal['strength']})")
                        break
                else:
                    print("   No signals generated in recent candles")
                    
                    # Show CVD analysis
                    print(f"   CVD Trend: {cvd_analysis.get('trend', {}).get('signal', 'N/A')}")
                    print(f"   CVD Strength: {cvd_analysis.get('trend', {}).get('strength', 0):.3f}")
                    
        else:
            print("❌ Backtest failed to return results")
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

async def test_signal_display():
    """Test the new signal display function."""
    print("\n🎯 TESTING SIGNAL DISPLAY INTEGRATION")
    print("=" * 40)
    
    try:
        # This would be called from the dashboard
        from streamlit_dashboard import display_trading_signals
        
        # Mock CVD analysis
        mock_cvd = {
            'trend': {'signal': 'buy', 'strength': 0.5},
            'divergence': {'bullish_divergence': True, 'bearish_divergence': False},
            'stats': {'positive_delta_pct': 65, 'negative_delta_pct': 35}
        }
        
        # Mock candles (simplified)
        class MockCandle:
            def __init__(self, close):
                self.close = close
                self.high = close * 1.01
                self.low = close * 0.99
                
        mock_candles = [MockCandle(1.0950 + i*0.001) for i in range(20)]
        current_price = 1.1000
        
        # Test without Order Blocks
        print("Testing signals without Order Blocks...")
        recommendation, strength, entry_data = display_trading_signals(mock_cvd, current_price, mock_candles)
        print(f"   Recommendation: {recommendation}")
        print(f"   Strength: {strength}")
        
        print("✅ Signal display test completed")
        
    except Exception as e:
        print(f"❌ Signal display test failed: {e}")

if __name__ == "__main__":
    print("🚀 NORTHERN LIGHTS TRADING ENGINE - SIGNAL & BACKTEST FIX TEST")
    print("=" * 60)
    
    asyncio.run(test_trading_signals())
    asyncio.run(test_signal_display())
    
    print("\n🎉 Test completed!")
