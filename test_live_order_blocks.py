#!/usr/bin/env python3
"""
Test script to verify live Order Block analysis with status detection
"""

import asyncio
from trading_engine.core.config import TradingConfig
from dual_source_reader import DualSourceReader
from order_block_analyzer import OrderBlockAnalyzer

async def test_live_order_blocks():
    """Test live Order Block analysis with respect/disrespect detection."""
    print("🔴 TESTING LIVE ORDER BLOCK ANALYSIS")
    print("=" * 45)
    
    try:
        # Load config for live analysis
        config = TradingConfig.load_from_toml('config/config.toml')
        config.symbol = "EUR/USD"
        config.interval = "1h"
        config.limit = 100  # Get recent data for live analysis
        
        print(f"📊 Testing LIVE analysis with {config.symbol} on {config.interval} timeframe")
        
        # Get live market data
        reader = DualSourceReader(config)
        candles = await reader.read_data_smart("EUR/USD")
        
        if not candles or len(candles) < 50:
            print("❌ Insufficient data for testing")
            return
            
        print(f"✅ Loaded {len(candles)} live candles")
        print(f"📈 Current Price: ${candles[-1].close:.5f}")
        print(f"🕐 Latest Candle: {candles[-1].timestamp}")
        
        # Test live Order Block detection with status
        analyzer = OrderBlockAnalyzer(config)
        order_blocks = analyzer.detect_order_blocks(candles)
        
        print(f"\n🎯 Detected {len(order_blocks)} live Order Blocks")
        
        if order_blocks:
            # Analyze Order Block status
            active_count = 0
            disrespected_count = 0
            partial_count = 0
            
            print("\n📋 LIVE ORDER BLOCK STATUS:")
            print("-" * 60)
            
            for i, ob in enumerate(order_blocks, 1):
                status_emoji = "✅"
                if hasattr(ob, 'status'):
                    if ob.status == "ACTIVE":
                        status_emoji = "✅"
                        active_count += 1
                    elif ob.status == "DISRESPECTED":
                        status_emoji = "❌"
                        disrespected_count += 1
                    elif ob.status == "PARTIALLY_FILLED":
                        status_emoji = "⚡"
                        partial_count += 1
                else:
                    active_count += 1
                
                print(f"{status_emoji} OB #{i}: {ob.ob_type.upper()} | Score: {ob.score:.1f} | {ob.timestamp}")
                print(f"   Zone: ${ob.bottom:.5f} - ${ob.top:.5f} | Entry: ${ob.entry_price:.5f}")
                
                if hasattr(ob, 'status'):
                    print(f"   Status: {ob.status}")
                    if ob.status == "DISRESPECTED" and hasattr(ob, 'disrespect_time'):
                        print(f"   Disrespected: {ob.disrespect_time} at ${ob.disrespect_price:.5f}")
                else:
                    print(f"   Status: ACTIVE (default)")
                print()
            
            # Summary statistics
            print("📊 LIVE ORDER BLOCK SUMMARY:")
            print(f"   ✅ Active: {active_count}")
            print(f"   ❌ Disrespected: {disrespected_count}")
            print(f"   ⚡ Partially Filled: {partial_count}")
            print(f"   📈 Total: {len(order_blocks)}")
            
            # Check proximity to current price
            current_price = candles[-1].close
            print(f"\n🎯 PROXIMITY TO CURRENT PRICE (${current_price:.5f}):")
            
            for i, ob in enumerate(order_blocks, 1):
                distance = abs(current_price - ob.entry_price) / current_price * 100
                if distance < 1.0:  # Within 1%
                    print(f"🔥 OB #{i} is VERY CLOSE: {distance:.2f}% away")
                elif distance < 3.0:  # Within 3%
                    print(f"⚠️  OB #{i} is CLOSE: {distance:.2f}% away")
                else:
                    print(f"📍 OB #{i} is {distance:.2f}% away")
        
        print("\n🎉 Live Order Block analysis completed!")
        print("🔄 This represents the CURRENT state of Order Blocks")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_live_order_blocks())
