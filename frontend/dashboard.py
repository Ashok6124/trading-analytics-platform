import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time
from datetime import datetime

# Configuration
API_URL = "http://localhost:5000/api"

st.set_page_config(page_title="Trading Analytics Dashboard", layout="wide", page_icon="📊")

# Custom CSS
st.markdown("""
    <style>
    .main {padding: 0rem 1rem;}
    .stAlert {margin-top: 1rem;}
    h1 {color: #1f77b4;}
    </style>
""", unsafe_allow_html=True)

# Title
st.title("📊 Real-Time Trading Analytics Dashboard")
st.markdown("---")

# Sidebar Controls
with st.sidebar:
    st.header("⚙️ Controls")
    
    # Stream Control
    st.subheader("Data Stream")
    symbols_input = st.text_input("Symbols (comma-separated)", "BTCUSDT,ETHUSDT")
    symbols = [s.strip().upper() for s in symbols_input.split(",")]
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("▶️ Start Stream", use_container_width=True):
            response = requests.post(f"{API_URL}/start_stream", json={"symbols": symbols})
            if response.json()['status'] == 'success':
                st.success("Stream started!")
            else:
                st.error(response.json()['message'])
    
    with col2:
        if st.button("⏹️ Stop Stream", use_container_width=True):
            response = requests.post(f"{API_URL}/stop_stream")
            if response.json()['status'] == 'success':
                st.success("Stream stopped!")
            else:
                st.error(response.json()['message'])
    
    # Check stream status
    try:
        status = requests.get(f"{API_URL}/stream_status").json()
        if status['status'] == 'running':
            st.success(f"✅ Stream Active: {', '.join(status['symbols'])}")
        else:
            st.info("⏸️ Stream Stopped")
    except:
        st.warning("⚠️ Cannot connect to API server")
    
    st.markdown("---")
    
    # Analytics Controls
    st.subheader("Analytics Settings")
    
    if len(symbols) >= 2:
        symbol1 = st.selectbox("Symbol 1", symbols, index=0)
        symbol2 = st.selectbox("Symbol 2", symbols, index=1 if len(symbols) > 1 else 0)
    else:
        symbol1 = "BTCUSDT"
        symbol2 = "ETHUSDT"
    
    timeframe = st.selectbox("Timeframe", ["1s", "1min", "5min", "15min"], index=1)
    window = st.slider("Rolling Window", 5, 100, 20)
    regression_method = st.selectbox("Regression Method", ["ols", "huber"], index=0)
    
    st.markdown("---")
    
    # Alerts
    st.subheader("🔔 Alerts")
    alert_condition = st.selectbox("Condition", ["zscore > threshold", "zscore < threshold"])
    alert_threshold = st.number_input("Threshold", value=2.0, step=0.1)
    
    if st.button("Add Alert", use_container_width=True):
        alert_data = {
            "symbol1": symbol1,
            "symbol2": symbol2,
            "condition": alert_condition.replace("threshold", str(alert_threshold)),
            "threshold": alert_threshold
        }
        response = requests.post(f"{API_URL}/alerts", json=alert_data)
        if response.json()['status'] == 'success':
            st.success("Alert added!")
    
    # Show active alerts
    try:
        alerts = requests.get(f"{API_URL}/alerts").json()['alerts']
        if alerts:
            st.write("**Active Alerts:**")
            for alert in alerts:
                status_icon = "🔴" if alert['triggered'] else "🟢"
                st.text(f"{status_icon} {alert['symbol1']}/{alert['symbol2']}: {alert['condition']}")
    except:
        pass
    
    st.markdown("---")
    
    # Export
    st.subheader("📥 Export Data")
    if st.button("Download CSV", use_container_width=True):
        try:
            response = requests.get(f"{API_URL}/export_data", params={"symbols": symbols, "hours": 24})
            if response.json()['status'] == 'success':
                csv_data = response.json()['csv']
                st.download_button(
                    label="💾 Download",
                    data=csv_data,
                    file_name=f"trading_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
        except Exception as e:
            st.error(f"Error: {e}")
    
    # Refresh button
    auto_refresh = st.checkbox("Auto-refresh (5s)", value=False)

# Main Dashboard
tab1, tab2, tab3, tab4 = st.tabs(["📈 Overview", "🔗 Pairs Analytics", "📊 Statistics", "📋 Raw Data"])

# Tab 1: Overview
with tab1:
    st.header("Market Overview")
    
    try:
        stats_response = requests.get(f"{API_URL}/statistics", params={"symbols": symbols})
        stats_data = stats_response.json()
        
        if stats_data['status'] == 'success':
            stats = stats_data['statistics']
            
            # Display metrics
            cols = st.columns(len(symbols))
            for idx, symbol in enumerate(symbols):
                if symbol in stats:
                    with cols[idx]:
                        st.metric(
                            label=symbol,
                            value=f"${stats[symbol]['latest']:.2f}" if stats[symbol]['latest'] else "N/A",
                            delta=f"{stats[symbol]['change']:.2f}%" if stats[symbol]['change'] else "0%"
                        )
                        st.caption(f"Ticks: {stats[symbol]['count']}")
            
            # Price charts
            st.subheader("Price Charts")
            
            resampled_response = requests.get(f"{API_URL}/resampled_data", params={
                "symbols": symbols,
                "timeframe": timeframe
            })
            
            if resampled_response.json()['status'] == 'success':
                resampled_data = resampled_response.json()['data']
                
                fig = make_subplots(
                    rows=len(symbols), cols=1,
                    subplot_titles=[f"{s} Price" for s in symbols],
                    vertical_spacing=0.1
                )
                
                for idx, symbol in enumerate(symbols):
                    if symbol in resampled_data:
                        data = resampled_data[symbol]
                        timestamps = pd.to_datetime(data['timestamp'])
                        
                        fig.add_trace(
                            go.Candlestick(
                                x=timestamps,
                                open=data['open'],
                                high=data['high'],
                                low=data['low'],
                                close=data['close'],
                                name=symbol
                            ),
                            row=idx+1, col=1
                        )
                
                fig.update_layout(height=400*len(symbols), showlegend=False)
                fig.update_xaxes(rangeslider_visible=False)
                
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("No data available. Start the stream first!")
    
    except Exception as e:
        st.error(f"Error loading overview: {e}")

# Tab 2: Pairs Analytics
with tab2:
    st.header(f"Pairs Analytics: {symbol1} vs {symbol2}")
    
    try:
        pairs_response = requests.get(f"{API_URL}/pairs_analytics", params={
            "symbol1": symbol1,
            "symbol2": symbol2,
            "timeframe": timeframe,
            "window": window,
            "regression": regression_method
        })
        
        pairs_data = pairs_response.json()
        
        if pairs_data['status'] == 'success':
            data = pairs_data['data']
            
            # Key Metrics
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Hedge Ratio", f"{data['hedge_ratio']:.4f}" if data['hedge_ratio'] else "N/A")
            with col2:
                st.metric("Current Spread", f"{data['current_spread']:.4f}" if data['current_spread'] else "N/A")
            with col3:
                zscore = data['current_zscore']
                st.metric("Z-Score", f"{zscore:.2f}" if zscore else "N/A")
            with col4:
                corr = data['correlation']
                st.metric("Correlation", f"{corr:.3f}" if corr else "N/A")
            
            # ADF Test Results
            if data['adf_test']['p_value'] is not None:
                st.subheader("Stationarity Test (ADF)")
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"**Test Statistic:** {data['adf_test']['test_statistic']:.4f}")
                    st.write(f"**P-Value:** {data['adf_test']['p_value']:.4f}")
                with col2:
                    if data['adf_test']['is_stationary']:
                        st.success("✅ Spread is stationary")
                    else:
                        st.warning("⚠️ Spread is non-stationary")
            
            # Charts
            timestamps = pd.to_datetime(data['data']['timestamp'])
            
            # Price comparison
            st.subheader("Price Comparison")
            fig1 = make_subplots(specs=[[{"secondary_y": True}]])
            
            fig1.add_trace(
                go.Scatter(x=timestamps, y=data['data']['price1'], name=symbol1, line=dict(color='blue')),
                secondary_y=False
            )
            fig1.add_trace(
                go.Scatter(x=timestamps, y=data['data']['price2'], name=symbol2, line=dict(color='red')),
                secondary_y=True
            )
            
            fig1.update_layout(height=400, hovermode='x unified')
            st.plotly_chart(fig1, use_container_width=True)
            
            # Spread and Z-Score
            st.subheader("Spread and Z-Score")
            
            fig2 = make_subplots(
                rows=2, cols=1,
                subplot_titles=("Spread", "Z-Score"),
                vertical_spacing=0.15
            )
            
            fig2.add_trace(
                go.Scatter(x=timestamps, y=data['data']['spread'], name="Spread", line=dict(color='green')),
                row=1, col=1
            )
            
            fig2.add_trace(
                go.Scatter(x=timestamps, y=data['data']['zscore'], name="Z-Score", line=dict(color='purple')),
                row=2, col=1
            )
            
            # Add threshold lines
            fig2.add_hline(y=2, line_dash="dash", line_color="red", row=2, col=1)
            fig2.add_hline(y=-2, line_dash="dash", line_color="red", row=2, col=1)
            fig2.add_hline(y=0, line_dash="dot", line_color="gray", row=2, col=1)
            
            fig2.update_layout(height=600, showlegend=False)
            st.plotly_chart(fig2, use_container_width=True)
            
            # Correlation
            st.subheader("Rolling Correlation")
            fig3 = go.Figure()
            fig3.add_trace(go.Scatter(x=timestamps, y=data['data']['correlation'], name="Correlation"))
            fig3.update_layout(height=300)
            st.plotly_chart(fig3, use_container_width=True)
        
        else:
            st.warning("Insufficient data for pairs analytics. Collect more data!")
    
    except Exception as e:
        st.error(f"Error loading pairs analytics: {e}")

# Tab 3: Statistics
with tab3:
    st.header("Detailed Statistics")
    
    try:
        stats_response = requests.get(f"{API_URL}/statistics", params={"symbols": symbols})
        stats_data = stats_response.json()
        
        if stats_data['status'] == 'success':
            stats_df = pd.DataFrame(stats_data['statistics']).T
            st.dataframe(stats_df, use_container_width=True)
        else:
            st.warning("No statistics available")
    
    except Exception as e:
        st.error(f"Error loading statistics: {e}")

# Tab 4: Raw Data
with tab4:
    st.header("Raw Tick Data")
    
    try:
        data_response = requests.get(f"{API_URL}/data", params={"symbols": symbols, "hours": 1})
        data = data_response.json()
        
        if data['status'] == 'success':
            df = pd.DataFrame(data['data'])
            if not df.empty:
                df['datetime'] = pd.to_datetime(df['timestamp'], unit='s')
                st.dataframe(df[['datetime', 'symbol', 'price', 'quantity']].tail(100), use_container_width=True)
                st.caption(f"Showing latest 100 of {data['count']} total ticks")
        else:
            st.warning("No raw data available")
    
    except Exception as e:
        st.error(f"Error loading raw data: {e}")

# Auto-refresh
if auto_refresh:
    time.sleep(5)
    st.rerun()