#!/usr/bin/env python3
"""
Test script to verify enhanced trading signal generation
"""

import asyncio
from trading_engine.core.config import TradingConfig
from dual_source_reader import DualSourceReader
from order_block_analyzer import OrderBlockAnalyzer
from trading_engine.analysis.cvd_analyzer import CVDAnalyzer

async def test_enhanced_signals():
    """Test enhanced trading signal generation."""
    print("🎯 TESTING ENHANCED TRADING SIGNALS")
    print("=" * 50)
    
    try:
        # Test with Bitcoin (crypto)
        config = TradingConfig.load_from_toml('config/config.toml')
        config.symbol = "BTCUSDT"
        config.interval = "1h"
        config.limit = 100
        
        print(f"📊 Testing enhanced signals for {config.symbol} on {config.interval}")
        
        # Get market data
        reader = DualSourceReader(config)
        candles = await reader.read_data_smart("BTCUSDT")
        
        if not candles or len(candles) < 50:
            print("❌ Insufficient data for testing")
            return
            
        print(f"✅ Loaded {len(candles)} candles")
        current_price = candles[-1].close
        print(f"📈 Current Price: ${current_price:,.2f}")
        
        # Test Order Block detection
        analyzer = OrderBlockAnalyzer(config)
        order_blocks = analyzer.detect_order_blocks(candles)
        print(f"🎯 Detected {len(order_blocks)} Order Blocks")
        
        if order_blocks:
            print("\n📋 ORDER BLOCK ANALYSIS:")
            for i, ob in enumerate(order_blocks[:3], 1):
                distance = abs(current_price - ob.entry_price) / current_price
                print(f"   OB #{i}: {ob.ob_type} | Score: {ob.score:.1f} | Distance: {distance:.1%}")
                print(f"           Entry: ${ob.entry_price:,.2f} | Zone: ${ob.bottom:,.2f} - ${ob.top:,.2f}")
        
        # Test CVD analysis
        cvd_analyzer = CVDAnalyzer()
        cvd_series = cvd_analyzer.compute_cvd(candles)
        trend = cvd_analyzer.analyze_cvd_trend(candles, short_period=10, long_period=20)
        divergence = cvd_analyzer.detect_cvd_divergence(candles, lookback=20)
        stats = cvd_analyzer.get_cvd_statistics(candles)
        
        cvd_analysis = {
            'cvd_series': cvd_series,
            'trend': trend,
            'divergence': divergence,
            'stats': stats
        }
        
        print(f"\n📊 CVD ANALYSIS:")
        print(f"   Trend: {trend.get('signal', 'N/A')} (Strength: {trend.get('strength', 0):.3f})")
        print(f"   Latest CVD: {stats.get('latest_cvd', 0):,.0f}")
        print(f"   Positive Delta: {stats.get('positive_delta_pct', 0):.1f}%")
        print(f"   Negative Delta: {stats.get('negative_delta_pct', 0):.1f}%")
        
        # Test enhanced signal generation
        from streamlit_dashboard import display_trading_signals
        
        print(f"\n🎯 TESTING ENHANCED SIGNAL GENERATION:")
        print("-" * 50)
        
        # Mock streamlit for testing
        class MockStreamlit:
            def markdown(self, text, **kwargs):
                # Extract recommendation from markdown
                if "Trading Recommendation:" in text:
                    lines = text.split('\n')
                    for line in lines:
                        if "Trading Recommendation:" in line:
                            print(f"   {line.strip()}")
                        elif "Signal Strength:" in line:
                            print(f"   {line.strip()}")
                        elif "Current Price:" in line:
                            print(f"   {line.strip()}")
                        elif "Confidence:" in line:
                            print(f"   {line.strip()}")
            
            def subheader(self, text):
                print(f"\n📊 {text}")
            
            def write(self, text):
                print(f"   {text}")
            
            def warning(self, text):
                print(f"⚠️  {text}")
            
            def success(self, text):
                print(f"✅ {text}")
            
            def info(self, text):
                print(f"ℹ️  {text}")
            
            def columns(self, n):
                return [self] * n
            
            def metric(self, label, value, help=None):
                print(f"   {label}: {value}")
        
        # Temporarily replace streamlit
        import streamlit_dashboard
        original_st = streamlit_dashboard.st
        streamlit_dashboard.st = MockStreamlit()
        
        try:
            # Test signal generation
            recommendation, signal_strength, entry_data = display_trading_signals(
                cvd_analysis, current_price, candles, order_blocks
            )
            
            print(f"\n🎉 ENHANCED SIGNAL RESULTS:")
            print(f"   Recommendation: {recommendation}")
            print(f"   Signal Strength: {signal_strength}")
            print(f"   Entry Direction: {entry_data.get('direction', 'N/A')}")
            print(f"   Confidence: {entry_data.get('confidence', 'N/A')}")
            
            if signal_strength != 0:
                print("✅ Enhanced signals are working!")
            else:
                print("⚠️  Still showing HOLD - investigating...")
                
        finally:
            # Restore original streamlit
            streamlit_dashboard.st = original_st
        
        print("\n🎉 Enhanced signal test completed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_enhanced_signals())
