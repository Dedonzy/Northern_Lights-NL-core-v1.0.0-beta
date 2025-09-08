#!/usr/bin/env python3
"""
Northern Lights Trading Engine - Backtesting System
Comprehensive backtesting with Order Block and CVD analysis
"""

import asyncio
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from trading_engine.core.config import TradingConfig
from trading_engine.data.data_reader import DataReader
from trading_engine.analysis.cvd_analyzer import CVDAnalyzer
from order_block_analyzer import OrderBlockAnalyzer, OrderBlockDetection


@dataclass
class Trade:
    """Represents a completed trade."""
    entry_time: str
    exit_time: str
    direction: str  # 'LONG' or 'SHORT'
    entry_price: float
    exit_price: float
    stop_loss: float
    take_profit: float
    quantity: float
    pnl: float
    pnl_percent: float
    exit_reason: str  # 'TP', 'SL', 'Signal_Change', 'End_of_Data'
    signal_strength: float
    ob_score: float = 0.0
    cvd_confirmation: bool = False


@dataclass
class BacktestResults:
    """Comprehensive backtest results."""
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0
    total_pnl: float = 0.0
    total_pnl_percent: float = 0.0
    max_drawdown: float = 0.0
    max_drawdown_percent: float = 0.0
    sharpe_ratio: float = 0.0
    profit_factor: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    largest_win: float = 0.0
    largest_loss: float = 0.0
    trades: List[Trade] = field(default_factory=list)
    equity_curve: List[float] = field(default_factory=list)
    timestamps: List[str] = field(default_factory=list)


class BacktestingEngine:
    """Advanced backtesting engine with Order Block and CVD integration."""

    def __init__(self, config: TradingConfig, initial_balance: float = 10000.0, risk_percent: float = 0.02):
        self.config = config
        self.initial_balance = initial_balance
        self.current_balance = initial_balance
        self.position = None
        self.risk_percent = risk_percent
        self.cvd_analyzer = CVDAnalyzer()
        self.ob_analyzer = OrderBlockAnalyzer(config)
        
    def calculate_position_size(self, entry_price: float, stop_loss: float,
                              risk_percent: float = 0.02) -> float:
        """Calculate position size based on risk management."""
        risk_amount = self.current_balance * risk_percent
        price_diff = abs(entry_price - stop_loss)

        if price_diff == 0:
            return 0

        position_size = risk_amount / price_diff
        return min(position_size, self.current_balance * 0.95 / entry_price)

    def calculate_atr(self, candles: List, current_idx: int, periods: int = 14) -> float:
        """Calculate Average True Range."""
        if current_idx < periods:
            periods = current_idx

        atr_periods = []
        for i in range(max(1, current_idx - periods + 1), current_idx + 1):
            if i > 0:
                candle = candles[i]
                prev_candle = candles[i-1]
                high_low = candle.high - candle.low
                high_close = abs(candle.high - prev_candle.close)
                low_close = abs(candle.low - prev_candle.close)
                true_range = max(high_low, high_close, low_close)
                atr_periods.append(true_range)

        return sum(atr_periods) / len(atr_periods) if atr_periods else 0.02

    def find_swing_levels(self, candles: List, current_idx: int) -> Dict:
        """Find swing high/low levels for structure-based targets."""
        lookback = min(50, current_idx)
        start_idx = max(0, current_idx - lookback)

        highs = [c.high for c in candles[start_idx:current_idx]]
        lows = [c.low for c in candles[start_idx:current_idx]]

        # Find recent swing levels
        swing_high = max(highs) if highs else candles[current_idx].high
        swing_low = min(lows) if lows else candles[current_idx].low

        return {
            'next_resistance': swing_high,
            'next_support': swing_low,
            'recent_high': swing_high,
            'recent_low': swing_low
        }

    def calculate_structure_stop_loss(self, candles: List, entry_idx: int,
                                    ob_data: Dict, signal_type: str) -> float:
        """Calculate structure-based stop loss."""
        atr = self.calculate_atr(candles, entry_idx)
        buffer = atr * 0.2  # 20% of ATR as buffer

        if signal_type in ['BUY', 'STRONG_BUY']:
            # For bullish: stop below OB zone with buffer
            stop_loss = ob_data.get('bottom', candles[entry_idx].low) - buffer
        else:
            # For bearish: stop above OB zone with buffer
            stop_loss = ob_data.get('top', candles[entry_idx].high) + buffer

        return stop_loss

    def calculate_multiple_take_profits(self, entry_price: float, stop_loss: float,
                                      candles: List, entry_idx: int,
                                      signal_type: str) -> Dict:
        """Calculate multiple take profit levels."""
        risk = abs(entry_price - stop_loss)
        swing_levels = self.find_swing_levels(candles, entry_idx)

        if signal_type in ['BUY', 'STRONG_BUY']:
            take_profits = {
                'tp1': entry_price + (risk * 2),    # 1:2 R:R
                'tp2': entry_price + (risk * 4),    # 1:4 R:R
                'tp3': entry_price + (risk * 6),    # 1:6 R:R
                'structure_tp': swing_levels['next_resistance']
            }
        else:
            take_profits = {
                'tp1': entry_price - (risk * 2),    # 1:2 R:R
                'tp2': entry_price - (risk * 4),    # 1:4 R:R
                'tp3': entry_price - (risk * 6),    # 1:6 R:R
                'structure_tp': swing_levels['next_support']
            }

        return take_profits
    
    def generate_trading_signals(self, candles: List, cvd_analysis: Dict, 
                               order_blocks: List[OrderBlockDetection], 
                               current_idx: int) -> Dict:
        """Generate trading signals based on CVD and Order Block analysis."""
        if current_idx < 20:  # Need enough data
            return {'signal': 'HOLD', 'strength': 0, 'ob_score': 0, 'cvd_confirmation': False}
        
        current_candle = candles[current_idx]
        current_price = current_candle.close
        
        # CVD Analysis
        cvd_trend = cvd_analysis.get('trend', {})
        cvd_signal = cvd_trend.get('signal', 'hold')
        cvd_strength = cvd_trend.get('strength', 0)
        
        # Order Block Analysis - More lenient proximity check
        nearby_obs = []
        for ob in order_blocks:
            if ob.strength in ['Valid', 'Medium', 'Strong']:
                # Check if price is near OB zone (within 2%)
                if (current_price >= ob.bottom * 0.98 and
                    current_price <= ob.top * 1.02):
                    nearby_obs.append(ob)
        
        # Signal generation logic
        signal_strength = 0
        signal = 'HOLD'
        ob_score = 0
        cvd_confirmation = False
        
        # Price action signals (when CVD is not available)
        if cvd_strength == 0:  # No volume data available (forex)
            # Use price action instead
            recent_candles = candles[max(0, current_idx-5):current_idx+1]
            if len(recent_candles) >= 3:
                price_momentum = (recent_candles[-1].close - recent_candles[0].close) / recent_candles[0].close

                if price_momentum > 0.002:  # 0.2% upward momentum
                    signal_strength += 1
                    signal = 'BUY'
                    cvd_confirmation = True
                elif price_momentum < -0.002:  # 0.2% downward momentum
                    signal_strength -= 1
                    signal = 'SELL'
                    cvd_confirmation = True
        else:
            # CVD-based signals (More lenient)
            if cvd_signal == 'buy' and cvd_strength > 0.2:  # Reduced threshold
                signal_strength += 2
                signal = 'BUY'
                cvd_confirmation = True
            elif cvd_signal == 'sell' and cvd_strength > 0.2:  # Reduced threshold
                signal_strength -= 2
                signal = 'SELL'
                cvd_confirmation = True

        # Order Block confluence (Primary signals)
        if nearby_obs:
            best_ob = max(nearby_obs, key=lambda x: x.score)
            ob_score = best_ob.score

            # Order Block can generate signals independently
            if best_ob.ob_type.upper() == 'BULLISH':
                if signal == 'BUY':
                    signal_strength += 2  # Strong confluence
                else:
                    signal_strength += 3  # Order Block primary signal
                    signal = 'BUY'

            elif best_ob.ob_type.upper() == 'BEARISH':
                if signal == 'SELL':
                    signal_strength -= 2  # Strong confluence
                else:
                    signal_strength -= 3  # Order Block primary signal
                    signal = 'SELL'
        
        # Final signal determination
        if signal_strength >= 2:
            final_signal = 'STRONG_BUY' if signal == 'BUY' else 'STRONG_SELL'
        elif signal_strength == 1:
            final_signal = signal
        elif signal_strength == -1:
            final_signal = 'SELL'
        elif signal_strength <= -2:
            final_signal = 'STRONG_SELL'
        else:
            final_signal = 'HOLD'
        
        return {
            'signal': final_signal,
            'strength': abs(signal_strength),
            'ob_score': ob_score,
            'cvd_confirmation': cvd_confirmation
        }
    
    def execute_trade(self, signal: Dict, candles: List, current_idx: int,
                     ob_data: Dict = None) -> Optional[Trade]:
        """Execute enhanced trade based on signal with structure-based levels."""
        if signal['signal'] == 'HOLD' or signal['strength'] < 1:
            return None

        current_candle = candles[current_idx]
        entry_price = current_candle.close

        # Use structure-based stop loss if OB data available
        if ob_data:
            stop_loss = self.calculate_structure_stop_loss(candles, current_idx,
                                                         ob_data, signal['signal'])
            take_profits = self.calculate_multiple_take_profits(entry_price, stop_loss,
                                                              candles, current_idx,
                                                              signal['signal'])
        else:
            # Fallback to ATR-based levels
            atr = self.calculate_atr(candles, current_idx)

            if signal['signal'] in ['BUY', 'STRONG_BUY']:
                stop_loss = entry_price - (atr * 2)
                take_profits = {
                    'tp1': entry_price + (atr * 2),
                    'tp2': entry_price + (atr * 4),
                    'tp3': entry_price + (atr * 6)
                }
            else:
                stop_loss = entry_price + (atr * 2)
                take_profits = {
                    'tp1': entry_price - (atr * 2),
                    'tp2': entry_price - (atr * 4),
                    'tp3': entry_price - (atr * 6)
                }

        # Calculate risk-reward ratios
        risk = abs(entry_price - stop_loss)
        rr_ratios = {}
        for tp_name, tp_price in take_profits.items():
            if tp_name != 'structure_tp':  # Skip structure TP for R:R calc
                reward = abs(tp_price - entry_price)
                rr_ratios[tp_name] = reward / risk if risk > 0 else 0

        # Only take trades with minimum 1:3 R:R on TP2
        if 'tp2' in rr_ratios and rr_ratios['tp2'] < 3.0:
            return None  # Skip low R:R trades

        # Position sizing based on confluence score
        base_risk = 0.02  # 2% base risk
        confluence_score = ob_data.get('score', 2.0) if ob_data else 2.0

        if confluence_score >= 8.0:  # High confluence
            risk_percent = base_risk * 1.5  # 3% risk
        elif confluence_score >= 5.0:  # Medium confluence
            risk_percent = base_risk  # 2% risk
        else:  # Low confluence
            risk_percent = base_risk * 0.5  # 1% risk

        # Calculate position size
        quantity = self.calculate_position_size(entry_price, stop_loss, risk_percent)

        if quantity <= 0:
            return None
        
        # Determine direction
        direction = 'LONG' if signal['signal'] in ['BUY', 'STRONG_BUY'] else 'SHORT'

        # Use primary take profit (TP2) for the trade object
        primary_tp = take_profits.get('tp2', take_profits.get('tp1', entry_price))

        # Create trade object (will be completed when exit conditions are met)
        trade = Trade(
            entry_time=current_candle.timestamp,
            exit_time="",
            direction=direction,
            entry_price=entry_price,
            exit_price=0,
            stop_loss=stop_loss,
            take_profit=primary_tp,
            quantity=quantity,
            pnl=0,
            pnl_percent=0,
            exit_reason="",
            signal_strength=signal['strength'],
            ob_score=signal['ob_score'],
            cvd_confirmation=signal['cvd_confirmation']
        )

        # Store additional metadata for enhanced analysis
        if not hasattr(trade, 'metadata'):
            trade.metadata = {}
        trade.metadata.update({
            'take_profits': take_profits,
            'rr_ratios': rr_ratios,
            'confluence_score': confluence_score,
            'enhanced_system': True
        })
        
        return trade
    
    def check_exit_conditions(self, trade: Trade, candles: List, current_idx: int) -> Tuple[bool, str]:
        """Check if trade should be exited."""
        current_candle = candles[current_idx]
        current_price = current_candle.close
        
        if trade.direction == 'LONG':
            # Check take profit
            if current_price >= trade.take_profit:
                return True, 'TP'
            # Check stop loss
            elif current_price <= trade.stop_loss:
                return True, 'SL'
        else:  # SHORT
            # Check take profit
            if current_price <= trade.take_profit:
                return True, 'TP'
            # Check stop loss
            elif current_price >= trade.stop_loss:
                return True, 'SL'
        
        return False, ''
    
    def complete_trade(self, trade: Trade, exit_candle, exit_reason: str) -> Trade:
        """Complete trade and calculate PnL."""
        trade.exit_time = exit_candle.timestamp
        trade.exit_price = exit_candle.close
        trade.exit_reason = exit_reason
        
        if trade.direction == 'LONG':
            pnl = (trade.exit_price - trade.entry_price) * trade.quantity
        else:  # SHORT
            pnl = (trade.entry_price - trade.exit_price) * trade.quantity
        
        trade.pnl = pnl
        trade.pnl_percent = (pnl / (trade.entry_price * trade.quantity)) * 100
        
        # Update balance
        self.current_balance += pnl
        
        return trade

    async def run_backtest_with_live_data(self, symbol: str) -> BacktestResults:
        """Run backtest using live data from dual source system."""
        try:
            from dual_source_reader import DualSourceReader

            # Use dual source reader to get live data
            dual_reader = DualSourceReader(self.config)
            candles = await dual_reader.read_data_smart(symbol)

            if not candles or len(candles) < 50:
                raise ValueError(f"Insufficient data for backtesting: {len(candles) if candles else 0} candles")

            print(f"[CHART] Backtesting {len(candles)} candles of {symbol}")
            print(f"[MONEY] Initial Balance: ${self.initial_balance:,.2f}")
            print(f"[SHIELD] Risk per Trade: {self.risk_percent*100:.1f}%")

            # Reset state
            self.current_balance = self.initial_balance
            self.position = None
            self.cvd_analyzer.reset()

            results = BacktestResults()
            results.initial_balance = self.initial_balance
            results.symbol = symbol
            results.timeframe = self.config.interval

            # Run backtest simulation
            for i in range(20, len(candles)):  # Start from candle 20 for indicators
                current_candles = candles[:i+1]
                current_candle = candles[i]

                # Analyze current market state
                cvd_array = self.cvd_analyzer.compute_cvd(current_candles)
                order_blocks = self.ob_analyzer.detect_order_blocks(current_candles)

                # Convert CVD array to expected format
                current_cvd = cvd_array[-1] if len(cvd_array) > 0 else 0
                prev_cvd = cvd_array[-2] if len(cvd_array) > 1 else 0
                cvd_change = current_cvd - prev_cvd

                cvd_analysis = {
                    'current_cvd': current_cvd,
                    'trend': {
                        'signal': 'buy' if cvd_change > 0 else 'sell' if cvd_change < 0 else 'hold',
                        'strength': min(abs(cvd_change) / 1000, 1.0)  # Normalize strength
                    }
                }

                # Generate trading signal
                signal = self.generate_trading_signals(current_candles, cvd_analysis, order_blocks, i)

                # Execute trades based on signal (more lenient)
                if signal and signal.get('signal') not in ['HOLD', 'WAIT'] and abs(signal.get('strength', 0)) >= 1 and not self.position:
                    # Open new position
                    trade = self.execute_trade(signal, current_candles, i)
                    if trade:
                        results.trades.append(trade)
                elif self.position:
                    # Check exit conditions for existing position
                    should_exit, exit_reason = self.check_exit_conditions(self.position, current_candles, i)
                    if should_exit:
                        completed_trade = self.complete_trade(self.position, current_candle, exit_reason)
                        # Update the trade in results
                        for j, t in enumerate(results.trades):
                            if t.entry_time == completed_trade.entry_time:
                                results.trades[j] = completed_trade
                                break
                        self.position = None

                # Record equity
                results.equity_curve.append(self.current_balance)
                results.timestamps.append(current_candle.timestamp)

            # Close any remaining position
            if self.position:
                completed_trade = self.complete_trade(self.position, candles[-1], "End of backtest")
                for j, t in enumerate(results.trades):
                    if t.entry_time == completed_trade.entry_time:
                        results.trades[j] = completed_trade
                        break
                self.position = None

            # Calculate final metrics
            results.final_balance = self.current_balance
            results.total_pnl = results.final_balance - results.initial_balance
            results.total_pnl_percent = (results.total_pnl / results.initial_balance) * 100

            if results.trades:
                winning_trades = [t for t in results.trades if t.pnl > 0]
                losing_trades = [t for t in results.trades if t.pnl < 0]

                results.total_trades = len(results.trades)
                results.winning_trades = len(winning_trades)
                results.losing_trades = len(losing_trades)
                results.win_rate = (results.winning_trades / results.total_trades) * 100 if results.total_trades > 0 else 0

                if winning_trades:
                    results.avg_win = sum(t.pnl for t in winning_trades) / len(winning_trades)
                    results.largest_win = max(t.pnl for t in winning_trades)

                if losing_trades:
                    results.avg_loss = sum(t.pnl for t in losing_trades) / len(losing_trades)
                    results.largest_loss = min(t.pnl for t in losing_trades)

                # Calculate profit factor
                total_wins = sum(t.pnl for t in winning_trades)
                total_losses = abs(sum(t.pnl for t in losing_trades))
                results.profit_factor = total_wins / total_losses if total_losses > 0 else float('inf')

                # Calculate max drawdown
                peak = results.initial_balance
                max_dd = 0
                for equity in results.equity_curve:
                    if equity > peak:
                        peak = equity
                    drawdown = peak - equity
                    if drawdown > max_dd:
                        max_dd = drawdown

                results.max_drawdown = max_dd
                results.max_drawdown_percent = (max_dd / peak) * 100 if peak > 0 else 0

            return results

        except Exception as e:
            print(f"[FAIL] Live data backtest error: {e}")
            raise


async def run_backtest(start_date: str = None, end_date: str = None,
                      initial_balance: float = 10000.0) -> BacktestResults:
    """Run comprehensive backtest."""
    print("[REFRESH] STARTING BACKTEST")
    print("=" * 30)
    
    # Load configuration
    config = TradingConfig.load_from_toml('config/config.toml')
    
    # Read historical data
    data_reader = DataReader(config)
    candles = await data_reader.read_data()
    
    print(f"[CHART] Backtesting {len(candles)} candles")
    print(f"[MONEY] Initial Balance: ${initial_balance:,.2f}")
    print(f"[UP] Symbol: {config.symbol}")
    print(f"[TIME] Timeframe: {config.interval}")
    print()
    
    # Initialize backtesting engine
    engine = BacktestingEngine(config, initial_balance)
    
    # Detect Order Blocks for entire dataset
    order_blocks = engine.ob_analyzer.detect_order_blocks(candles)
    
    # Run CVD analysis
    cvd_series = engine.cvd_analyzer.compute_cvd(candles)
    
    # Initialize results
    results = BacktestResults()
    current_trade = None
    equity_curve = [initial_balance]
    
    print("[ROCKET] RUNNING BACKTEST...")
    print("-" * 20)
    
    # Main backtesting loop
    for i in range(20, len(candles)):  # Start from index 20 to have enough data
        current_candle = candles[i]
        
        # Update CVD analysis for current position
        cvd_analysis = {
            'trend': engine.cvd_analyzer.analyze_cvd_trend(candles[:i+1]),
            'cvd_series': cvd_series[:i+1]
        }
        
        # Validate Order Blocks up to current point
        validated_obs = engine.ob_analyzer.validate_order_blocks(
            order_blocks, candles, i
        )
        
        # Check if we have an open trade
        if current_trade:
            # Check exit conditions
            should_exit, exit_reason = engine.check_exit_conditions(current_trade, candles, i)
            
            if should_exit:
                # Complete the trade
                completed_trade = engine.complete_trade(current_trade, current_candle, exit_reason)
                results.trades.append(completed_trade)
                current_trade = None
                
                # Print trade result
                pnl_emoji = "[WIN]" if completed_trade.pnl > 0 else "[FAIL]"
                print(f"{pnl_emoji} Trade #{len(results.trades)}: {completed_trade.direction} "
                      f"${completed_trade.pnl:+.2f} ({completed_trade.pnl_percent:+.1f}%) - {exit_reason}")
        
        # If no open trade, look for new signals
        if not current_trade:
            signal = engine.generate_trading_signals(candles, cvd_analysis, validated_obs, i)
            
            if signal['signal'] != 'HOLD' and abs(signal['strength']) >= 1:
                current_trade = engine.execute_trade(signal, candles, i)
                
                if current_trade:
                    print(f"[UP] New {current_trade.direction} trade @ ${current_trade.entry_price:.2f} "
                          f"(Strength: {signal['strength']}, OB Score: {signal['ob_score']:.1f})")
        
        # Update equity curve
        equity_curve.append(engine.current_balance)
        results.timestamps.append(current_candle.timestamp)
    
    # Close any remaining open trade
    if current_trade:
        completed_trade = engine.complete_trade(current_trade, candles[-1], 'End_of_Data')
        results.trades.append(completed_trade)
    
    # Calculate final results
    results.equity_curve = equity_curve
    results.total_trades = len(results.trades)
    
    if results.total_trades > 0:
        winning_trades = [t for t in results.trades if t.pnl > 0]
        losing_trades = [t for t in results.trades if t.pnl < 0]
        
        results.winning_trades = len(winning_trades)
        results.losing_trades = len(losing_trades)
        results.win_rate = (results.winning_trades / results.total_trades) * 100
        
        results.total_pnl = sum(t.pnl for t in results.trades)
        results.total_pnl_percent = ((engine.current_balance - initial_balance) / initial_balance) * 100
        
        if winning_trades:
            results.avg_win = sum(t.pnl for t in winning_trades) / len(winning_trades)
            results.largest_win = max(t.pnl for t in winning_trades)
        
        if losing_trades:
            results.avg_loss = sum(t.pnl for t in losing_trades) / len(losing_trades)
            results.largest_loss = min(t.pnl for t in losing_trades)
        
        # Calculate max drawdown
        peak = initial_balance
        max_dd = 0
        for balance in equity_curve:
            if balance > peak:
                peak = balance
            drawdown = peak - balance
            if drawdown > max_dd:
                max_dd = drawdown
        
        results.max_drawdown = max_dd
        results.max_drawdown_percent = (max_dd / peak) * 100 if peak > 0 else 0
        
        # Calculate profit factor
        gross_profit = sum(t.pnl for t in winning_trades) if winning_trades else 0
        gross_loss = abs(sum(t.pnl for t in losing_trades)) if losing_trades else 1
        results.profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
    
    return results


def main():
    """Main entry point."""
    try:
        results = asyncio.run(run_backtest())
        
        print("\n" + "=" * 50)
        print("[CHART] BACKTEST RESULTS")
        print("=" * 50)
        
        print(f"💼 Total Trades: {results.total_trades}")
        print(f"[OK] Winning Trades: {results.winning_trades}")
        print(f"[FAIL] Losing Trades: {results.losing_trades}")
        print(f"[DART] Win Rate: {results.win_rate:.1f}%")
        print()
        print(f"[MONEY] Total P&L: ${results.total_pnl:+,.2f}")
        print(f"[UP] Total Return: {results.total_pnl_percent:+.1f}%")
        print(f"[DOWN] Max Drawdown: ${results.max_drawdown:,.2f} ({results.max_drawdown_percent:.1f}%)")
        print(f"[BALANCE] Profit Factor: {results.profit_factor:.2f}")
        print()
        print(f"[TROPHY] Average Win: ${results.avg_win:,.2f}")
        print(f"[LOSS] Average Loss: ${results.avg_loss:,.2f}")
        print(f"[ROCKET] Largest Win: ${results.largest_win:,.2f}")
        print(f"💥 Largest Loss: ${results.largest_loss:,.2f}")
        
        return results

    except Exception as e:
        print(f"[FAIL] Backtest Error: {e}")
        return None


if __name__ == "__main__":
    main()
