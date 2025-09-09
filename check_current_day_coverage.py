#!/usr/bin/env python3
"""
Check if Order Block analysis covers current day data
"""

import asyncio
from datetime import datetime, timezone
from trading_engine.core.config import TradingConfig
from dual_source_reader import DualSourceReader
from order_block_analyzer import OrderBlockAnalyzer

async def check_current_day_coverage():
    """Check if Order Block analysis includes current day data."""
    print("🕐 CHECKING CURRENT DAY ORDER BLOCK COVERAGE")
    print("=" * 50)
    
    try:
        # Get current date/time
        now = datetime.now(timezone.utc)
        today = now.date()
        print(f"📅 Current Date: {today}")
        print(f"🕐 Current Time: {now.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        
        # Load config
        config = TradingConfig.load_from_toml('config/config.toml')
        config.symbol = "BTCUSDT"
        config.interval = "1h"  # Use 1h for better current day coverage
        
        print(f"\n📊 Fetching data for {config.symbol} ({config.interval})")
        print(f"📈 Limit: {config.limit} candles")
        
        # Get market data
        reader = DualSourceReader(config)
        candles = await reader.read_data_smart("BTCUSDT")
        
        if not candles:
            print("❌ No data received")
            return
            
        print(f"✅ Loaded {len(candles)} candles")
        
        # Analyze date coverage
        first_candle = candles[0]
        last_candle = candles[-1]
        
        print(f"\n📊 DATA COVERAGE ANALYSIS:")
        print(f"   First Candle: {first_candle.timestamp}")
        print(f"   Last Candle:  {last_candle.timestamp}")
        print(f"   Current Price: ${last_candle.close:,.2f}")
        
        # Parse timestamps to check if current day is included
        try:
            # Handle different timestamp formats
            if 'T' in last_candle.timestamp:
                last_time = datetime.fromisoformat(last_candle.timestamp.replace('Z', '+00:00'))
            else:
                last_time = datetime.strptime(last_candle.timestamp, '%Y-%m-%d %H:%M:%S')
                last_time = last_time.replace(tzinfo=timezone.utc)
            
            last_date = last_time.date()
            
            print(f"\n🕐 TIMESTAMP ANALYSIS:")
            print(f"   Last Candle Date: {last_date}")
            print(f"   Last Candle Time: {last_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
            
            # Check if current day is covered
            if last_date == today:
                print(f"   ✅ CURRENT DAY INCLUDED - Data is up to date!")
                hours_behind = (now - last_time).total_seconds() / 3600
                print(f"   ⏰ Data freshness: {hours_behind:.1f} hours behind current time")
            elif last_date < today:
                days_behind = (today - last_date).days
                print(f"   ⚠️  DATA IS {days_behind} DAY(S) BEHIND - Not current day")
            else:
                print(f"   🤔 Future date detected - Check timezone settings")
                
        except Exception as e:
            print(f"   ❌ Error parsing timestamp: {e}")
        
        # Test Order Block detection
        print(f"\n🎯 ORDER BLOCK DETECTION TEST:")
        analyzer = OrderBlockAnalyzer(config)
        order_blocks = analyzer.detect_order_blocks(candles)
        
        print(f"   Detected: {len(order_blocks)} Order Blocks")
        
        if order_blocks:
            print(f"\n📋 RECENT ORDER BLOCKS:")
            for i, ob in enumerate(order_blocks[-3:], 1):  # Show last 3
                try:
                    if 'T' in ob.timestamp:
                        ob_time = datetime.fromisoformat(ob.timestamp.replace('Z', '+00:00'))
                    else:
                        ob_time = datetime.strptime(ob.timestamp, '%Y-%m-%d %H:%M:%S')
                        ob_time = ob_time.replace(tzinfo=timezone.utc)
                    
                    ob_date = ob_time.date()
                    is_today = ob_date == today
                    
                    print(f"   OB #{i}: {ob.ob_type} | {ob.timestamp}")
                    print(f"           Entry: ${ob.entry_price:,.2f} | Score: {ob.score:.1f}")
                    print(f"           Date: {ob_date} {'✅ TODAY' if is_today else '📅 Historical'}")
                    
                except Exception as e:
                    print(f"   OB #{i}: {ob.ob_type} | Entry: ${ob.entry_price:,.2f} | Score: {ob.score:.1f}")
                    print(f"           Timestamp parsing error: {e}")
        
        # Summary
        print(f"\n📊 SUMMARY:")
        if last_date == today:
            print(f"   ✅ Order Block analysis INCLUDES current day data")
            print(f"   ✅ Data is fresh (within {hours_behind:.1f} hours)")
            print(f"   ✅ {len(order_blocks)} Order Blocks detected from recent data")
        else:
            print(f"   ❌ Order Block analysis does NOT include current day")
            print(f"   ⚠️  Data is {(today - last_date).days} day(s) behind")
            print(f"   💡 Consider increasing data limit or checking data source")
        
    except Exception as e:
        print(f"❌ Check failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(check_current_day_coverage())
