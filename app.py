"""
Main Streamlit Application - Trading Analytics Dashboard
Run with: streamlit run app.py
"""
import streamlit as st
import shared_state
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time
from datetime import datetime
import sys
from pathlib import Path
from collections import deque

# Add backend to path
sys.path.append(str(Path(__file__).parent))

from backend.websocket_receiver import BinanceWebSocketReceiver
from backend.analytics_engine import AnalyticsEngine
from backend.database import DatabaseHandler

# Create data directory if it doesn't exist
Path("data").mkdir(exist_ok=True)
Path("logs").mkdir(exist_ok=True)

# Page configuration
st.set_page_config(
    page_title="Trading Analytics Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Main title
st.title("📈 Trading Analytics Dashboard")
st.info("🚀 Welcome! Click 'Start' in the sidebar to begin collecting live data")

# Show recent alerts
if st.session_state.get('alerts'):
    with st.expander(f"🔔 Recent Alerts ({len(st.session_state.alerts)})"):
        for alert in st.session_state.alerts[-5:]:
            st.write(f"⚠️ {alert}")


# Initialize session state
if 'running' not in st.session_state:
    st.session_state.running = False
if 'db' not in st.session_state:
    st.session_state.db = None
if 'ws_client' not in st.session_state:
    st.session_state.ws_client = None





# Sidebar configuration
st.sidebar.header("⚙️ Configuration")

# Symbol selection
available_symbols = ['BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'ADAUSDT', 'SOLUSDT']
selected_symbols = st.sidebar.multiselect(
    "Select Trading Pairs",
    available_symbols,
    default=['BTCUSDT', 'ETHUSDT']
)

# Timeframe selection
timeframe = st.sidebar.selectbox(
    "Timeframe",
    ['1s', '1min', '5min'],
    index=1
)

st.sidebar.markdown("---")
st.sidebar.subheader("📡 Data Collection")

# Start/Stop buttons
col1, col2 = st.sidebar.columns(2)

if col1.button("▶️ Start", disabled=st.session_state.running):
    st.sidebar.success("Starting data collection...")
    st.session_state.running = True
    st.rerun()

if col2.button("⏹️ Stop", disabled=not st.session_state.running):
    st.sidebar.info("Stopping...")
    st.session_state.running = False
    st.rerun()

# Status
status = "🟢 Running" if st.session_state.running else "🔴 Stopped"
st.sidebar.markdown(f"**Status:** {status}")

# Alert Configuration
st.sidebar.markdown("---")
st.sidebar.subheader("🔔 Alerts")

if 'alerts' not in st.session_state:
    st.session_state.alerts = []

# Alert settings
enable_alerts = st.sidebar.checkbox("Enable Alerts", value=False)
alert_zscore_threshold = 2.0  # Default value

if enable_alerts:
    alert_zscore_threshold = st.sidebar.number_input(
        "Z-Score Threshold", 
        min_value=0.5, 
        max_value=5.0, 
        value=2.0, 
        step=0.1
    )
    
    if st.sidebar.button("Test Alert"):
        st.sidebar.success("🔔 Alert triggered!")

# Data Export
st.sidebar.markdown("---")
st.sidebar.subheader("💾 Data Export")

if st.session_state.running and st.session_state.db:
    if st.sidebar.button("📥 Export to CSV"):
        # Export recent data
        export_df = st.session_state.db.get_recent_ticks(
            selected_symbols[0] if selected_symbols else 'BTCUSDT', 
            minutes=60
        )
        if not export_df.empty:
            csv = export_df.to_csv(index=False)
            st.sidebar.download_button(
                label="Download CSV",
                data=csv,
                file_name=f"trading_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )

# Function to handle incoming ticks
def on_tick_received(tick):
    """Called when new tick arrives from WebSocket"""
    try:
        shared_state.tick_queue.append(tick)
        print(f"📥 Added to queue: {tick['symbol']} (Queue size: {len(shared_state.tick_queue)})")
    except Exception as e:
        print(f"Error storing tick: {e}")

# Start data collection if running
if st.session_state.running:
    print("🟢 Running section executed")
    # Initialize database if not exists
    if st.session_state.db is None:
        st.session_state.db = DatabaseHandler()
    
    # Initialize WebSocket if not exists
    if st.session_state.ws_client is None:
        st.session_state.ws_client = BinanceWebSocketReceiver(
            selected_symbols, 
            on_tick_received
        )
        st.session_state.ws_client.start()
        st.success("✅ Connected to Binance! Data collection started.")
    
# Save accumulated ticks to database
    queue_size = len(shared_state.tick_queue)
    print(f"🔍 Queue size: {queue_size}")
    
    if queue_size >= 10:
        print(f"💾 Saving {min(10, queue_size)} ticks to database...")
        for _ in range(min(10, queue_size)):
            tick = shared_state.tick_queue.popleft()
            print(f"   Saving: {tick['symbol']} @ {tick['price']}")
            st.session_state.db.insert_tick(tick)
    
    # Show live prices
    st.subheader("📊 Live Prices")
    
    price_cols = st.columns(len(selected_symbols))
    for idx, symbol in enumerate(selected_symbols):
        with price_cols[idx]:
            df = st.session_state.db.get_recent_ticks(symbol, minutes=1)
            if not df.empty:
                latest_price = df.iloc[0]['price']
                st.metric(symbol, f"${latest_price:,.2f}", "Live")
            else:
                st.metric(symbol, "Waiting...", "")
    
    # Summary Statistics
    with st.expander("📊 Summary Statistics", expanded=False):
        stats_cols = st.columns(len(selected_symbols))
        for idx, symbol in enumerate(selected_symbols):
            with stats_cols[idx]:
                st.subheader(symbol)
                df = st.session_state.db.get_recent_ticks(symbol, minutes=60)
                if not df.empty:
                    st.metric("Total Ticks", len(df))
                    st.metric("Price Range", f"${df['price'].min():.2f} - ${df['price'].max():.2f}")
                    st.metric("Avg Volume", f"{df['quantity'].mean():.4f}")
                    price_change = ((df.iloc[0]['price'] - df.iloc[-1]['price']) / df.iloc[-1]['price']) * 100
                    st.metric("1h Change", f"{price_change:+.2f}%")

    # Show resampled OHLC data and charts
    st.subheader("📊 Price Charts & Analytics")
    
    # Initialize analytics engine if not exists
    if 'analytics' not in st.session_state:
        st.session_state.analytics = AnalyticsEngine()
    
    # Get and resample data
    tick_df = st.session_state.analytics.get_data(symbols=selected_symbols, hours=1)
    
    resampled_data = {}  # Initialize empty dictionary
    if not tick_df.empty and len(tick_df) > 10:
        resampled_data = st.session_state.analytics.resample_data(tick_df, timeframe=timeframe)
        
        # Display charts for each symbol
        for symbol in selected_symbols:
            if symbol in resampled_data and len(resampled_data[symbol]) > 0:
                ohlc_df = resampled_data[symbol].reset_index()
                
                with st.expander(f"📈 {symbol} - {timeframe} Chart", expanded=True):
                    # Create candlestick chart
                    fig = go.Figure(data=[go.Candlestick(
                        x=ohlc_df['timestamp'],
                        open=ohlc_df['open'],
                        high=ohlc_df['high'],
                        low=ohlc_df['low'],
                        close=ohlc_df['close'],
                        name=symbol
                    )])
                    
                    fig.update_layout(
                        title=f"{symbol} {timeframe} Candlestick Chart",
                        xaxis_title="Time",
                        yaxis_title="Price (USD)",
                        height=400,
                        hovermode='x unified'
                    )
                    
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # Show data table
                    with st.expander("📋 View Data Table"):
                        st.dataframe(ohlc_df.tail(20), use_container_width=True)
                        st.caption(f"Total bars: {len(ohlc_df)}")
    else:
        st.info("⏳ Collecting data... Wait about 1 minute for charts to appear.")

    # Pairs Trading Analytics
    st.subheader("🔗 Pairs Trading Analytics")
    
    if len(selected_symbols) >= 2:
        # Select pair
        col1, col2 = st.columns(2)
        with col1:
            symbol1 = st.selectbox("Asset 1", selected_symbols, index=0, key="pair_symbol1")
        with col2:
            symbol2 = st.selectbox("Asset 2", selected_symbols, index=1, key="pair_symbol2")
        
        if symbol1 != symbol2:
            # Get pairs analytics
            pairs_data = st.session_state.analytics.get_pairs_analytics(
                symbol1, symbol2, 
                timeframe=timeframe,
                window=20
            )
            
            if pairs_data and len(pairs_data['data']['timestamp']) > 20:
                # Display key metrics
                metrics_cols = st.columns(4)
                with metrics_cols[0]:
                    st.metric("Hedge Ratio", f"{pairs_data['hedge_ratio']:.4f}")
                with metrics_cols[1]:
                    st.metric("Current Spread", f"{pairs_data['current_spread']:.2f}")
                with metrics_cols[2]:
                    zscore_val = pairs_data['current_zscore']
                    st.metric("Z-Score", f"{zscore_val:.2f}", 
                             delta="Entry Signal" if abs(zscore_val) > 2 else "")
                with metrics_cols[3]:
                    corr_val = pairs_data['correlation']
                    st.metric("Correlation", f"{corr_val:.3f}" if corr_val else "N/A")
                
                # Check for alerts
                if enable_alerts and abs(zscore_val) > alert_zscore_threshold:
                    st.warning(f"🔔 ALERT: Z-Score ({zscore_val:.2f}) exceeded threshold ({alert_zscore_threshold})!")
                    alert_msg = f"{symbol1}/{symbol2} - Z-Score: {zscore_val:.2f} at {datetime.now().strftime('%H:%M:%S')}"
                    if alert_msg not in st.session_state.alerts:
                        st.session_state.alerts.append(alert_msg)


                # Spread and Z-Score Chart
                fig = make_subplots(
                    rows=2, cols=1,
                    subplot_titles=("Spread", "Z-Score"),
                    vertical_spacing=0.12
                )
                
                timestamps = pd.to_datetime(pairs_data['data']['timestamp'])
                
                # Spread plot
                fig.add_trace(
                    go.Scatter(x=timestamps, y=pairs_data['data']['spread'], 
                              name="Spread", line=dict(color='blue')),
                    row=1, col=1
                )
                
                # Z-Score plot
                fig.add_trace(
                    go.Scatter(x=timestamps, y=pairs_data['data']['zscore'], 
                              name="Z-Score", line=dict(color='orange')),
                    row=2, col=1
                )
                
                # Add horizontal lines for z-score thresholds
                fig.add_hline(y=2, line_dash="dash", line_color="red", 
                             annotation_text="Overbought", row=2, col=1)
                fig.add_hline(y=-2, line_dash="dash", line_color="green", 
                             annotation_text="Oversold", row=2, col=1)
                fig.add_hline(y=0, line_dash="dot", line_color="gray", row=2, col=1)
                
                fig.update_layout(height=600, hovermode='x unified')
                st.plotly_chart(fig, use_container_width=True)
                
                # ADF Test results
                with st.expander("📊 Stationarity Test (ADF)"):
                    adf = pairs_data['adf_test']
                    if adf['p_value'] is not None:
                        st.write(f"**Test Statistic:** {adf['test_statistic']:.4f}")
                        st.write(f"**P-Value:** {adf['p_value']:.4f}")
                        st.write(f"**Is Stationary:** {'✅ Yes' if adf['is_stationary'] else '❌ No'}")
                        if adf['is_stationary']:
                            st.success("The spread is stationary - good for pairs trading!")
                        else:
                            st.warning("The spread is not stationary - pairs trading may be risky.")
            else:
                st.info("⏳ Need more data for pairs analytics (minimum 20 bars)")
        else:
            st.warning("Please select two different assets")
    else:
        st.info("Select at least 2 trading pairs to see pairs analytics")

    # Correlation Analysis
    st.subheader("🔥 Correlation Heatmap")
    
    if len(selected_symbols) >= 2 and not tick_df.empty:
        # Create correlation matrix
        corr_data = {}
        for symbol in selected_symbols:
            if symbol in resampled_data:
                corr_data[symbol] = resampled_data[symbol]['close']
        
        if len(corr_data) >= 2:
            corr_df = pd.DataFrame(corr_data)
            correlation_matrix = corr_df.corr()
            
            # Create heatmap
            fig = go.Figure(data=go.Heatmap(
                z=correlation_matrix.values,
                x=correlation_matrix.columns,
                y=correlation_matrix.index,
                colorscale='RdYlGn',
                zmid=0,
                text=correlation_matrix.values,
                texttemplate='%{text:.3f}',
                textfont={"size": 14},
                colorbar=dict(title="Correlation")
            ))
            
            fig.update_layout(
                title="Price Correlation Matrix",
                height=400,
                xaxis_title="Symbol",
                yaxis_title="Symbol"
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            st.caption("📌 Values closer to +1 indicate strong positive correlation, -1 indicates negative correlation")
    # Auto-refresh every 2 seconds
    time.sleep(2)
    st.rerun()

else:
    # Cleanup when stopped
    if st.session_state.ws_client:
        st.session_state.ws_client.stop()
        st.session_state.ws_client = None
    if st.session_state.db:
        st.session_state.db.close()
        st.session_state.db = None