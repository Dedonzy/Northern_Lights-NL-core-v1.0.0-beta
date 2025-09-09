#!/usr/bin/env python3
"""
Test script to verify Order Block trading levels calculation
"""

import asyncio
from trading_engine.core.config import TradingConfig
from dual_source_reader import DualSourceReader
from order_block_analyzer import OrderBlockAnalyzer

async def test_trading_levels():
    """Test Order Block trading levels calculation."""
    print("🎯 TESTING ORDER BLOCK TRADING LEVELS")
    print("=" * 50)
    
    try:
        # Load config
        config = TradingConfig.load_from_toml('config/config.toml')
        config.symbol = "EUR/USD"
        config.interval = "1h"
        config.limit = 100
        
        print(f"📊 Testing trading levels for {config.symbol} on {config.interval}")
        
        # Get market data
        reader = DualSourceReader(config)
        candles = await reader.read_data_smart("EUR/USD")
        
        if not candles or len(candles) < 50:
            print("❌ Insufficient data for testing")
            return
            
        print(f"✅ Loaded {len(candles)} candles")
        print(f"📈 Current Price: ${candles[-1].close:.5f}")
        
        # Test Order Block detection with trading levels
        analyzer = OrderBlockAnalyzer(config)
        order_blocks = analyzer.detect_order_blocks(candles)
        
        print(f"\n🎯 Detected {len(order_blocks)} Order Blocks with trading levels")
        
        if order_blocks:
            print("\n📋 COMPLETE TRADING SETUPS:")
            print("=" * 80)
            
            for i, ob in enumerate(order_blocks, 1):
                print(f"\n🎯 ORDER BLOCK #{i} - {ob.ob_type.upper()}")
                print(f"   📅 Time: {ob.timestamp}")
                print(f"   ⭐ Score: {ob.score:.1f} | Strength: {ob.strength}")
                print(f"   📊 Status: {ob.status if hasattr(ob, 'status') else 'ACTIVE'}")
                
                print(f"\n   🏗️  ZONE DEFINITION:")
                print(f"      Zone Top:    ${ob.top:.5f}")
                print(f"      Zone Bottom: ${ob.bottom:.5f}")
                print(f"      Zone Height: ${ob.top - ob.bottom:.5f}")
                
                print(f"\n   🎯 COMPLETE TRADING SETUP:")
                print(f"      📈 Entry:     ${ob.entry_price:.5f}")
                
                if hasattr(ob, 'stop_loss') and ob.stop_loss:
                    print(f"      🛑 Stop Loss: ${ob.stop_loss:.5f} (-3 pips buffer)")
                    print(f"      🎯 TP1 (1:2): ${ob.take_profit_1:.5f}")
                    print(f"      🎯 TP2 (1:3): ${ob.take_profit_2:.5f}")
                    print(f"      🎯 TP3 (1:4): ${ob.take_profit_3:.5f}")
                    print(f"      ⚡ Risk:      {ob.risk_pips:.1f} pips")
                    
                    # Calculate potential rewards
                    pip_value = 0.01 if 'JPY' in config.symbol else 0.0001
                    reward_1 = abs(ob.take_profit_1 - ob.entry_price) / pip_value
                    reward_2 = abs(ob.take_profit_2 - ob.entry_price) / pip_value
                    reward_3 = abs(ob.take_profit_3 - ob.entry_price) / pip_value
                    
                    print(f"      💰 Reward 1:  {reward_1:.1f} pips (1:2 R:R)")
                    print(f"      💰 Reward 2:  {reward_2:.1f} pips (1:3 R:R)")
                    print(f"      💰 Reward 3:  {reward_3:.1f} pips (1:4 R:R)")
                    
                    # Verify Risk:Reward ratios
                    rr1 = reward_1 / ob.risk_pips if ob.risk_pips > 0 else 0
                    rr2 = reward_2 / ob.risk_pips if ob.risk_pips > 0 else 0
                    rr3 = reward_3 / ob.risk_pips if ob.risk_pips > 0 else 0
                    
                    print(f"      📊 Verified R:R: {rr1:.1f}:1 | {rr2:.1f}:1 | {rr3:.1f}:1")
                else:
                    print("      ❌ Trading levels not calculated")
                
                # Distance to current price
                current_price = candles[-1].close
                distance = abs(current_price - ob.entry_price) / current_price * 100
                print(f"      📍 Distance to current price: {distance:.2f}%")
                
                print("-" * 80)
            
            # Summary
            active_obs = [ob for ob in order_blocks if not hasattr(ob, 'status') or ob.status == 'ACTIVE']
            close_obs = [ob for ob in order_blocks if abs(candles[-1].close - ob.entry_price) / candles[-1].close < 0.02]
            
            print(f"\n📊 TRADING SUMMARY:")
            print(f"   🎯 Total Order Blocks: {len(order_blocks)}")
            print(f"   ✅ Active Order Blocks: {len(active_obs)}")
            print(f"   🔥 Close to Price (<2%): {len(close_obs)}")
            
            if hasattr(order_blocks[0], 'stop_loss') and order_blocks[0].stop_loss:
                avg_risk = sum(ob.risk_pips for ob in order_blocks if hasattr(ob, 'risk_pips')) / len(order_blocks)
                print(f"   ⚡ Average Risk: {avg_risk:.1f} pips")
                print(f"   💰 Average Reward (1:2): {avg_risk * 2:.1f} pips")
        
        print("\n🎉 Trading levels test completed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_trading_levels())
