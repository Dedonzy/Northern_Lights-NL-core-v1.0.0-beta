#!/usr/bin/env python3
"""
Test script to verify Order Block duplicate removal
"""

import asyncio
from trading_engine.core.config import TradingConfig
from dual_source_reader import DualSourceReader
from order_block_analyzer import OrderBlockAnalyzer

async def test_duplicate_removal():
    """Test that Order Block duplicates are properly removed."""
    print("🧪 TESTING ORDER BLOCK DUPLICATE REMOVAL")
    print("=" * 45)
    
    try:
        # Load config
        config = TradingConfig.load_from_toml('config/config.toml')
        config.symbol = "EUR/USD"
        config.interval = "1h"
        config.limit = 200
        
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
        
        print(f"🎯 Detected {len(order_blocks)} unique Order Blocks")
        
        if order_blocks:
            # Check for duplicates by timestamp
            timestamps = [ob.timestamp for ob in order_blocks]
            unique_timestamps = set(timestamps)
            
            print(f"📅 Unique timestamps: {len(unique_timestamps)}")
            print(f"📊 Total Order Blocks: {len(order_blocks)}")
            
            if len(unique_timestamps) == len(order_blocks):
                print("✅ No duplicate timestamps found!")
            else:
                print(f"⚠️  Found {len(order_blocks) - len(unique_timestamps)} duplicate timestamps")
            
            # Check for overlapping zones
            overlaps = 0
            for i, ob1 in enumerate(order_blocks):
                for j, ob2 in enumerate(order_blocks[i+1:], i+1):
                    # Check zone overlap
                    overlap_top = min(ob1.top, ob2.top)
                    overlap_bottom = max(ob1.bottom, ob2.bottom)
                    
                    if overlap_bottom < overlap_top:  # There is overlap
                        overlap_height = overlap_top - overlap_bottom
                        ob1_height = ob1.top - ob1.bottom
                        ob2_height = ob2.top - ob2.bottom
                        
                        overlap_pct = overlap_height / min(ob1_height, ob2_height)
                        
                        if overlap_pct > 0.8:  # 80% overlap
                            overlaps += 1
                            print(f"⚠️  High overlap ({overlap_pct:.1%}) between OB {i+1} and OB {j+1}")
            
            if overlaps == 0:
                print("✅ No significant zone overlaps found!")
            else:
                print(f"⚠️  Found {overlaps} overlapping zones")
            
            # Show first few Order Blocks
            print("\n📋 First 5 Order Blocks:")
            for i, ob in enumerate(order_blocks[:5], 1):
                print(f"   OB #{i}: {ob.ob_type} | Score: {ob.score:.1f} | Time: {ob.timestamp}")
                print(f"           Zone: ${ob.bottom:.4f} - ${ob.top:.4f}")
        
        print("\n🎉 Duplicate removal test completed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_duplicate_removal())
