#!/usr/bin/env python3
"""
Debug script for trading signal generation
"""

import asyncio
from trading_engine.core.config import TradingConfig
from dual_source_reader import DualSourceReader
from order_block_analyzer import OrderBlockAnalyzer

async def debug_signals():
    """Debug trading signal generation."""
    print("🔍 DEBUGGING TRADING SIGNALS")
    print("=" * 40)
    
    try:
        # Test with Bitcoin (crypto)
        config = TradingConfig.load_from_toml('config/config.toml')
        config.symbol = "BTCUSDT"
        config.interval = "1h"
        config.limit = 100
        
        print(f"📊 Testing signals for {config.symbol}")
        
        # Get market data
        reader = DualSourceReader(config)
        candles = await reader.read_data_smart("BTCUSDT")
        
        if not candles or len(candles) < 50:
            print("❌ Insufficient data")
            return
            
        print(f"✅ Loaded {len(candles)} candles")
        current_price = candles[-1].close
        print(f"📈 Current Price: ${current_price:,.2f}")
        
        # Test Order Block detection
        analyzer = OrderBlockAnalyzer(config)
        order_blocks = analyzer.detect_order_blocks(candles)
        print(f"🎯 Detected {len(order_blocks)} Order Blocks")
        
        if order_blocks:
            print("\n📋 ORDER BLOCKS:")
            for i, ob in enumerate(order_blocks[:3], 1):
                distance = abs(current_price - ob.entry_price) / current_price
                print(f"   OB #{i}: {ob.ob_type} | Entry: ${ob.entry_price:,.2f} | Distance: {distance:.1%}")
                
                # Check if within 5% (our new threshold)
                if distance < 0.05:
                    print(f"           ✅ WITHIN 5% THRESHOLD - Should generate signal!")
                else:
                    print(f"           ❌ Outside 5% threshold")
        
        # Test basic signal logic
        print(f"\n🧪 TESTING SIGNAL LOGIC:")
        signal_strength = 0
        reasons = []
        
        # Test Order Block signals
        if order_blocks:
            closest_ob = None
            closest_distance = float('inf')
            
            for ob in order_blocks:
                ob_distance = abs(current_price - ob.entry_price) / current_price
                quality_score = ob.score * (1 / (ob_distance + 0.001))
                
                if ob_distance < 0.05:  # Within 5%
                    if closest_ob is None or quality_score > closest_ob['quality']:
                        closest_ob = {
                            'ob': ob,
                            'distance': ob_distance,
                            'quality': quality_score
                        }
            
            if closest_ob:
                ob = closest_ob['ob']
                distance = closest_ob['distance']
                
                print(f"   🎯 Found qualifying Order Block:")
                print(f"      Type: {ob.ob_type}")
                print(f"      Distance: {distance:.1%}")
                print(f"      Score: {ob.score:.1f}")
                
                if ob.ob_type.upper() == 'BULLISH':
                    if distance < 0.01:
                        signal_strength += 3
                        print(f"      ✅ BULLISH signal strength +3 (very close)")
                    elif distance < 0.02:
                        signal_strength += 2
                        print(f"      ✅ BULLISH signal strength +2 (close)")
                    else:
                        signal_strength += 1
                        print(f"      ✅ BULLISH signal strength +1 (moderate)")
                        
                elif ob.ob_type.upper() == 'BEARISH':
                    if distance < 0.01:
                        signal_strength -= 3
                        print(f"      ✅ BEARISH signal strength -3 (very close)")
                    elif distance < 0.02:
                        signal_strength -= 2
                        print(f"      ✅ BEARISH signal strength -2 (close)")
                    else:
                        signal_strength -= 1
                        print(f"      ✅ BEARISH signal strength -1 (moderate)")
                        
                reasons.append(f"Order Block {ob.ob_type} signal")
            else:
                print(f"   ❌ No Order Blocks within 5% threshold")
        
        print(f"\n📊 FINAL RESULTS:")
        print(f"   Signal Strength: {signal_strength}")
        print(f"   Reasons: {reasons}")
        
        if signal_strength > 0:
            print(f"   🟢 BUY SIGNAL DETECTED!")
        elif signal_strength < 0:
            print(f"   🔴 SELL SIGNAL DETECTED!")
        else:
            print(f"   🟡 HOLD - No strong signals")
        
        print("\n🎉 Debug completed!")
        
    except Exception as e:
        print(f"❌ Debug failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_signals())
