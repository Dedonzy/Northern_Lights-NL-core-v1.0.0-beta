#!/usr/bin/env python3
"""
Order Block Analysis and Visualization
Comprehensive Order Block detection, analysis, and visualization system
"""

import asyncio
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from trading_engine.core.config import TradingConfig
from trading_engine.data.data_reader import DataReader
from trading_engine.analysis.cvd_analyzer import CVDAnalyzer
from trading_engine.trading.order_block import OrderBlock, OBZone, OBType, OBStrength


@dataclass
class OrderBlockDetection:
    """Order Block detection result."""
    timestamp: str
    top: float
    bottom: float
    ob_type: str
    score: float
    entry_price: float
    strength: str
    confluence_factors: List[str]
    status: str = "ACTIVE"  # ACTIVE, DISRESPECTED, PARTIALLY_FILLED
    disrespect_time: str = None
    disrespect_price: float = None
    # Trading levels
    stop_loss: float = None
    take_profit_1: float = None
    take_profit_2: float = None
    take_profit_3: float = None
    risk_pips: float = None


class OrderBlockAnalyzer:
    """Advanced Order Block detection and analysis."""
    
    def __init__(self, config: TradingConfig):
        self.config = config
        self.cvd_analyzer = CVDAnalyzer()
        self.timeframe_params = self._get_timeframe_parameters(config.interval)

    def _get_timeframe_parameters(self, interval: str) -> dict:
        """Get timeframe-specific parameters for Order Block detection."""

        # Define timeframe categories and their parameters
        timeframe_configs = {
            # Scalping timeframes (1m-30m) - More sensitive, shorter lookbacks
            'scalping': {
                'lookback_candles': 5,
                'recent_cutoff': 30,
                'body_ratio_threshold': 0.3,
                'structure_lookback': 5,
                'liquidity_lookback': 5,
                'min_impulse_body': 0.3
            },
            # Intraday timeframes (1h-12h) - Balanced parameters
            'intraday': {
                'lookback_candles': 10,
                'recent_cutoff': 50,
                'body_ratio_threshold': 0.4,
                'structure_lookback': 10,
                'liquidity_lookback': 10,
                'min_impulse_body': 0.4
            },
            # Swing timeframes (1d+) - Longer lookbacks, stricter criteria
            'swing': {
                'lookback_candles': 20,
                'recent_cutoff': 100,
                'body_ratio_threshold': 0.5,
                'structure_lookback': 15,
                'liquidity_lookback': 15,
                'min_impulse_body': 0.5
            }
        }

        # Map intervals to categories
        if interval in ['1m', '3m', '5m', '15m', '30m']:
            return timeframe_configs['scalping']
        elif interval in ['1h', '2h', '4h', '6h', '8h', '12h']:
            return timeframe_configs['intraday']
        else:  # 1d, 3d, 1w, 1M
            return timeframe_configs['swing']

    def detect_impulse_candles(self, candles: List) -> List[int]:
        """Detect strong impulse candles that could form Order Blocks."""
        impulse_indices = []
        
        for i in range(1, len(candles)):
            current = candles[i]
            previous = candles[i-1]
            
            # Calculate body ratio
            body_size = abs(current.close - current.open)
            candle_range = current.high - current.low
            
            if candle_range == 0:
                continue
                
            body_ratio = body_size / candle_range
            
            # Strong bullish impulse (timeframe-adaptive threshold)
            threshold = self.timeframe_params['body_ratio_threshold']
            if (current.is_bullish and previous.is_bullish and
                current.close > previous.close and body_ratio > threshold):
                impulse_indices.append(i)

            # Strong bearish impulse (timeframe-adaptive threshold)
            elif (not current.is_bullish and not previous.is_bullish and
                  current.close < previous.close and body_ratio > threshold):
                impulse_indices.append(i)
                
        return impulse_indices
    
    def detect_market_structure(self, candles: List, ob_idx: int) -> tuple:
        """Detect Break of Structure (BOS) confluence."""
        if ob_idx < 20:
            return None, 0

        # Look back 20 candles for structure
        lookback_start = max(0, ob_idx - 20)
        recent_candles = candles[lookback_start:ob_idx]

        if not recent_candles:
            return None, 0

        recent_highs = [c.high for c in recent_candles]
        recent_lows = [c.low for c in recent_candles]

        ob_candle = candles[ob_idx]

        if ob_candle.is_bullish:
            # Check if breaks recent structure high
            if recent_highs and ob_candle.high > max(recent_highs):
                return 'BOS_Bullish', 1.5
        else:
            # Check if breaks recent structure low
            if recent_lows and ob_candle.low < min(recent_lows):
                return 'BOS_Bearish', 1.5

        return None, 0

    def detect_liquidity_sweep(self, candles: List, ob_idx: int) -> tuple:
        """Detect liquidity sweep confluence."""
        min_lookback = self.timeframe_params['liquidity_lookback']
        if ob_idx < min_lookback:
            return None, 0

        lookback = self.timeframe_params['liquidity_lookback']
        ob_candle = candles[ob_idx]

        # Find equal highs/lows (within 0.1% tolerance)
        tolerance = ob_candle.close * 0.001
        equal_levels = []

        lookback_start = max(0, ob_idx - lookback)
        for i in range(lookback_start, ob_idx):
            candle = candles[i]
            # Check for equal highs
            if abs(candle.high - ob_candle.high) < tolerance:
                equal_levels.append('equal_high')
            # Check for equal lows
            if abs(candle.low - ob_candle.low) < tolerance:
                equal_levels.append('equal_low')

        if len(equal_levels) >= 2:
            return 'Liquidity_Sweep', 1.0
        return None, 0

    def is_near_round_number(self, price: float) -> bool:
        """Check if price is near a round number."""
        # Check for round numbers like 1.1700, 1.2000, etc.
        rounded_to_4 = round(price, 4)
        last_two_digits = int((rounded_to_4 * 10000) % 100)

        # Consider 00, 50 as round numbers
        return last_two_digits in [0, 50]

    def calculate_time_confluence(self, timestamp: str) -> float:
        """Calculate time-based confluence score."""
        try:
            if 'T' not in timestamp:
                return 0.0

            time_part = timestamp.split('T')[1]
            hour = int(time_part.split(':')[0])

            # Major session opens
            if hour == 8:  # London Open
                return 1.0
            elif hour == 13:  # New York Open
                return 1.0
            elif hour == 0:  # Asian Session
                return 0.5
            elif hour in [1, 9, 14]:  # Near major sessions
                return 0.3
            else:
                return 0.0
        except:
            return 0.0

    def create_ob_zone(self, ob_candle, ob_type: str) -> Dict:
        """
        Create Order Block zone from the LAST OPPOSITE candle before impulse.

        CORRECT INSTITUTIONAL DEFINITION:
        - Bullish OB: Last BEARISH candle before BULLISH impulse (Demand Zone)
        - Bearish OB: Last BULLISH candle before BEARISH impulse (Supply Zone)
        """
        if ob_type == "Bullish":
            # Bullish Order Block = Last bearish candle before bullish impulse
            # Zone = Body of the bearish candle (open to close)
            if ob_candle.open > ob_candle.close:  # Bearish candle
                top = ob_candle.open      # Top of bearish body
                bottom = ob_candle.close  # Bottom of bearish body
            else:  # If somehow bullish, use full range
                top = ob_candle.high
                bottom = ob_candle.low
            entry_price = bottom  # Enter at bottom of demand zone

        else:  # Bearish Order Block
            # Bearish Order Block = Last bullish candle before bearish impulse
            # Zone = Body of the bullish candle (close to open)
            if ob_candle.close > ob_candle.open:  # Bullish candle
                top = ob_candle.close     # Top of bullish body
                bottom = ob_candle.open   # Bottom of bullish body
            else:  # If somehow bearish, use full range
                top = ob_candle.high
                bottom = ob_candle.low
            entry_price = top  # Enter at top of supply zone

        # Ensure we have a proper zone (minimum 0.05% of price for tight zones)
        zone_height = top - bottom
        min_zone_height = ob_candle.close * 0.0005  # 0.05% minimum zone

        if zone_height < min_zone_height:
            # Expand zone slightly while keeping it realistic
            expansion = min_zone_height / 2
            if ob_type == "Bullish":
                top += expansion
                bottom -= expansion
            else:
                top += expansion
                bottom -= expansion

        # Calculate score based on candle characteristics
        body_size = abs(ob_candle.close - ob_candle.open)
        candle_range = ob_candle.high - ob_candle.low
        body_ratio = body_size / candle_range if candle_range > 0 else 0

        # Enhanced scoring: Strong bodies = better Order Blocks
        # Body ratio 0.7+ = Strong OB, 0.5-0.7 = Medium, <0.5 = Weak
        if body_ratio >= 0.7:
            score = 2.0 + (body_ratio - 0.7) * 2  # 2.0-2.6 range
        elif body_ratio >= 0.5:
            score = 1.5 + (body_ratio - 0.5) * 2.5  # 1.5-2.0 range
        else:
            score = 1.0 + body_ratio  # 1.0-1.5 range

        return {
            'timestamp': ob_candle.timestamp,
            'top': top,
            'bottom': bottom,
            'entry_price': entry_price,
            'ob_type': ob_type.lower(),
            'score': score,
            'strength': 'Valid',
            'confluence_factors': []
        }

    def is_strong_impulse_start(self, candles: List, idx: int) -> bool:
        """
        Check if candle at idx is the start of a strong impulse move.

        Criteria:
        - Strong body (>70% of candle range)
        - Breaks recent high/low
        - Above average volume
        - Followed by continuation
        """
        if idx >= len(candles) - 2 or idx < 5:
            return False

        candle = candles[idx]
        next_candle = candles[idx + 1] if idx + 1 < len(candles) else None

        # Check body strength
        body_size = abs(candle.close - candle.open)
        candle_range = candle.high - candle.low
        body_ratio = body_size / candle_range if candle_range > 0 else 0

        if body_ratio < self.timeframe_params['min_impulse_body']:
            return False

        # Check if it breaks recent structure (timeframe-adaptive)
        lookback = min(self.timeframe_params['structure_lookback'], idx)
        recent_candles = candles[idx-lookback:idx]

        if candle.is_bullish:
            recent_highs = [c.high for c in recent_candles]
            if not recent_highs or candle.high <= max(recent_highs):
                return False
        else:
            recent_lows = [c.low for c in recent_candles]
            if not recent_lows or candle.low >= min(recent_lows):
                return False

        # Check for continuation (next candle in same direction)
        if next_candle:
            if candle.is_bullish and next_candle.close <= candle.close:
                return False
            elif not candle.is_bullish and next_candle.close >= candle.close:
                return False

        return True

    def find_last_opposite_candle(self, candles: List, impulse_idx: int) -> int:
        """
        Find the last opposite candle before the impulse.

        For bullish impulse: Find last bearish candle
        For bearish impulse: Find last bullish candle
        """
        if impulse_idx < 2:
            return None

        impulse_candle = candles[impulse_idx]

        # Look back using timeframe-specific lookback
        lookback_start = max(0, impulse_idx - self.timeframe_params['lookback_candles'])

        for i in range(impulse_idx - 1, lookback_start - 1, -1):
            candle = candles[i]

            if impulse_candle.is_bullish:
                # Looking for last bearish candle before bullish impulse
                if candle.open > candle.close:  # Bearish candle
                    return i
            else:
                # Looking for last bullish candle before bearish impulse
                if candle.close > candle.open:  # Bullish candle
                    return i

        return None

    def detect_order_blocks(self, candles: List) -> List[OrderBlockDetection]:
        """
        Detect Order Blocks using CORRECT institutional definition.

        Order Block = Last OPPOSITE candle before strong impulse move
        - Bullish OB: Last BEARISH candle before BULLISH impulse
        - Bearish OB: Last BULLISH candle before BEARISH impulse
        """
        if len(candles) < 20:
            return []

        order_blocks = []

        # Use timeframe-specific recent cutoff
        recent_cutoff = max(0, len(candles) - self.timeframe_params['recent_cutoff'])

        # Calculate average volume for confluence scoring
        avg_volume = sum(c.volume for c in candles) / len(candles)

        # Look for impulse moves and their preceding opposite candles
        for i in range(recent_cutoff + 5, len(candles) - 1):  # Need lookback and lookahead
            current_candle = candles[i]

            # Check if this is start of a strong impulse move
            if self.is_strong_impulse_start(candles, i):

                # Find the last opposite candle before this impulse
                ob_candle_idx = self.find_last_opposite_candle(candles, i)

                if ob_candle_idx is not None and ob_candle_idx >= recent_cutoff:
                    ob_candle = candles[ob_candle_idx]

                    # Determine Order Block type based on impulse direction
                    if current_candle.is_bullish and current_candle.close > current_candle.open:
                        # Bullish impulse -> Look for last bearish candle (Demand Zone)
                        if ob_candle.open > ob_candle.close:  # Bearish candle found
                            ob_type = "bullish"
                            ob_data = self.create_ob_zone(ob_candle, ob_type)
                        else:
                            continue  # Skip if no proper bearish candle found

                    elif not current_candle.is_bullish and current_candle.close < current_candle.open:
                        # Bearish impulse -> Look for last bullish candle (Supply Zone)
                        if ob_candle.close > ob_candle.open:  # Bullish candle found
                            ob_type = "bearish"
                            ob_data = self.create_ob_zone(ob_candle, ob_type)
                        else:
                            continue  # Skip if no proper bullish candle found
                    else:
                        continue  # Skip unclear impulse direction

                    # Enhanced scoring with confluence factors
                    confluence_factors = []
                    score = ob_data['score']

                    # 1. Volume confluence (+1.0) - Use impulse candle volume
                    if current_candle.volume > avg_volume * 1.5:
                        score += 1.0
                        confluence_factors.append("High Volume")

                    # 2. Market structure confluence (+1.5)
                    structure_type, structure_score = self.detect_market_structure(candles, i)
                    if structure_type:
                        score += structure_score
                        confluence_factors.append(structure_type)

                    # 3. Liquidity sweep confluence (+1.0)
                    sweep_type, sweep_score = self.detect_liquidity_sweep(candles, i)
                    if sweep_type:
                        score += sweep_score
                        confluence_factors.append(sweep_type)

                    # 4. Enhanced time-based confluence
                    time_score = self.calculate_time_confluence(ob_candle.timestamp)
                    if time_score > 0:
                        score += time_score
                        if time_score >= 1.0:
                            confluence_factors.append("Major Session Open")
                        elif time_score >= 0.5:
                            confluence_factors.append("Asian Session")
                        else:
                            confluence_factors.append("Session Proximity")

                    # 5. Round number confluence (+0.5)
                    if self.is_near_round_number(ob_candle.close):
                        score += 0.5
                        confluence_factors.append("Round Number")

                    # 6. Structure confluence (check if OB candle breaks structure)
                    if ob_candle_idx >= 5:
                        recent_highs = [c.high for c in candles[ob_candle_idx-5:ob_candle_idx]]
                        recent_lows = [c.low for c in candles[ob_candle_idx-5:ob_candle_idx]]

                        if ob_type == "bullish" and recent_lows and ob_candle.low < min(recent_lows):
                            score += 0.3  # Reduced since we have BOS detection
                            confluence_factors.append("Structure Low")
                        elif ob_type == "bearish" and recent_highs and ob_candle.high > max(recent_highs):
                            score += 0.3  # Reduced since we have BOS detection
                            confluence_factors.append("Structure High")

                    ob_data['score'] = score
                    ob_data['confluence_factors'] = confluence_factors

                    # Determine strength based on score
                    if score >= 8.0:
                        strength = "Strong"
                    elif score >= 5.0:
                        strength = "Medium"
                    elif score >= 3.0:
                        strength = "Valid"
                    else:
                        strength = "Weak"

                    ob_data['strength'] = strength

                    order_blocks.append(OrderBlockDetection(**ob_data))

        # Remove duplicates based on timestamp and zone overlap
        unique_order_blocks = []
        for ob in order_blocks:
            is_duplicate = False
            for existing_ob in unique_order_blocks:
                # Check if same timestamp (exact duplicate)
                if ob.timestamp == existing_ob.timestamp:
                    is_duplicate = True
                    break

                # Check if zones overlap significantly (>80% overlap)
                overlap_top = min(ob.top, existing_ob.top)
                overlap_bottom = max(ob.bottom, existing_ob.bottom)

                if overlap_bottom < overlap_top:  # There is overlap
                    overlap_height = overlap_top - overlap_bottom
                    ob_height = ob.top - ob.bottom
                    existing_height = existing_ob.top - existing_ob.bottom

                    # Calculate overlap percentage
                    overlap_pct = overlap_height / min(ob_height, existing_height)

                    if overlap_pct > 0.8:  # 80% overlap threshold
                        # Keep the one with higher score
                        if ob.score <= existing_ob.score:
                            is_duplicate = True
                            break
                        else:
                            # Remove the existing one and add this better one
                            unique_order_blocks.remove(existing_ob)
                            break

            if not is_duplicate:
                unique_order_blocks.append(ob)

        # Check Order Block status (respect/disrespect)
        unique_order_blocks = self._check_order_block_status(unique_order_blocks, candles)

        # Calculate trading levels (entry, stop loss, take profits)
        unique_order_blocks = self._calculate_trading_levels(unique_order_blocks)

        return unique_order_blocks

    def _check_order_block_status(self, order_blocks: List[OrderBlockDetection], candles: List) -> List[OrderBlockDetection]:
        """Check if Order Blocks have been respected or disrespected."""
        for ob in order_blocks:
            # Find the Order Block candle index
            ob_index = None
            for i, candle in enumerate(candles):
                if candle.timestamp == ob.timestamp:
                    ob_index = i
                    break

            if ob_index is None or ob_index >= len(candles) - 1:
                continue

            # Check subsequent candles for disrespect
            for i in range(ob_index + 1, len(candles)):
                candle = candles[i]

                if ob.ob_type.upper() == 'BULLISH':
                    # Bullish Order Block disrespected if price closes below the zone
                    if candle.close < ob.bottom:
                        ob.status = "DISRESPECTED"
                        ob.disrespect_time = candle.timestamp
                        ob.disrespect_price = candle.close
                        break
                    # Partially filled if price touched the zone
                    elif candle.low <= ob.entry_price and ob.status == "ACTIVE":
                        ob.status = "PARTIALLY_FILLED"

                elif ob.ob_type.upper() == 'BEARISH':
                    # Bearish Order Block disrespected if price closes above the zone
                    if candle.close > ob.top:
                        ob.status = "DISRESPECTED"
                        ob.disrespect_time = candle.timestamp
                        ob.disrespect_price = candle.close
                        break
                    # Partially filled if price touched the zone
                    elif candle.high >= ob.entry_price and ob.status == "ACTIVE":
                        ob.status = "PARTIALLY_FILLED"

        return order_blocks

    def _calculate_trading_levels(self, order_blocks: List[OrderBlockDetection]) -> List[OrderBlockDetection]:
        """Calculate trading levels (stop loss, take profits) for Order Blocks."""
        for ob in order_blocks:
            # Determine pip value based on symbol
            symbol = self.config.symbol if hasattr(self.config, 'symbol') else 'EUR/USD'
            pip_value = 0.01 if 'JPY' in symbol else 0.0001  # JPY pairs have different pip value

            if ob.ob_type.upper() == 'BULLISH':
                # Bullish Order Block: Stop Loss 3 pips below bottom zone
                ob.stop_loss = ob.bottom - (3 * pip_value)
                # Risk calculation
                risk = ob.entry_price - ob.stop_loss

                # Profit Targets (1:2, 1:3, 1:4 Risk:Reward)
                ob.take_profit_1 = ob.entry_price + (risk * 2)  # 1:2 R:R
                ob.take_profit_2 = ob.entry_price + (risk * 3)  # 1:3 R:R
                ob.take_profit_3 = ob.entry_price + (risk * 4)  # 1:4 R:R

            elif ob.ob_type.upper() == 'BEARISH':
                # Bearish Order Block: Stop Loss 3 pips above top zone
                ob.stop_loss = ob.top + (3 * pip_value)
                # Risk calculation
                risk = ob.stop_loss - ob.entry_price

                # Profit Targets (1:2, 1:3, 1:4 Risk:Reward)
                ob.take_profit_1 = ob.entry_price - (risk * 2)  # 1:2 R:R
                ob.take_profit_2 = ob.entry_price - (risk * 3)  # 1:3 R:R
                ob.take_profit_3 = ob.entry_price - (risk * 4)  # 1:4 R:R

            # Calculate risk in pips
            risk = abs(ob.entry_price - ob.stop_loss)
            ob.risk_pips = risk / pip_value

        return order_blocks

    def validate_order_blocks(self, order_blocks: List[OrderBlockDetection],
                            candles: List, current_idx: int) -> List[OrderBlockDetection]:
        """Validate Order Blocks against current price action."""
        if current_idx >= len(candles):
            return order_blocks
            
        current_price = candles[current_idx].close
        buffer_percent = 0.005  # 0.5% buffer
        
        validated_obs = []
        
        for ob in order_blocks:
            # Find OB candle index
            ob_idx = None
            for i, candle in enumerate(candles):
                if candle.timestamp == ob.timestamp:
                    ob_idx = i
                    break
                    
            if ob_idx is None or ob_idx >= current_idx:
                continue
                
            # Check if OB is still valid
            top_buffer = ob.top * (1 + buffer_percent)
            bottom_buffer = ob.bottom * (1 - buffer_percent)
            
            if ob.ob_type == "Bullish":
                # Bullish OB invalidated if price closes below bottom with buffer
                if current_price < bottom_buffer:
                    ob.strength = "Invalidated"
                else:
                    # Check for successful retests
                    retest_count = 0
                    for i in range(ob_idx + 1, current_idx + 1):
                        candle = candles[i]
                        if (candle.low <= ob.top and candle.low >= ob.bottom and 
                            candle.close > ob.bottom):
                            retest_count += 1
                    
                    if retest_count > 0:
                        ob.confluence_factors.append(f"{retest_count} Successful Retests")
                        ob.score += retest_count * 0.5
                        
            else:  # Bearish OB
                # Bearish OB invalidated if price closes above top with buffer
                if current_price > top_buffer:
                    ob.strength = "Invalidated"
                else:
                    # Check for successful retests
                    retest_count = 0
                    for i in range(ob_idx + 1, current_idx + 1):
                        candle = candles[i]
                        if (candle.high >= ob.bottom and candle.high <= ob.top and 
                            candle.close < ob.top):
                            retest_count += 1
                    
                    if retest_count > 0:
                        ob.confluence_factors.append(f"{retest_count} Successful Retests")
                        ob.score += retest_count * 0.5
            
            validated_obs.append(ob)
            
        return validated_obs


async def analyze_order_blocks():
    """Main Order Block analysis function."""
    print("[SEARCH] ORDER BLOCK ANALYSIS")
    print("=" * 50)
    
    # Load configuration
    config = TradingConfig.load_from_toml('config/config.toml')
    
    # Read market data
    data_reader = DataReader(config)
    candles = await data_reader.read_data()
    
    print(f"[CHART] Analyzing {len(candles)} candles of {config.symbol}")
    print(f"[MONEY] Current Price: ${candles[-1].close:,.2f}")
    print(f"[UP] Latest Candle: {'[GREEN]' if candles[-1].is_bullish else '[RED]'} {'Bullish' if candles[-1].is_bullish else 'Bearish'}")
    print()
    
    # Initialize analyzer
    analyzer = OrderBlockAnalyzer(config)
    
    # Detect Order Blocks
    order_blocks = analyzer.detect_order_blocks(candles)
    
    # Validate against current price
    validated_obs = analyzer.validate_order_blocks(order_blocks, candles, len(candles) - 1)
    
    # Filter for valid/strong OBs
    active_obs = [ob for ob in validated_obs if ob.strength in ['Valid', 'Medium', 'Strong']]
    
    print("[DART] ORDER BLOCK DETECTION RESULTS")
    print("=" * 40)
    print(f"Total Order Blocks Detected: {len(order_blocks)}")
    print(f"Currently Valid Order Blocks: {len(active_obs)}")
    print()
    
    if active_obs:
        print("📍 ACTIVE ORDER BLOCKS:")
        print("-" * 25)
        
        # Sort by score (best first)
        active_obs.sort(key=lambda x: x.score, reverse=True)
        
        for i, ob in enumerate(active_obs[:10], 1):  # Show top 10
            type_emoji = "[GREEN]" if ob.ob_type == "Bullish" else "[RED]"
            strength_emoji = {"Strong": "💪", "Medium": "👍", "Valid": "[OK]", "Weak": "👎", "Invalidated": "[FAIL]"}
            
            print(f"{i:2d}. {type_emoji} {strength_emoji.get(ob.strength, '❓')} {ob.ob_type.upper()} OB")
            print(f"    [DATE] Time: {ob.timestamp}")
            print(f"    [CHART] Zone: ${ob.bottom:,.2f} - ${ob.top:,.2f}")
            print(f"    [DART] Entry: ${ob.entry_price:,.2f}")
            print(f"    [STAR] Score: {ob.score:.2f} | Strength: {ob.strength}")
            
            if ob.confluence_factors:
                print(f"    [LINK] Confluence: {', '.join(ob.confluence_factors)}")
            print()
    
    else:
        print("[WARN] No active Order Blocks found")
        print("   • Wait for strong impulse moves")
        print("   • Look for volume confirmation")
        print("   • Monitor key structure levels")
    
    return active_obs, candles


def main():
    """Main entry point."""
    try:
        return asyncio.run(analyze_order_blocks())
    except Exception as e:
        print(f"[FAIL] Error: {e}")
        return [], []


if __name__ == "__main__":
    main()
