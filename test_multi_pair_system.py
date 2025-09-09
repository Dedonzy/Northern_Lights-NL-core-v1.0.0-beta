#!/usr/bin/env python3
"""
Test script for multi-pair Order Block detection system
"""

import asyncio
from trading_engine.core.config import TradingConfig
from dual_source_reader import DualSourceReader
from order_block_analyzer import OrderBlockAnalyzer

async def test_multi_pair_system():
    """Test multi-pair Order Block detection."""
    print("🎯 TESTING MULTI-PAIR ORDER BLOCK SYSTEM")
    print("=" * 50)
    
    # Test pairs (mix of crypto and forex)
    test_pairs = [
        "BTCUSDT",    # Crypto - Binance
        "ETHUSDT",    # Crypto - Binance  
        "ADAUSDT",    # Crypto - Binance
        # Note: Forex pairs would require TwelveData API key
        # "EUR/USD",    # Forex - TwelveData
        # "GBP/USD",    # Forex - TwelveData
    ]
    
    interval = "4h"
    min_score = 3.0
    
    print(f"📊 Testing {len(test_pairs)} pairs on {interval} timeframe")
    print(f"🎯 Minimum score filter: {min_score}")
    print()
    
    results = []
    failed_pairs = []
    
    for i, symbol in enumerate(test_pairs, 1):
        try:
            print(f"[{i}/{len(test_pairs)}] Analyzing {symbol}...")
            
            # Load configuration
            config = TradingConfig.load_from_toml('config/config.toml')
            config.symbol = symbol
            config.interval = interval
            
            # Get market data
            reader = DualSourceReader(config)
            candles = await reader.read_data_smart(symbol)
            
            if not candles or len(candles) < 50:
                failed_pairs.append(f"{symbol} (insufficient data)")
                print(f"   ❌ Failed: Insufficient data")
                continue
            
            # Analyze Order Blocks
            analyzer = OrderBlockAnalyzer(config)
            order_blocks = analyzer.detect_order_blocks(candles)
            
            # Filter by minimum score
            quality_obs = [ob for ob in order_blocks if ob.score >= min_score]
            
            if quality_obs:
                current_price = candles[-1].close
                
                # Calculate metrics
                bullish_count = len([ob for ob in quality_obs if ob.ob_type.lower() == 'bullish'])
                bearish_count = len([ob for ob in quality_obs if ob.ob_type.lower() == 'bearish'])
                avg_score = sum(ob.score for ob in quality_obs) / len(quality_obs)
                max_score = max(ob.score for ob in quality_obs)
                
                # Find closest Order Block
                closest_ob = min(quality_obs, key=lambda x: abs(current_price - x.entry_price) / current_price)
                closest_distance = abs(current_price - closest_ob.entry_price) / current_price
                
                results.append({
                    'symbol': symbol,
                    'current_price': current_price,
                    'total_obs': len(quality_obs),
                    'bullish_obs': bullish_count,
                    'bearish_obs': bearish_count,
                    'avg_score': avg_score,
                    'max_score': max_score,
                    'closest_ob': closest_ob,
                    'closest_distance': closest_distance,
                    'source': reader.get_optimal_source(symbol)
                })
                
                print(f"   ✅ Success: {len(quality_obs)} Order Blocks (Score: {avg_score:.1f})")
                print(f"      Closest: {closest_ob.ob_type} at {closest_distance:.1%} distance")
            else:
                print(f"   ⚠️  No Order Blocks above score {min_score}")
                
        except Exception as e:
            failed_pairs.append(f"{symbol} ({str(e)[:30]}...)")
            print(f"   ❌ Failed: {e}")
    
    # Display results
    print(f"\n📊 MULTI-PAIR ANALYSIS RESULTS:")
    print("=" * 50)
    
    if results:
        print(f"✅ Successfully analyzed {len(results)} pairs")
        
        # Summary metrics
        total_obs = sum(r['total_obs'] for r in results)
        total_bullish = sum(r['bullish_obs'] for r in results)
        total_bearish = sum(r['bearish_obs'] for r in results)
        avg_quality = sum(r['avg_score'] for r in results) / len(results)
        
        print(f"📈 Total Order Blocks: {total_obs}")
        print(f"🟢 Bullish: {total_bullish}")
        print(f"🔴 Bearish: {total_bearish}")
        print(f"⭐ Average Quality: {avg_quality:.1f}")
        
        # Sort by closest distance (most actionable first)
        results.sort(key=lambda x: x['closest_distance'])
        
        print(f"\n🎯 TOP TRADING OPPORTUNITIES:")
        print("-" * 30)
        
        for i, result in enumerate(results[:3], 1):  # Show top 3
            closest_ob = result['closest_ob']
            
            # Signal strength
            if result['closest_distance'] < 0.01:
                signal = "🔥 VERY STRONG"
            elif result['closest_distance'] < 0.02:
                signal = "⚡ STRONG"
            elif result['closest_distance'] < 0.05:
                signal = "✨ MODERATE"
            else:
                signal = "📍 WATCH"
            
            # Status
            if result['closest_distance'] < 0.02:
                if closest_ob.ob_type.lower() == 'bullish':
                    status = "🟢 BUY SETUP"
                else:
                    status = "🔴 SELL SETUP"
            else:
                status = "🟡 MONITOR"
            
            print(f"#{i} {result['symbol']}")
            print(f"   Price: ${result['current_price']:,.2f}")
            print(f"   Order Blocks: {result['total_obs']} (🟢{result['bullish_obs']} 🔴{result['bearish_obs']})")
            print(f"   Best Score: ⭐ {result['max_score']:.1f}")
            print(f"   Closest: {closest_ob.ob_type.upper()} ({result['closest_distance']:.1%})")
            print(f"   🔺 Zone Top: ${closest_ob.top:,.4f}")
            print(f"   🔻 Zone Bottom: ${closest_ob.bottom:,.4f}")
            print(f"   📍 Entry Price: ${closest_ob.entry_price:,.4f}")
            print(f"   Signal: {signal}")
            print(f"   Status: {status}")
            print(f"   Source: {result['source'].upper()}")
            print()
        
        print("🎉 Multi-pair system test completed successfully!")
        
    else:
        print("⚠️  No pairs produced Order Blocks above the minimum score")
    
    # Display failed pairs
    if failed_pairs:
        print(f"\n⚠️  FAILED PAIRS ({len(failed_pairs)}):")
        for failed in failed_pairs:
            print(f"   • {failed}")

if __name__ == "__main__":
    asyncio.run(test_multi_pair_system())
