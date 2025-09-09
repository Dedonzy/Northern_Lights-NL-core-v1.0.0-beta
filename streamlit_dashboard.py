#!/usr/bin/env python3
"""
Northern Lights Trading Engine - Streamlit Dashboard
Interactive web interface for real-time trading analysis.
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import asyncio
import time
from datetime import datetime, timedelta
import numpy as np

# Import trading engine components
from trading_engine.core.config import TradingConfig
from trading_engine.data.data_reader import DataReader
from trading_engine.analysis.cvd_analyzer import CVDAnalyzer

# Import Order Block and Backtesting components
from order_block_analyzer import OrderBlockAnalyzer, analyze_order_blocks
from backtesting_engine import run_backtest, BacktestingEngine
from dual_source_reader import DualSourceReader

# Page configuration
st.set_page_config(
    page_title="Northern Lights Trading Engine",
    page_icon="🌟",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #1f77b4;
    }
    .bullish {
        color: #00ff00;
        font-weight: bold;
    }
    .bearish {
        color: #ff0000;
        font-weight: bold;
    }
    .neutral {
        color: #ffa500;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

@st.cache_data(ttl=60)  # Cache for 1 minute
def load_market_data(source, symbol, interval, limit):
    """Load market data with caching using dual source system."""
    try:
        # Load configuration for dual source system
        config = TradingConfig.load_from_toml('config/config.toml')

        # Override specific parameters
        config.symbol = symbol
        config.interval = interval
        config.limit = limit if source == "binance" else 500  # TwelveData uses output_size

        # Run async function in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        # Use dual source reader for intelligent routing
        dual_reader = DualSourceReader(config)
        candles = loop.run_until_complete(dual_reader.read_data_smart(symbol))

        loop.close()

        return candles, None
    except Exception as e:
        return None, str(e)

def analyze_cvd(candles):
    """Perform CVD analysis."""
    analyzer = CVDAnalyzer()
    
    # Get CVD series
    cvd_series = analyzer.compute_cvd(candles)
    
    # Get trend analysis
    trend = analyzer.analyze_cvd_trend(candles, short_period=10, long_period=20)
    
    # Get divergence analysis
    divergence = analyzer.detect_cvd_divergence(candles, lookback=20)
    
    # Get statistics
    stats = analyzer.get_cvd_statistics(candles)
    
    return {
        'cvd_series': cvd_series,
        'trend': trend,
        'divergence': divergence,
        'stats': stats
    }

def create_price_chart(candles, cvd_analysis, order_blocks=None):
    """Create interactive price and CVD chart with Order Block visualization."""
    df = pd.DataFrame([{
        'timestamp': c.timestamp,
        'open': c.open,
        'high': c.high,
        'low': c.low,
        'close': c.close,
        'volume': c.volume
    } for c in candles])

    df['cvd'] = cvd_analysis['cvd_series']
    
    # Create subplots
    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        subplot_titles=('Price Chart', 'CVD Analysis', 'Volume'),
        row_heights=[0.5, 0.3, 0.2]
    )
    
    # Candlestick chart
    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df['open'],
            high=df['high'],
            low=df['low'],
            close=df['close'],
            name='Price',
            increasing_line_color='#00ff00',
            decreasing_line_color='#ff0000'
        ),
        row=1, col=1
    )

    # Add Order Block rectangles
    if order_blocks:
        for i, ob in enumerate(order_blocks):
            if ob.strength in ['Valid', 'Medium', 'Strong']:
                # Find the index of the OB timestamp
                ob_idx = None
                for idx, candle in enumerate(candles):
                    if candle.timestamp == ob.timestamp:
                        ob_idx = idx
                        break

                if ob_idx is not None:
                    # Color based on OB type and strength
                    if ob.ob_type == 'Bullish':
                        color = 'rgba(0, 255, 0, 0.3)' if ob.strength == 'Strong' else 'rgba(0, 200, 0, 0.2)'
                        line_color = 'green'
                    else:
                        color = 'rgba(255, 0, 0, 0.3)' if ob.strength == 'Strong' else 'rgba(200, 0, 0, 0.2)'
                        line_color = 'red'

                    # Add rectangle for Order Block zone
                    fig.add_shape(
                        type="rect",
                        x0=ob_idx,
                        y0=ob.bottom,
                        x1=len(df) - 1,  # Extend to current time
                        y1=ob.top,
                        fillcolor=color,
                        line=dict(color=line_color, width=1, dash='dot'),
                        row=1, col=1
                    )

                    # Add annotation for Order Block
                    fig.add_annotation(
                        x=ob_idx,
                        y=ob.top,
                        text=f"{ob.ob_type} OB<br>Score: {ob.score:.1f}",
                        showarrow=True,
                        arrowhead=2,
                        arrowsize=1,
                        arrowwidth=2,
                        arrowcolor=line_color,
                        bgcolor=color,
                        bordercolor=line_color,
                        borderwidth=1,
                        font=dict(size=10),
                        row=1, col=1
                    )

    # CVD line
    fig.add_trace(
        go.Scatter(
            x=df.index,
            y=df['cvd'],
            mode='lines',
            name='CVD',
            line=dict(color='#1f77b4', width=2)
        ),
        row=2, col=1
    )
    
    # CVD moving averages
    if len(df) >= 20:
        cvd_ma_10 = df['cvd'].rolling(10).mean()
        cvd_ma_20 = df['cvd'].rolling(20).mean()
        
        fig.add_trace(
            go.Scatter(
                x=df.index,
                y=cvd_ma_10,
                mode='lines',
                name='CVD MA(10)',
                line=dict(color='orange', width=1, dash='dash')
            ),
            row=2, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=df.index,
                y=cvd_ma_20,
                mode='lines',
                name='CVD MA(20)',
                line=dict(color='red', width=1, dash='dash')
            ),
            row=2, col=1
        )
    
    # Volume bars
    colors = ['green' if c.is_bullish else 'red' for c in candles]
    fig.add_trace(
        go.Bar(
            x=df.index,
            y=df['volume'],
            name='Volume',
            marker_color=colors,
            opacity=0.7
        ),
        row=3, col=1
    )
    
    # Update layout
    fig.update_layout(
        title="Northern Lights Trading Analysis",
        xaxis_title="Time",
        height=800,
        showlegend=True,
        template="plotly_white"
    )
    
    fig.update_xaxes(rangeslider_visible=False)
    
    return fig

def calculate_entry_levels(candles, cvd_analysis, current_price, signal_strength, order_block=None):
    """Calculate precise entry levels with Order Block integration."""

    # Get recent price data for support/resistance
    recent_highs = [c.high for c in candles[-20:]]
    recent_lows = [c.low for c in candles[-20:]]
    recent_closes = [c.close for c in candles[-10:]]

    # Calculate ATR for volatility-based stops
    atr_periods = []
    for i in range(1, min(14, len(candles))):
        high_low = candles[i].high - candles[i].low
        high_close = abs(candles[i].high - candles[i-1].close)
        low_close = abs(candles[i].low - candles[i-1].close)
        true_range = max(high_low, high_close, low_close)
        atr_periods.append(true_range)

    atr = sum(atr_periods) / len(atr_periods) if atr_periods else current_price * 0.02

    # Support and resistance levels
    resistance = max(recent_highs)
    support = min(recent_lows)

    entry_data = {}

    # Order Block based entries (Priority)
    if order_block and abs(signal_strength) >= 2:
        if order_block.ob_type == 'BULLISH':
            entry_data = {
                'direction': 'LONG',
                'entry_price': order_block.entry_price,
                'entry_type': f'Order Block Entry (Score: {order_block.score:.1f})',
                'stop_loss': order_block.bottom,
                'take_profit_1': order_block.top + (order_block.top - order_block.bottom),
                'take_profit_2': order_block.top + (order_block.top - order_block.bottom) * 2,
                'risk_reward': '1:2',
                'position_size': '2-3% of account',
                'confidence': 'HIGH (Order Block)',
                'confluence': order_block.confluence_factors
            }
        elif order_block.ob_type == 'BEARISH':
            entry_data = {
                'direction': 'SHORT',
                'entry_price': order_block.entry_price,
                'entry_type': f'Order Block Entry (Score: {order_block.score:.1f})',
                'stop_loss': order_block.top,
                'take_profit_1': order_block.bottom - (order_block.top - order_block.bottom),
                'take_profit_2': order_block.bottom - (order_block.top - order_block.bottom) * 2,
                'risk_reward': '1:2',
                'position_size': '2-3% of account',
                'confidence': 'HIGH (Order Block)',
                'confluence': order_block.confluence_factors
            }

    # CVD based entries (Fallback)
    elif signal_strength >= 1:  # BUY signals
        # Entry strategies based on signal strength
        if signal_strength >= 2:  # STRONG BUY
            entry_data = {
                'direction': 'LONG',
                'entry_price': current_price,  # Market entry
                'entry_type': 'Market Order',
                'stop_loss': current_price - (atr * 2),
                'take_profit_1': current_price + (atr * 3),
                'take_profit_2': current_price + (atr * 5),
                'risk_reward': '1:2.5',
                'position_size': '2-3% of account',
                'confidence': 'HIGH'
            }
        else:  # Regular BUY
            # Wait for pullback entry
            pullback_entry = current_price - (atr * 0.5)
            entry_data = {
                'direction': 'LONG',
                'entry_price': pullback_entry,
                'entry_type': 'Limit Order (Pullback)',
                'stop_loss': pullback_entry - (atr * 1.5),
                'take_profit_1': pullback_entry + (atr * 2),
                'take_profit_2': pullback_entry + (atr * 3.5),
                'risk_reward': '1:2',
                'position_size': '1-2% of account',
                'confidence': 'MEDIUM'
            }

    elif signal_strength <= -1:  # SELL signals
        if signal_strength <= -2:  # STRONG SELL
            entry_data = {
                'direction': 'SHORT',
                'entry_price': current_price,  # Market entry
                'entry_type': 'Market Order',
                'stop_loss': current_price + (atr * 2),
                'take_profit_1': current_price - (atr * 3),
                'take_profit_2': current_price - (atr * 5),
                'risk_reward': '1:2.5',
                'position_size': '2-3% of account',
                'confidence': 'HIGH'
            }
        else:  # Regular SELL
            # Wait for bounce entry
            bounce_entry = current_price + (atr * 0.5)
            entry_data = {
                'direction': 'SHORT',
                'entry_price': bounce_entry,
                'entry_type': 'Limit Order (Bounce)',
                'stop_loss': bounce_entry + (atr * 1.5),
                'take_profit_1': bounce_entry - (atr * 2),
                'take_profit_2': bounce_entry - (atr * 3.5),
                'risk_reward': '1:2',
                'position_size': '1-2% of account',
                'confidence': 'MEDIUM'
            }

    else:  # HOLD
        entry_data = {
            'direction': 'HOLD',
            'entry_price': None,
            'entry_type': 'Wait for Setup',
            'stop_loss': None,
            'take_profit_1': None,
            'take_profit_2': None,
            'risk_reward': 'N/A',
            'position_size': '0%',
            'confidence': 'WAIT'
        }

    # Add key levels
    entry_data.update({
        'support_level': support,
        'resistance_level': resistance,
        'atr': atr,
        'volatility': 'HIGH' if atr > current_price * 0.03 else 'MEDIUM' if atr > current_price * 0.015 else 'LOW'
    })

    return entry_data

def display_trading_signals(cvd_analysis, current_price, candles, order_blocks=None):
    """Display trading signals and recommendations with Order Block integration."""
    trend = cvd_analysis['trend']
    divergence = cvd_analysis['divergence']
    stats = cvd_analysis['stats']

    # Calculate signal strength
    signal_strength = 0
    reasons = []
    ob_signal = None
    best_ob = None

    # Order Block signals (Primary - highest priority)
    if order_blocks:
        # Find the closest and highest quality Order Block
        closest_ob = None
        closest_distance = float('inf')

        for ob in order_blocks:
            # Check distance to Order Block
            ob_distance = abs(current_price - ob.entry_price) / current_price

            # Prioritize by quality score and proximity
            quality_score = ob.score * (1 / (ob_distance + 0.001))  # Avoid division by zero

            if ob_distance < 0.05:  # Within 5% of Order Block (more lenient)
                if closest_ob is None or quality_score > closest_ob['quality']:
                    closest_ob = {
                        'ob': ob,
                        'distance': ob_distance,
                        'quality': quality_score
                    }

        # Generate signal from best Order Block
        if closest_ob:
            ob = closest_ob['ob']
            distance = closest_ob['distance']

            if ob.ob_type.upper() == 'BULLISH':
                ob_signal = 'buy'
                best_ob = ob
                # Signal strength based on proximity and quality
                if distance < 0.01:  # Very close (within 1%)
                    signal_strength += 3
                elif distance < 0.02:  # Close (within 2%)
                    signal_strength += 2
                else:  # Moderate distance (within 5%)
                    signal_strength += 1
                reasons.append(f"🎯 BULLISH ORDER BLOCK (Score: {ob.score:.1f}, Distance: {distance:.1%}) - {', '.join(ob.confluence_factors) if ob.confluence_factors else 'Strong Zone'}")

            elif ob.ob_type.upper() == 'BEARISH':
                ob_signal = 'sell'
                best_ob = ob
                # Signal strength based on proximity and quality
                if distance < 0.01:  # Very close (within 1%)
                    signal_strength -= 3
                elif distance < 0.02:  # Close (within 2%)
                    signal_strength -= 2
                else:  # Moderate distance (within 5%)
                    signal_strength -= 1
                reasons.append(f"🎯 BEARISH ORDER BLOCK (Score: {ob.score:.1f}, Distance: {distance:.1%}) - {', '.join(ob.confluence_factors) if ob.confluence_factors else 'Strong Zone'}")

        # If no close Order Blocks, mention the nearest one
        if not closest_ob and order_blocks:
            nearest_ob = min(order_blocks, key=lambda x: abs(current_price - x.entry_price) / current_price)
            nearest_distance = abs(current_price - nearest_ob.entry_price) / current_price
            reasons.append(f"📍 Nearest Order Block: {nearest_ob.ob_type} at {nearest_distance:.1%} distance (Score: {nearest_ob.score:.1f})")

    # CVD signals (Secondary)
    if trend['signal'] == 'buy' and trend['strength'] > 0.3:
        signal_strength += 1 if ob_signal == 'buy' else 2
        reasons.append(f"✅ CVD trend is BULLISH (strength: {trend['strength']:.2f})")
    elif trend['signal'] == 'sell' and trend['strength'] > 0.3:
        signal_strength -= 1 if ob_signal == 'sell' else 2
        reasons.append(f"❌ CVD trend is BEARISH (strength: {trend['strength']:.2f})")
    else:
        reasons.append(f"⚪ CVD trend is NEUTRAL (strength: {trend['strength']:.2f})")

    # Divergence signals
    if divergence['bullish_divergence']:
        signal_strength += 1
        reasons.append("✅ BULLISH DIVERGENCE detected")
    elif divergence['bearish_divergence']:
        signal_strength -= 1
        reasons.append("❌ BEARISH DIVERGENCE detected")

    # Volume pressure signals
    if stats['positive_delta_pct'] > 60:
        signal_strength += 1
        reasons.append(f"✅ Strong buying pressure ({stats['positive_delta_pct']:.1f}%)")
    elif stats['negative_delta_pct'] > 60:
        signal_strength -= 1
        reasons.append(f"❌ Strong selling pressure ({stats['negative_delta_pct']:.1f}%)")

    # Price action fallback signals (when CVD and Order Blocks are weak)
    if abs(signal_strength) < 2:  # Only if we don't have strong signals already
        # Calculate recent price momentum
        if len(candles) >= 10:
            recent_candles = candles[-10:]
            price_change = (recent_candles[-1].close - recent_candles[0].close) / recent_candles[0].close

            # Strong momentum signals
            if price_change > 0.02:  # 2% upward momentum
                signal_strength += 1
                reasons.append(f"📈 Strong upward momentum ({price_change:.1%} in 10 periods)")
            elif price_change < -0.02:  # 2% downward momentum
                signal_strength -= 1
                reasons.append(f"📉 Strong downward momentum ({price_change:.1%} in 10 periods)")

            # Volatility-based signals
            recent_highs = [c.high for c in recent_candles]
            recent_lows = [c.low for c in recent_candles]
            volatility = (max(recent_highs) - min(recent_lows)) / current_price

            if volatility > 0.05:  # High volatility (>5%)
                # Check if we're near recent highs or lows for breakout signals
                near_high = (current_price - max(recent_highs)) / current_price > -0.01  # Within 1% of recent high
                near_low = (min(recent_lows) - current_price) / current_price > -0.01   # Within 1% of recent low

                if near_high and price_change > 0:
                    signal_strength += 1
                    reasons.append("🚀 Breakout above recent highs detected")
                elif near_low and price_change < 0:
                    signal_strength -= 1
                    reasons.append("💥 Breakdown below recent lows detected")

    # Determine recommendation
    if signal_strength >= 2:
        recommendation = "STRONG BUY"
        color = "🟢"
        css_class = "bullish"
    elif signal_strength == 1:
        recommendation = "BUY"
        color = "🟢"
        css_class = "bullish"
    elif signal_strength == -1:
        recommendation = "SELL"
        color = "🔴"
        css_class = "bearish"
    elif signal_strength <= -2:
        recommendation = "STRONG SELL"
        color = "🔴"
        css_class = "bearish"
    else:
        recommendation = "HOLD"
        color = "🟡"
        css_class = "neutral"

    # Calculate entry levels with Order Block integration
    entry_data = calculate_entry_levels(candles, cvd_analysis, current_price, signal_strength, best_ob)

    # Display recommendation
    st.markdown(f"""
    <div class="metric-card">
        <h2>{color} Trading Recommendation: <span class="{css_class}">{recommendation}</span></h2>
        <p><strong>Signal Strength:</strong> {signal_strength}/3</p>
        <p><strong>Current Price:</strong> ${current_price:,.2f}</p>
        <p><strong>Confidence:</strong> {entry_data.get('confidence', 'WAIT')}</p>
    </div>
    """, unsafe_allow_html=True)

    # Display Entry Levels
    if entry_data.get('direction', 'HOLD') != 'HOLD':
        st.subheader(f"🎯 {entry_data.get('direction', 'UNKNOWN')} TRADE SETUP")

        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**📍 Entry Details:**")
            st.write(f"**Direction:** {entry_data.get('direction', 'N/A')}")
            if entry_data.get('entry_price'):
                st.write(f"**Entry Price:** ${entry_data['entry_price']:,.2f}")
            else:
                st.write(f"**Entry Price:** N/A")
            st.write(f"**Entry Type:** {entry_data.get('entry_type', 'N/A')}")
            st.write(f"**Position Size:** {entry_data.get('position_size', 'N/A')}")

        with col2:
            st.markdown("**🛡️ Risk Management:**")
            if entry_data.get('stop_loss'):
                st.write(f"**Stop Loss:** ${entry_data['stop_loss']:,.2f}")
            else:
                st.write(f"**Stop Loss:** N/A")
            if entry_data.get('take_profit_1'):
                st.write(f"**Take Profit 1:** ${entry_data['take_profit_1']:,.2f}")
            else:
                st.write(f"**Take Profit 1:** N/A")
            if entry_data.get('take_profit_2'):
                st.write(f"**Take Profit 2:** ${entry_data['take_profit_2']:,.2f}")
            else:
                st.write(f"**Take Profit 2:** N/A")
            st.write(f"**Risk:Reward:** {entry_data.get('risk_reward', 'N/A')}")

        # Key levels
        st.markdown("**📊 Key Levels:**")
        col3, col4, col5 = st.columns(3)
        with col3:
            st.metric("Support", f"${entry_data['support_level']:,.2f}")
        with col4:
            st.metric("Resistance", f"${entry_data['resistance_level']:,.2f}")
        with col5:
            st.metric("ATR", f"${entry_data['atr']:,.2f}")

        # Trade execution steps
        st.markdown("**🚀 Execution Steps:**")
        if entry_data['entry_type'] == 'Market Order':
            st.success("✅ **IMMEDIATE ACTION:** Enter market order now")
            st.write("1. Place market buy/sell order immediately")
            st.write("2. Set stop loss immediately after entry")
            st.write("3. Set take profit levels")
            st.write("4. Monitor position closely")
        else:
            st.info("⏳ **WAIT FOR SETUP:** Place limit order and wait")
            st.write("1. Place limit order at entry price")
            st.write("2. Wait for price to reach entry level")
            st.write("3. Once filled, set stop loss and take profits")
            st.write("4. Cancel order if setup invalidates")

    else:
        st.subheader("⏸️ NO TRADE SETUP")
        st.warning("**Wait for better signals before entering any position**")
        st.write("**Key Levels to Watch:**")
        st.write(f"• **Support:** ${entry_data['support_level']:,.2f}")
        st.write(f"• **Resistance:** ${entry_data['resistance_level']:,.2f}")
        st.write("• **Wait for:** Signal strength > 0.3 or clear breakout")

    # Display reasons
    st.subheader("📊 Analysis Details")
    for reason in reasons:
        st.write(reason)

    return recommendation, signal_strength, entry_data

def main():
    """Main Streamlit application."""

    # Header
    st.markdown('<h1 class="main-header">🌟 Northern Lights Trading Engine</h1>', unsafe_allow_html=True)
    st.markdown("**Advanced Order Block Trading with Real-Time Market Analysis**")

    # Create tabs
    tab1, tab2, tab3 = st.tabs(["📊 Live Analysis", "🎯 Order Blocks", "📈 Backtesting"])

    with tab1:
        live_analysis_tab()

    with tab2:
        order_blocks_tab()

    with tab3:
        backtesting_tab()


def live_analysis_tab():
    """Live market analysis tab."""
    # Sidebar configuration
    st.sidebar.header("⚙️ Configuration")

    # Market selection
    market_type = st.sidebar.selectbox(
        "Market Type",
        ["Cryptocurrency", "Forex"],
        index=0,
        help="Choose market type for analysis"
    )

    # Data source and symbol selection based on market type
    if market_type == "Cryptocurrency":
        source = "binance"
        st.sidebar.info("🟡 **Data Source**: Binance (Free)")
        symbol_options = ["BTCUSDT", "ETHUSDT", "ADAUSDT", "SOLUSDT", "DOTUSDT", "LINKUSDT", "BNBUSDT", "XRPUSDT", "MATICUSDT", "AVAXUSDT"]
    else:  # Forex
        source = "twelvedata"
        st.sidebar.info("🔵 **Data Source**: TwelveData (Your API)")
        symbol_options = [
            # Major Pairs
            "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CAD", "USD/CHF", "NZD/USD",
            # Cross Pairs
            "EUR/GBP", "EUR/JPY", "GBP/JPY", "EUR/AUD", "GBP/AUD", "AUD/JPY", "EUR/CAD", "GBP/CAD",
            # Exotic Pairs
            "USD/SGD", "USD/HKD", "USD/NOK", "USD/SEK", "USD/DKK", "EUR/NOK", "EUR/SEK", "GBP/NOK",
            # Commodity Currencies
            "AUD/CAD", "AUD/NZD", "CAD/JPY", "NZD/JPY", "NZD/CAD"
        ]

    symbol = st.sidebar.selectbox(
        "Trading Symbol",
        symbol_options,
        index=0,
        help=f"Select {market_type.lower()} pair to analyze"
    )
    
    # Interval selection
    interval_options = ["1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d"]
    interval = st.sidebar.selectbox(
        "Timeframe",
        interval_options,
        index=7,  # Default to 4h
        help="Candle interval for analysis"
    )
    
    # Limit selection
    limit = st.sidebar.slider(
        "Number of Candles",
        min_value=50,
        max_value=500,
        value=100,
        step=10,
        help="Number of candles to analyze"
    )
    
    # Auto-refresh
    auto_refresh = st.sidebar.checkbox("Auto Refresh (30s)", value=False)
    
    if auto_refresh:
        # Auto refresh every 30 seconds
        time.sleep(30)
        st.rerun()
    
    # Manual refresh button
    if st.sidebar.button("🔄 Refresh Data", type="primary"):
        st.cache_data.clear()
        st.rerun()
    
    # Load data
    data_source_name = "Binance" if source == "binance" else "TwelveData"
    with st.spinner(f"Loading {symbol} data from {data_source_name}..."):
        candles, error = load_market_data(source, symbol, interval, limit)
    
    if error:
        st.error(f"❌ Error loading data: {error}")
        st.stop()
    
    if not candles:
        st.error("❌ No data received")
        st.stop()
    
    # Perform CVD analysis
    with st.spinner("Analyzing market data..."):
        cvd_analysis = analyze_cvd(candles)
    
    # Display key metrics
    col1, col2, col3, col4 = st.columns(4)
    
    current_price = candles[-1].close
    price_change = candles[-1].change_percent
    latest_cvd = cvd_analysis['stats']['latest_cvd']
    trend_direction = cvd_analysis['trend']['trend']
    
    with col1:
        st.metric(
            "Current Price",
            f"${current_price:,.2f}",
            f"{price_change:+.2f}%"
        )
    
    with col2:
        st.metric(
            "Latest CVD",
            f"{latest_cvd:,.0f}",
            help="Cumulative Volume Delta"
        )
    
    with col3:
        trend_color = "🟢" if trend_direction == "bullish" else "🔴" if trend_direction == "bearish" else "🟡"
        st.metric(
            "CVD Trend",
            f"{trend_color} {trend_direction.upper()}",
            f"Strength: {cvd_analysis['trend']['strength']:.2f}"
        )
    
    with col4:
        st.metric(
            "Data Points",
            f"{len(candles)} candles",
            f"{interval} timeframe"
        )
    
    # Display trading signals with Order Block integration
    st.header("🎯 Trading Signals")

    # Get Order Blocks for signal generation
    try:
        # Create config for Order Block analysis
        config = TradingConfig.load_from_toml('config/config.toml')
        config.symbol = symbol
        config.interval = interval

        analyzer = OrderBlockAnalyzer(config)
        order_blocks = analyzer.detect_order_blocks(candles)
        recommendation, signal_strength, entry_data = display_trading_signals(cvd_analysis, current_price, candles, order_blocks)
    except Exception as e:
        st.warning(f"⚠️ Order Block integration failed: {e}")
        recommendation, signal_strength, entry_data = display_trading_signals(cvd_analysis, current_price, candles)
    
    # Display charts
    st.header("📈 Market Analysis")
    fig = create_price_chart(candles, cvd_analysis)
    st.plotly_chart(fig, use_container_width=True)
    
    # CVD Statistics
    st.header("📊 CVD Statistics")
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Volume Analysis")
        stats = cvd_analysis['stats']
        
        # Create pie chart for volume distribution
        fig_pie = px.pie(
            values=[stats['positive_deltas'], stats['negative_deltas'], stats['neutral_deltas']],
            names=['Positive Deltas', 'Negative Deltas', 'Neutral Deltas'],
            title="Volume Delta Distribution",
            color_discrete_map={
                'Positive Deltas': '#00ff00',
                'Negative Deltas': '#ff0000',
                'Neutral Deltas': '#808080'
            }
        )
        st.plotly_chart(fig_pie, use_container_width=True)
    
    with col2:
        st.subheader("Key Metrics")
        st.write(f"**CVD Range:** {stats['min_cvd']:,.0f} to {stats['max_cvd']:,.0f}")
        st.write(f"**Mean CVD:** {stats['mean_cvd']:,.0f}")
        st.write(f"**CVD Std Dev:** {stats['std_cvd']:,.0f}")
        st.write(f"**Total Volume:** {stats['total_volume']:,.0f}")
        st.write(f"**Positive Deltas:** {stats['positive_delta_pct']:.1f}%")
        st.write(f"**Negative Deltas:** {stats['negative_delta_pct']:.1f}%")
    
    # Divergence Analysis
    st.header("🔄 Divergence Analysis")
    div = cvd_analysis['divergence']
    
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**Bullish Divergence:** {'✅ YES' if div['bullish_divergence'] else '❌ NO'}")
        st.write(f"**Bearish Divergence:** {'✅ YES' if div['bearish_divergence'] else '❌ NO'}")
    
    with col2:
        st.write(f"**Price-CVD Correlation:** {div['correlation']:.3f}")
        st.write(f"**Divergence Strength:** {div['strength']:.3f}")
    
    # Risk Management
    st.header("⚠️ Risk Management")
    st.warning("""
    **Important Trading Notes:**
    - Always use stop losses (recommended: 2-3% below entry)
    - Never risk more than 2% of your account per trade
    - Wait for confirmation on multiple timeframes
    - This is analysis, not financial advice
    - Consider market conditions and news events
    """)
    
    # Footer
    st.markdown("---")
    st.markdown(f"**Last Updated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    st.markdown("**Northern Lights Trading Engine** - Advanced Algorithmic Trading Analysis")


def order_blocks_tab():
    """Order Block analysis tab with multi-pair support."""
    st.header("🎯 Multi-Pair Order Block Analysis")

    # Analysis mode selection
    analysis_mode = st.radio(
        "Analysis Mode",
        ["🔍 Single Pair Analysis", "📊 Multi-Pair Scanner"],
        horizontal=True,
        help="Choose between analyzing one pair or scanning multiple pairs simultaneously"
    )

    if analysis_mode == "🔍 Single Pair Analysis":
        single_pair_analysis()
    else:
        multi_pair_scanner()


def single_pair_analysis():
    """Single pair Order Block analysis (original functionality)."""
    st.subheader("🔍 Single Pair Analysis")

    # Configuration
    col1, col2, col3 = st.columns(3)

    with col1:
        # Market selection
        market_type = st.selectbox(
            "Market Type",
            ["Cryptocurrency", "Forex"],
            key="single_ob_market"
        )

    with col2:
        # Symbol selection based on market type
        if market_type == "Cryptocurrency":
            symbol_options = [
                # Major Cryptos
                "BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT",
                # DeFi & Layer 1
                "DOTUSDT", "LINKUSDT", "AVAXUSDT", "MATICUSDT", "ATOMUSDT", "NEARUSDT",
                # Popular Alts
                "DOGEUSDT", "SHIBUSDT", "LTCUSDT", "BCHUSDT", "ETCUSDT", "FILUSDT"
            ]
            st.info("🟡 **Source**: Binance")
        else:
            symbol_options = [
                # Major Pairs
                "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CAD", "USD/CHF", "NZD/USD",
                # Cross Pairs
                "EUR/GBP", "EUR/JPY", "GBP/JPY", "EUR/AUD", "GBP/AUD", "AUD/JPY",
                # Popular Exotics
                "USD/SGD", "USD/NOK", "USD/SEK", "EUR/NOK", "GBP/NOK"
            ]
            st.info("🔵 **Source**: TwelveData")

        symbol = st.selectbox("Symbol", symbol_options, key="single_ob_symbol")

    with col3:
        interval_options = [
            "1m", "3m", "5m", "15m", "30m",  # Scalping timeframes
            "1h", "2h", "4h", "6h", "8h", "12h",  # Intraday timeframes
            "1d", "3d", "1w", "1M"  # Swing/Position timeframes
        ]
        interval = st.selectbox("Timeframe", interval_options, index=7, key="ob_interval",
                               help="Select timeframe for Order Block analysis")

    # Historical Order Block section
    st.subheader("📚 Historical Order Block Analysis")
    col1, col2 = st.columns(2)

    with col1:
        if st.button("📊 Load Historical Order Blocks", type="secondary"):
            with st.spinner(f"Loading historical Order Blocks for {symbol}..."):
                try:
                    # Load more historical data for Order Block analysis
                    config = TradingConfig.load_from_toml('config/config.toml')
                    config.symbol = symbol
                    config.interval = interval

                    # Get extended historical data
                    reader = DualSourceReader(config)
                    historical_candles = asyncio.run(reader.read_data_smart(symbol))

                    if len(historical_candles) > 100:
                        # Analyze historical Order Blocks
                        analyzer = OrderBlockAnalyzer(config)
                        historical_obs = analyzer.detect_order_blocks(historical_candles)

                        if historical_obs:
                            st.success(f"✅ Found {len(historical_obs)} historical Order Blocks")

                            # Show historical performance
                            st.subheader("🎯 Historical Order Block Performance")

                            # Calculate hit rate for historical OBs
                            hit_count = 0
                            total_obs = len(historical_obs)

                            for ob in historical_obs:
                                # Find candles after the Order Block
                                ob_time = ob.timestamp
                                ob_index = None

                                for i, candle in enumerate(historical_candles):
                                    if candle.timestamp == ob_time:
                                        ob_index = i
                                        break

                                if ob_index and ob_index < len(historical_candles) - 10:
                                    # Check if price hit the Order Block in next 10 candles
                                    future_candles = historical_candles[ob_index+1:ob_index+11]

                                    if ob.ob_type == 'BULLISH':
                                        # Check if price came back to demand zone
                                        for candle in future_candles:
                                            if candle.low <= ob.entry_price:
                                                hit_count += 1
                                                break
                                    else:  # BEARISH
                                        # Check if price came back to supply zone
                                        for candle in future_candles:
                                            if candle.high >= ob.entry_price:
                                                hit_count += 1
                                                break

                            hit_rate = (hit_count / total_obs) * 100 if total_obs > 0 else 0

                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Total Historical OBs", total_obs)
                            with col2:
                                st.metric("Hit Rate", f"{hit_rate:.1f}%")
                            with col3:
                                st.metric("Successful Hits", hit_count)

                            # Show top 5 historical Order Blocks
                            st.subheader("🏆 Top Historical Order Blocks")
                            for i, ob in enumerate(historical_obs[:5], 1):
                                with st.expander(f"Historical OB #{i} - {ob.ob_type} (Score: {ob.score:.1f})"):
                                    col1, col2 = st.columns(2)
                                    with col1:
                                        st.write(f"**Zone:** ${ob.bottom:.4f} - ${ob.top:.4f}")
                                        st.write(f"**Entry:** ${ob.entry_price:.4f}")
                                        st.write(f"**Time:** {ob.timestamp}")
                                    with col2:
                                        st.write(f"**Score:** {ob.score:.2f}")
                                        st.write(f"**Confluence:** {', '.join(ob.confluence_factors) if ob.confluence_factors else 'None'}")
                        else:
                            st.warning("⚠️ No historical Order Blocks found")
                    else:
                        st.warning("⚠️ Insufficient historical data")

                except Exception as e:
                    st.error(f"❌ Error loading historical data: {e}")

    with col2:
        st.info("""
        **📚 Historical Analysis Benefits:**
        - See past Order Block performance
        - Understand hit rates and success patterns
        - Learn from historical market structure
        - Validate Order Block effectiveness
        """)

    st.divider()

    # Current Order Block Analysis
    st.subheader("🔍 Live Order Block Analysis")

    col1, col2 = st.columns([3, 1])
    with col1:
        analyze_live_obs = st.button("🔍 Analyze Live Order Blocks", type="primary")

    with col2:
        auto_refresh = st.checkbox("🔄 Auto-refresh (30s)", value=False)

    # Auto-refresh logic
    if auto_refresh:
        import time
        time.sleep(30)
        st.rerun()

    if analyze_live_obs:
        with st.spinner(f"Detecting Order Blocks for {symbol}..."):
            try:
                # Load configuration and run dual source analysis
                config = TradingConfig.load_from_toml('config/config.toml')
                config.symbol = symbol
                config.interval = interval

                # Run Order Block analysis using dual source
                async def analyze_symbol_async():
                    reader = DualSourceReader(config)
                    candles = await reader.read_data_smart(symbol)
                    analyzer = OrderBlockAnalyzer(config)
                    order_blocks = analyzer.detect_order_blocks(candles)
                    return {
                        'active_order_blocks': order_blocks,
                        'current_price': candles[-1].close if candles else 0,
                        'source': reader.get_optimal_source(symbol)
                    }

                analysis_result = asyncio.run(analyze_symbol_async())

                # Display analysis results
                if analysis_result and analysis_result.get('active_order_blocks'):
                    order_blocks = analysis_result['active_order_blocks']
                    current_price = analysis_result['current_price']
                    data_source = analysis_result['source']

                    st.success(f"✅ Found {len(order_blocks)} active Order Blocks")
                    st.info(f"📊 **Current Price**: ${current_price:,.2f} | **Data Source**: {data_source.upper()}")

                    # Display Order Blocks with status
                    for i, ob in enumerate(order_blocks[:10], 1):
                        ob_type_emoji = "🟢" if ob.ob_type.lower() == "bullish" else "🔴"

                        # Status emoji and color
                        status_info = ""
                        if hasattr(ob, 'status'):
                            if ob.status == "ACTIVE":
                                status_info = "✅ ACTIVE"
                            elif ob.status == "DISRESPECTED":
                                status_info = "❌ DISRESPECTED"
                            elif ob.status == "PARTIALLY_FILLED":
                                status_info = "⚡ PARTIALLY FILLED"
                        else:
                            status_info = "✅ ACTIVE"  # Default for older Order Blocks

                        with st.expander(f"{ob_type_emoji} Order Block #{i} - {ob.ob_type.upper()} ({ob.strength}) | {status_info}"):
                            col1, col2, col3 = st.columns(3)

                            with col1:
                                # Enhanced score display with color coding
                                score_color = "🌟" if ob.score >= 8.0 else "⭐" if ob.score >= 5.0 else "✨"
                                st.metric("Confluence Score", f"{score_color} {ob.score:.2f}")
                                st.write(f"**Type:** {ob.ob_type.upper()}")

                                # Enhanced strength classification
                                if ob.score >= 8.0:
                                    st.success(f"**Strength:** HIGH CONFLUENCE")
                                elif ob.score >= 5.0:
                                    st.info(f"**Strength:** MEDIUM CONFLUENCE")
                                else:
                                    st.warning(f"**Strength:** {ob.strength}")

                            with col2:
                                st.metric("Zone Top", f"${ob.top:,.5f}")
                                st.metric("Zone Bottom", f"${ob.bottom:,.5f}")
                                st.write(f"**Entry:** ${ob.entry_price:,.5f}")

                                # Display trading levels (use pre-calculated values if available)
                                st.write("---")
                                st.write("**🎯 TRADING SETUP:**")
                                st.success(f"**Entry:** ${ob.entry_price:,.5f}")

                                if hasattr(ob, 'stop_loss') and ob.stop_loss:
                                    st.error(f"**Stop Loss:** ${ob.stop_loss:,.5f} (-3 pips)")
                                    st.info(f"**TP1 (1:2):** ${ob.take_profit_1:,.5f}")
                                    st.info(f"**TP2 (1:3):** ${ob.take_profit_2:,.5f}")
                                    st.info(f"**TP3 (1:4):** ${ob.take_profit_3:,.5f}")
                                    st.write(f"**Risk:** {ob.risk_pips:.1f} pips")
                                else:
                                    # Fallback calculation if not pre-calculated
                                    pip_value = 0.01 if 'JPY' in symbol else 0.0001

                                    if ob.ob_type.upper() == 'BULLISH':
                                        stop_loss = ob.bottom - (3 * pip_value)
                                        risk = ob.entry_price - stop_loss
                                        tp1 = ob.entry_price + (risk * 2)
                                        tp2 = ob.entry_price + (risk * 3)
                                        tp3 = ob.entry_price + (risk * 4)
                                    else:  # BEARISH
                                        stop_loss = ob.top + (3 * pip_value)
                                        risk = stop_loss - ob.entry_price
                                        tp1 = ob.entry_price - (risk * 2)
                                        tp2 = ob.entry_price - (risk * 3)
                                        tp3 = ob.entry_price - (risk * 4)

                                    risk_pips = risk / pip_value

                                    st.error(f"**Stop Loss:** ${stop_loss:,.5f} (-3 pips)")
                                    st.info(f"**TP1 (1:2):** ${tp1:,.5f}")
                                    st.info(f"**TP2 (1:3):** ${tp2:,.5f}")
                                    st.info(f"**TP3 (1:4):** ${tp3:,.5f}")
                                    st.write(f"**Risk:** {risk_pips:.1f} pips")

                                # Zone quality assessment
                                zone_height = ob.top - ob.bottom
                                zone_percent = (zone_height / current_price) * 100
                                if zone_percent >= 0.3:
                                    st.success(f"**Zone Quality:** {zone_percent:.3f}% ✅")
                                elif zone_percent >= 0.1:
                                    st.info(f"**Zone Quality:** {zone_percent:.3f}% ⚠️")
                                else:
                                    st.error(f"**Zone Quality:** {zone_percent:.3f}% ❌")

                            with col3:
                                st.write(f"**Time:** {ob.timestamp}")
                                st.write(f"**Zone Height:** ${zone_height:,.5f}")

                                # Order Block Status Information
                                if hasattr(ob, 'status'):
                                    if ob.status == "ACTIVE":
                                        st.success("**Status:** ✅ ACTIVE")
                                    elif ob.status == "DISRESPECTED":
                                        st.error("**Status:** ❌ DISRESPECTED")
                                        if hasattr(ob, 'disrespect_time') and ob.disrespect_time:
                                            st.write(f"**Disrespected:** {ob.disrespect_time}")
                                            st.write(f"**Break Price:** ${ob.disrespect_price:,.5f}")
                                    elif ob.status == "PARTIALLY_FILLED":
                                        st.warning("**Status:** ⚡ PARTIALLY FILLED")
                                else:
                                    st.success("**Status:** ✅ ACTIVE")

                                # Enhanced confluence factors display
                                if hasattr(ob, 'confluence_factors') and ob.confluence_factors:
                                    st.write("**🎯 Confluence Factors:**")
                                    for factor in ob.confluence_factors:
                                        if "BOS" in factor:
                                            st.write(f"🏗️ {factor}")
                                        elif "Liquidity" in factor:
                                            st.write(f"💧 {factor}")
                                        elif "Session" in factor:
                                            st.write(f"🕐 {factor}")
                                        elif "Volume" in factor:
                                            st.write(f"📊 {factor}")
                                        elif "Round" in factor:
                                            st.write(f"🎯 {factor}")
                                        elif "Retest" in factor:
                                            st.write(f"🔄 {factor}")
                                        else:
                                            st.write(f"• {factor}")
                                else:
                                    st.write("**Confluence:** Basic factors only")

                    # Enhanced market analysis summary
                    st.subheader("📊 Enhanced Market Analysis Summary")

                    # Calculate enhanced statistics
                    if order_blocks:
                        avg_score = sum(ob.score for ob in order_blocks) / len(order_blocks)
                        high_confluence = len([ob for ob in order_blocks if ob.score >= 8.0])
                        medium_confluence = len([ob for ob in order_blocks if 5.0 <= ob.score < 8.0])
                        bullish_obs = sum(1 for ob in order_blocks if ob.ob_type == "bullish")
                        bearish_obs = len(order_blocks) - bullish_obs

                    col1, col2, col3, col4 = st.columns(4)

                    with col1:
                        st.metric("Current Price", f"${current_price:,.5f}")
                        st.metric("Active OBs", len(order_blocks))
                    with col2:
                        if order_blocks:
                            st.metric("Average Confluence", f"⭐ {avg_score:.2f}")
                            max_score = max(ob.score for ob in order_blocks)
                            st.metric("Highest Score", f"🌟 {max_score:.2f}")
                    with col3:
                        st.metric("Bullish OBs", f"🟢 {bullish_obs}")
                        st.metric("Bearish OBs", f"🔴 {bearish_obs}")
                    with col4:
                        if order_blocks:
                            st.metric("🌟 High Quality", f"{high_confluence} setups")
                            st.metric("⭐ Medium Quality", f"{medium_confluence} setups")

                else:
                    st.warning("⚠️ No active Order Blocks found")
                    st.info("Order Blocks form after strong impulse moves. Wait for market volatility.")

            except Exception as e:
                st.error(f"❌ Error analyzing Order Blocks: {e}")


def backtesting_tab():
    """Backtesting analysis tab with live data."""
    st.header("📈 Strategy Backtesting")

    # Backtesting configuration
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        # Market selection
        market_type = st.selectbox(
            "Market Type",
            ["Cryptocurrency", "Forex"],
            key="bt_market"
        )

    with col2:
        # Symbol selection based on market type
        if market_type == "Cryptocurrency":
            symbol_options = [
                # Major Cryptos
                "BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT",
                # Popular Alts
                "DOTUSDT", "LINKUSDT", "AVAXUSDT", "MATICUSDT", "DOGEUSDT", "LTCUSDT"
            ]
            st.info("🟡 **Source**: Binance")
        else:
            symbol_options = [
                # Major Pairs
                "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CAD", "USD/CHF", "NZD/USD",
                # Cross Pairs
                "EUR/GBP", "EUR/JPY", "GBP/JPY", "EUR/AUD", "AUD/JPY"
            ]
            st.info("🔵 **Source**: TwelveData")

        symbol = st.selectbox("Symbol", symbol_options, key="bt_symbol")

    with col3:
        initial_balance = st.number_input("Initial Balance ($)", value=10000, min_value=1000, step=1000)

    with col4:
        risk_percent = st.slider("Risk per Trade (%)", min_value=0.5, max_value=5.0, value=2.0, step=0.5)

    # Additional configuration
    col1, col2, col3 = st.columns(3)
    with col1:
        interval_options = [
            "5m", "15m", "30m",  # Short-term
            "1h", "2h", "4h", "6h", "12h",  # Intraday
            "1d", "1w"  # Swing/Position
        ]
        interval = st.selectbox("Timeframe", interval_options, index=5, key="bt_interval",
                               help="Select timeframe for backtesting")
    with col2:
        lookback_days = st.slider("Lookback Period (Days)", min_value=7, max_value=90, value=30)
    with col3:
        st.info(f"📊 **Live Data**: Using real-time market data")

    if st.button("🚀 Run Backtest", type="primary"):
        with st.spinner(f"Running backtest on live {symbol} data..."):
            try:
                # Load live data for backtesting
                config = TradingConfig.load_from_toml('config/config.toml')
                config.symbol = symbol
                config.interval = interval
                config.limit = min(500, lookback_days * 24 // int(interval.replace('h', '').replace('d', '24')))

                # Create backtesting engine with live data
                engine = BacktestingEngine(config, initial_balance=initial_balance, risk_percent=risk_percent/100)
                results = asyncio.run(engine.run_backtest_with_live_data(symbol))

                if results and results.total_trades > 0:
                    # Display results summary
                    st.success("✅ Backtest completed successfully!")

                    # Key metrics
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("Total Trades", results.total_trades)
                        st.metric("Win Rate", f"{results.win_rate:.1f}%")
                    with col2:
                        st.metric("Total P&L", f"${results.total_pnl:+,.2f}")
                        st.metric("Total Return", f"{results.total_pnl_percent:+.1f}%")
                    with col3:
                        st.metric("Max Drawdown", f"${results.max_drawdown:,.2f}")
                        st.metric("Drawdown %", f"{results.max_drawdown_percent:.1f}%")
                    with col4:
                        st.metric("Profit Factor", f"{results.profit_factor:.2f}")
                        st.metric("Sharpe Ratio", f"{results.sharpe_ratio:.2f}")

                    # Equity curve
                    if results.equity_curve and results.timestamps:
                        st.subheader("📊 Equity Curve")
                        equity_df = pd.DataFrame({
                            'timestamp': results.timestamps,
                            'equity': results.equity_curve[1:]  # Skip initial balance
                        })

                        fig = go.Figure()
                        fig.add_trace(go.Scatter(
                            x=equity_df.index,
                            y=equity_df['equity'],
                            mode='lines',
                            name='Account Equity',
                            line=dict(color='blue', width=2)
                        ))

                        fig.update_layout(
                            title="Account Equity Over Time",
                            xaxis_title="Trade Number",
                            yaxis_title="Account Balance ($)",
                            height=400
                        )

                        st.plotly_chart(fig, use_container_width=True)

                    # Trade details
                    if results.trades:
                        st.subheader("📋 Trade Details")

                        # Convert trades to DataFrame
                        trades_data = []
                        for trade in results.trades:
                            trades_data.append({
                                'Entry Time': trade.entry_time,
                                'Direction': trade.direction,
                                'Entry Price': f"${trade.entry_price:.2f}",
                                'Exit Price': f"${trade.exit_price:.2f}",
                                'P&L': f"${trade.pnl:+.2f}",
                                'P&L %': f"{trade.pnl_percent:+.1f}%",
                                'Exit Reason': trade.exit_reason,
                                'Signal Strength': trade.signal_strength,
                                'OB Score': f"{trade.ob_score:.1f}"
                            })

                        trades_df = pd.DataFrame(trades_data)
                        st.dataframe(trades_df, use_container_width=True)

                else:
                    st.warning("⚠️ No trades generated during backtest period")
                    st.info("Try adjusting the signal parameters or using a different timeframe.")

            except Exception as e:
                st.error(f"❌ Backtest error: {e}")

    # Backtesting information
    st.subheader("ℹ️ Backtesting Information")
    st.info("""
    **Strategy Components:**
    - CVD (Cumulative Volume Delta) trend analysis
    - Order Block detection and validation
    - ATR-based stop losses and take profits
    - Risk management (2% max risk per trade)
    - Signal strength filtering (minimum strength required)

    **Important Notes:**
    - Past performance does not guarantee future results
    - Backtesting assumes perfect execution (no slippage)
    - Real trading involves additional costs and market impact
    - Use backtesting results as guidance, not guarantees
    """)


def multi_pair_scanner():
    """Multi-pair Order Block scanner."""
    st.subheader("📊 Multi-Pair Order Block Scanner")

    # Configuration
    col1, col2, col3 = st.columns(3)

    with col1:
        # Market selection
        market_type = st.selectbox(
            "Market Type",
            ["Cryptocurrency", "Forex", "Mixed"],
            key="multi_ob_market",
            help="Choose market type for multi-pair analysis"
        )

    with col2:
        # Timeframe selection
        interval_options = [
            "1h", "2h", "4h", "6h", "8h", "12h",  # Intraday timeframes
            "1d", "3d", "1w"  # Swing timeframes
        ]
        interval = st.selectbox(
            "Timeframe",
            interval_options,
            index=2,  # Default to 4h
            key="multi_ob_interval",
            help="Select timeframe for multi-pair analysis"
        )

    with col3:
        # Quality filter
        min_score = st.slider(
            "Minimum Score",
            min_value=1.0,
            max_value=10.0,
            value=3.0,
            step=0.5,
            key="multi_min_score",
            help="Filter Order Blocks by minimum confluence score"
        )

    # Pair selection
    st.subheader("🎯 Select Trading Pairs")

    if market_type == "Cryptocurrency":
        default_pairs = [
            "BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT",
            "DOTUSDT", "LINKUSDT", "AVAXUSDT", "MATICUSDT"
        ]
        all_crypto_pairs = [
            "BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT",
            "DOTUSDT", "LINKUSDT", "AVAXUSDT", "MATICUSDT", "ATOMUSDT", "NEARUSDT",
            "DOGEUSDT", "SHIBUSDT", "LTCUSDT", "BCHUSDT", "ETCUSDT", "FILUSDT",
            "UNIUSDT", "AAVEUSDT", "COMPUSDT", "MKRUSDT", "SUSHIUSDT", "CRVUSDT"
        ]
        st.info("🟡 **Data Source**: Binance (Free)")

    elif market_type == "Forex":
        default_pairs = [
            "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CAD", "USD/CHF", "NZD/USD"
        ]
        all_forex_pairs = [
            "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CAD", "USD/CHF", "NZD/USD",
            "EUR/GBP", "EUR/JPY", "GBP/JPY", "EUR/AUD", "GBP/AUD", "AUD/JPY",
            "EUR/CAD", "GBP/CAD", "USD/SGD", "USD/NOK", "USD/SEK", "EUR/NOK"
        ]
        st.info("🔵 **Data Source**: TwelveData (Your API)")

    else:  # Mixed
        default_pairs = [
            "BTCUSDT", "ETHUSDT", "EUR/USD", "GBP/USD", "USD/JPY", "ADAUSDT"
        ]
        all_crypto_pairs = [
            "BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT",
            "DOTUSDT", "LINKUSDT", "AVAXUSDT", "MATICUSDT"
        ]
        all_forex_pairs = [
            "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CAD", "USD/CHF", "NZD/USD"
        ]
        st.info("🔄 **Data Sources**: Binance (Crypto) + TwelveData (Forex)")

    # Pair selection interface
    col1, col2 = st.columns([2, 1])

    with col1:
        if market_type == "Mixed":
            # For mixed mode, combine both lists
            all_pairs = all_crypto_pairs + all_forex_pairs
        elif market_type == "Cryptocurrency":
            all_pairs = all_crypto_pairs
        else:
            all_pairs = all_forex_pairs

        selected_pairs = st.multiselect(
            "Select Trading Pairs",
            options=all_pairs,
            default=default_pairs,
            key="multi_selected_pairs",
            help="Select multiple pairs for simultaneous analysis"
        )

    with col2:
        st.write("**Quick Selection:**")
        st.info("💡 **Tip**: Use Ctrl+Click to select/deselect multiple pairs in the dropdown above")

        # Show current selection count
        if selected_pairs:
            st.success(f"✅ {len(selected_pairs)} pairs selected")
        else:
            st.warning("⚠️ No pairs selected")

    # Analysis controls
    col1, col2, col3 = st.columns(3)

    with col1:
        analyze_multi = st.button("🚀 Analyze All Pairs", type="primary", key="analyze_multi_pairs")

    with col2:
        auto_refresh_multi = st.checkbox("🔄 Auto-refresh (60s)", key="multi_auto_refresh", help="Auto-refresh every 60 seconds")

    with col3:
        show_details = st.checkbox("📋 Show Details", value=True, key="show_details", help="Show detailed Order Block information")

    # Auto-refresh logic
    if auto_refresh_multi:
        import time
        time.sleep(60)
        st.rerun()

    # Multi-pair analysis
    if analyze_multi and selected_pairs:
        analyze_multiple_pairs(selected_pairs, interval, min_score, show_details)
    elif analyze_multi and not selected_pairs:
        st.warning("⚠️ Please select at least one trading pair to analyze")


def analyze_multiple_pairs(selected_pairs, interval, min_score, show_details):
    """Analyze multiple trading pairs for Order Blocks."""
    st.subheader(f"🔍 Analyzing {len(selected_pairs)} Trading Pairs")

    # Progress tracking
    progress_bar = st.progress(0)
    status_text = st.empty()

    # Results storage
    all_results = []
    failed_pairs = []

    # Analyze each pair
    for i, symbol in enumerate(selected_pairs):
        try:
            # Update progress
            progress = (i + 1) / len(selected_pairs)
            progress_bar.progress(progress)
            status_text.text(f"Analyzing {symbol}... ({i+1}/{len(selected_pairs)})")

            # Load configuration
            config = TradingConfig.load_from_toml('config/config.toml')
            config.symbol = symbol
            config.interval = interval

            # Get market data
            reader = DualSourceReader(config)
            candles = asyncio.run(reader.read_data_smart(symbol))

            if not candles or len(candles) < 50:
                failed_pairs.append(f"{symbol} (insufficient data)")
                continue

            # Analyze Order Blocks
            analyzer = OrderBlockAnalyzer(config)
            order_blocks = analyzer.detect_order_blocks(candles)

            # Filter by minimum score
            quality_obs = [ob for ob in order_blocks if ob.score >= min_score]

            # Store results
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

                all_results.append({
                    'symbol': symbol,
                    'current_price': current_price,
                    'total_obs': len(quality_obs),
                    'bullish_obs': bullish_count,
                    'bearish_obs': bearish_count,
                    'avg_score': avg_score,
                    'max_score': max_score,
                    'closest_ob': closest_ob,
                    'closest_distance': closest_distance,
                    'order_blocks': quality_obs,
                    'source': reader.get_optimal_source(symbol)
                })

        except Exception as e:
            failed_pairs.append(f"{symbol} ({str(e)[:50]}...)")
            continue

    # Clear progress indicators
    progress_bar.empty()
    status_text.empty()

    # Display results
    if all_results:
        display_multi_pair_results(all_results, show_details)
    else:
        st.warning("⚠️ No Order Blocks found meeting the criteria")

    # Display failed pairs if any
    if failed_pairs:
        with st.expander(f"⚠️ Failed Analysis ({len(failed_pairs)} pairs)"):
            for failed in failed_pairs:
                st.write(f"• {failed}")


def display_multi_pair_results(results, show_details):
    """Display multi-pair Order Block analysis results."""
    st.success(f"✅ Successfully analyzed {len(results)} pairs with Order Blocks")

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)

    total_obs = sum(r['total_obs'] for r in results)
    total_bullish = sum(r['bullish_obs'] for r in results)
    total_bearish = sum(r['bearish_obs'] for r in results)
    avg_quality = sum(r['avg_score'] for r in results) / len(results)

    with col1:
        st.metric("Total Order Blocks", total_obs)
    with col2:
        st.metric("🟢 Bullish", total_bullish)
    with col3:
        st.metric("🔴 Bearish", total_bearish)
    with col4:
        st.metric("⭐ Avg Quality", f"{avg_quality:.1f}")

    # Sort results by closest distance (most actionable first)
    results.sort(key=lambda x: x['closest_distance'])

    # Display results in tabs
    tab1, tab2 = st.tabs(["📊 Summary View", "📋 Detailed View"])

    with tab1:
        display_summary_view(results)

    with tab2:
        if show_details:
            display_detailed_view(results)
        else:
            st.info("Enable 'Show Details' to see detailed Order Block information")


def display_summary_view(results):
    """Display summary view of multi-pair results."""
    st.subheader("📊 Order Block Summary")

    # Create summary table
    summary_data = []
    for result in results:
        closest_ob = result['closest_ob']

        # Determine signal strength
        if result['closest_distance'] < 0.01:  # Within 1%
            signal_strength = "🔥 VERY STRONG"
        elif result['closest_distance'] < 0.02:  # Within 2%
            signal_strength = "⚡ STRONG"
        elif result['closest_distance'] < 0.05:  # Within 5%
            signal_strength = "✨ MODERATE"
        else:
            signal_strength = "📍 WATCH"

        # Status based on Order Block type and distance
        if result['closest_distance'] < 0.02:
            if closest_ob.ob_type.lower() == 'bullish':
                status = "🟢 BUY SETUP"
            else:
                status = "🔴 SELL SETUP"
        else:
            status = "🟡 MONITOR"

        summary_data.append({
            'Symbol': result['symbol'],
            'Price': f"${result['current_price']:,.4f}",
            'Order Blocks': f"{result['total_obs']} (🟢{result['bullish_obs']} 🔴{result['bearish_obs']})",
            'Best Score': f"⭐ {result['max_score']:.1f}",
            'Closest OB': f"{closest_ob.ob_type.upper()} ({result['closest_distance']:.1%})",
            'OB Zone': f"${closest_ob.bottom:,.4f} - ${closest_ob.top:,.4f}",
            'Entry Price': f"${closest_ob.entry_price:,.4f}",
            'Signal': signal_strength,
            'Status': status,
            'Source': result['source'].upper()
        })

    # Display as dataframe
    import pandas as pd
    df = pd.DataFrame(summary_data)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # Top opportunities
    st.subheader("🎯 Top Trading Opportunities")

    # Filter for strong signals (within 2%)
    strong_signals = [r for r in results if r['closest_distance'] < 0.02]

    if strong_signals:
        for i, result in enumerate(strong_signals[:5], 1):  # Show top 5
            closest_ob = result['closest_ob']

            with st.expander(f"#{i} {result['symbol']} - {closest_ob.ob_type.upper()} Order Block"):
                col1, col2, col3 = st.columns(3)

                with col1:
                    st.metric("Current Price", f"${result['current_price']:,.4f}")
                    st.metric("Entry Price", f"${closest_ob.entry_price:,.4f}")

                with col2:
                    st.metric("Distance", f"{result['closest_distance']:.1%}")
                    st.metric("Score", f"⭐ {closest_ob.score:.1f}")

                with col3:
                    st.metric("🔺 Zone Top", f"${closest_ob.top:,.4f}")
                    st.metric("🔻 Zone Bottom", f"${closest_ob.bottom:,.4f}")

                # Additional row for stop loss and take profit
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Stop Loss", f"${closest_ob.stop_loss:,.4f}")
                with col2:
                    st.metric("Take Profit 1", f"${closest_ob.take_profit_1:,.4f}")
                with col3:
                    st.metric("Take Profit 2", f"${closest_ob.take_profit_2:,.4f}")

                # Trading recommendation
                if closest_ob.ob_type.lower() == 'bullish':
                    st.success(f"🟢 **BUY SETUP**: Enter near ${closest_ob.entry_price:,.4f}")
                else:
                    st.error(f"🔴 **SELL SETUP**: Enter near ${closest_ob.entry_price:,.4f}")

                # Confluence factors
                if hasattr(closest_ob, 'confluence_factors') and closest_ob.confluence_factors:
                    st.write(f"**Confluence**: {', '.join(closest_ob.confluence_factors)}")
    else:
        st.info("📍 No immediate trading opportunities. All Order Blocks are >2% away from current price.")


def display_detailed_view(results):
    """Display detailed view of multi-pair results."""
    st.subheader("📋 Detailed Order Block Analysis")

    for result in results:
        with st.expander(f"📊 {result['symbol']} - {result['total_obs']} Order Blocks"):
            # Pair summary
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric("Current Price", f"${result['current_price']:,.4f}")
            with col2:
                st.metric("Order Blocks", result['total_obs'])
            with col3:
                st.metric("Avg Score", f"⭐ {result['avg_score']:.1f}")
            with col4:
                st.metric("Data Source", result['source'].upper())

            # Order Blocks table
            st.write("**Order Blocks:**")

            ob_data = []
            for i, ob in enumerate(result['order_blocks'][:10], 1):  # Show top 10
                distance = abs(result['current_price'] - ob.entry_price) / result['current_price']

                ob_data.append({
                    '#': i,
                    'Type': f"{'🟢' if ob.ob_type.lower() == 'bullish' else '🔴'} {ob.ob_type.upper()}",
                    'Entry': f"${ob.entry_price:,.4f}",
                    '🔺 Top': f"${ob.top:,.4f}",
                    '🔻 Bottom': f"${ob.bottom:,.4f}",
                    'Zone Range': f"${abs(ob.top - ob.bottom):,.4f}",
                    'Score': f"⭐ {ob.score:.1f}",
                    'Distance': f"{distance:.1%}",
                    'Status': getattr(ob, 'status', 'ACTIVE'),
                    'Time': ob.timestamp.split('T')[0] if 'T' in ob.timestamp else ob.timestamp
                })

            if ob_data:
                import pandas as pd
                ob_df = pd.DataFrame(ob_data)
                st.dataframe(ob_df, use_container_width=True, hide_index=True)
            else:
                st.info("No Order Blocks found for this pair")


if __name__ == "__main__":
    main()
