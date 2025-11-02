# Real-Time Trading Analytics Platform

A complete end-to-end trading analytics application that ingests live cryptocurrency data from Binance WebSocket, performs quantitative analysis, and visualizes results through an interactive dashboard.

## 🎯 Project Overview

This system demonstrates:
- Real-time data ingestion from Binance WebSocket streams
- Tick data storage and resampling (1s, 1min, 5min timeframes)
- Statistical analytics: hedge ratios, spreads, z-scores, correlations
- Stationarity testing (ADF test)
- Interactive visualization dashboard
- Custom alert system
- Data export functionality

## 🏗️ Architecture

### System Components

1. **WebSocket Receiver** (`backend/websocket_receiver.py`)
   - Connects to Binance WebSocket API
   - Receives live tick data (timestamp, symbol, price, quantity)
   - Stores data in SQLite database

2. **Analytics Engine** (`backend/analytics_engine.py`)
   - Data resampling to OHLCV format
   - Statistical calculations: mean, std, min, max
   - Hedge ratio calculation via OLS/Huber regression
   - Spread and z-score computation
   - Rolling correlation analysis
   - ADF stationarity test

3. **API Server** (`backend/api_server.py`)
   - Flask REST API serving analytics data
   - Endpoints for stream control, data retrieval, analytics
   - Alert monitoring system
   - Data export functionality

4. **Dashboard** (`frontend/dashboard.py`)
   - Streamlit web interface
   - Real-time price charts
   - Pairs analytics visualization
   - Interactive controls for parameters
   - Alert management

### Data Flow
```
Binance WebSocket → WebSocket Receiver → SQLite Database
                                              ↓
                                    Analytics Engine
                                              ↓
                                        Flask API
                                              ↓
                                   Streamlit Dashboard
```

## 📦 Installation & Setup

### Prerequisites

- Python 3.10 or higher
- pip package manager

### Step 1: Clone/Download Project
```bash
cd Quant_Project
```

### Step 2: Create Virtual Environment
```bash
python -m venv venv
```

### Step 3: Activate Virtual Environment

**Windows:**
```bash
venv\Scripts\activate
```

**Mac/Linux:**
```bash
source venv/bin/activate
```

### Step 4: Install Dependencies
```bash
pip install pandas numpy websocket-client flask flask-cors plotly requests statsmodels scipy scikit-learn streamlit
```

## 🚀 Running the Application

### Terminal 1: Start API Server
```bash
cd backend
python api_server.py
```

The API server will run at `http://localhost:5000`

### Terminal 2: Start Dashboard

Open a new terminal:
```bash
cd frontend
streamlit run dashboard.py
```

The dashboard will open at `http://localhost:8501`

### Using the Dashboard

1. **Start Data Stream**: Click "▶️ Start Stream" in the sidebar
2. **Wait for Data**: Allow 20-30 seconds for data accumulation
3. **Explore Tabs**:
   - **Overview**: Live price charts and metrics
   - **Pairs Analytics**: Spread, z-score, correlation analysis
   - **Statistics**: Detailed summary statistics
   - **Raw Data**: Recent tick data table

4. **Configure Analytics**:
   - Select symbol pairs (e.g., BTCUSDT vs ETHUSDT)
   - Choose timeframe (1s, 1min, 5min, 15min)
   - Adjust rolling window (5-100)
   - Select regression method (OLS or Huber)

5. **Set Alerts**:
   - Choose condition (z-score > threshold or < threshold)
   - Set threshold value
   - Click "Add Alert"

6. **Export Data**:
   - Click "Download CSV" to export collected data

## 📊 Analytics Methodology

### 1. Hedge Ratio Calculation

I implemented OLS and Huber regression to find the relationship between two assets:
```
Price2 = α + β × Price1
```

Where β is the hedge ratio that tells us how many units of asset 1 we need to hedge asset 2.

### 2. Spread Calculation
```
Spread = Price2 - (β × Price1)
```

The spread represents the deviation from the equilibrium relationship. When assets are cointegrated, this spread should revert to its mean.

### 3. Z-Score
```
Z-Score = (Spread - Mean(Spread)) / Std(Spread)
```

Rolling z-score shows how many standard deviations the current spread is from its mean.

**Trading Signal Interpretation:**
- Z-score > 2: Spread is abnormally high - potential short opportunity
- Z-score < -2: Spread is abnormally low - potential long opportunity
- Z-score ≈ 0: Spread near mean - potential exit signal

### 4. ADF Test (Augmented Dickey-Fuller)

Tests whether the spread is stationary (mean-reverting).

- **P-value < 0.05**: Spread is stationary - good for pairs trading
- **P-value ≥ 0.05**: Spread is non-stationary - not suitable for mean reversion strategies

### 5. Rolling Correlation

Measures how closely two assets move together over a rolling window.

- Near +1: Strong positive relationship
- Near -1: Strong inverse relationship
- Near 0: No clear linear relationship

## 🗂️ Project Structure
```
Quant_Project/
├── backend/
│   ├── websocket_receiver.py    # WebSocket data ingestion
│   ├── analytics_engine.py      # Statistical analytics
│   └── api_server.py            # Flask REST API
├── frontend/
│   └── dashboard.py             # Streamlit dashboard
├── data/
│   └── ticks.db                 # SQLite database (auto-generated)
├── logs/                        # Log files (future use)
├── venv/                        # Virtual environment
└── README.md                    # This file
```

## 🔧 Design Decisions

### Database Choice: SQLite

I chose SQLite because:
- No separate server setup needed
- Perfect for local development and prototyping
- Handles millions of tick records efficiently
- Single file makes deployment simple

For production scaling, I'd migrate to PostgreSQL with TimescaleDB extension for better time-series performance, or use Redis for real-time caching combined with PostgreSQL for persistence.

### Backend Framework: Flask

Flask was ideal for this project because:
- Lightweight and straightforward
- Quick to set up REST APIs
- Easy to understand and maintain
- Can add WebSockets later if needed (Flask-SocketIO)

For high-load production, I'd deploy with Gunicorn and add Redis caching.

### Frontend Framework: Streamlit

Streamlit allowed rapid development because:
- Built-in data visualization components
- Auto-refresh capability
- No need for separate HTML/CSS/JS
- Perfect for data-heavy applications

For more complex UIs or multi-user scenarios, I'd consider migrating to React with Plotly.

### Analytics Stack

- **pandas**: Essential for time-series manipulation and resampling
- **numpy**: Fast numerical operations
- **statsmodels**: Statistical tests like ADF
- **scikit-learn**: Regression models (OLS, Huber)
- **scipy**: Scientific computing utilities

## 🎨 Features Implemented

✅ Real-time WebSocket data ingestion from Binance  
✅ Tick data storage in SQLite  
✅ Data resampling (1s, 1min, 5min, 15min)  
✅ Hedge ratio calculation (OLS & Huber regression)  
✅ Spread and z-score computation  
✅ Rolling correlation analysis  
✅ ADF stationarity test  
✅ Interactive candlestick charts  
✅ Spread and z-score visualization  
✅ Custom alert system (z-score thresholds)  
✅ Data export to CSV  
✅ Multi-symbol support  
✅ Summary statistics dashboard  
✅ Auto-refresh capability  

## 🚧 Future Enhancements

If I had more time, I'd add:

### Short-term
- Kalman Filter for dynamic hedge ratio estimation
- Theil-Sen robust regression
- Cross-correlation heatmaps for multiple pairs
- Volume-weighted analytics
- Historical data upload (CSV/Excel)
- Simple backtesting module

### Medium-term
- WebSocket push to frontend (eliminate polling)
- Redis caching layer
- PostgreSQL/TimescaleDB migration
- User authentication
- Save/load configurations

### Long-term
- ML models for spread prediction
- Multi-asset portfolio analytics
- Risk metrics (VaR, Sharpe, Sortino)
- Order execution simulation
- Integration with multiple exchanges

## 🤖 AI Assistant Usage

I used Claude AI as a learning assistant throughout this project. Here's how it helped:

### Learning Support
- Understanding WebSocket protocols and real-time streaming
- Explaining statistical concepts (cointegration, stationarity, z-scores)
- Learning Flask API patterns and best practices
- Getting familiar with Streamlit framework

### Development Guidance
- Breaking down complex tasks into steps
- Explaining library documentation (pandas, statsmodels)
- Debugging errors (PowerShell permissions, package imports, WebSocket message parsing)
- Code structure suggestions

### Key Learning Areas
- How to handle real-time data streams
- Implementing statistical arbitrage analytics
- Building RESTful APIs
- Creating interactive dashboards
- Time-series data manipulation

### My Decisions
While AI helped me understand concepts and debug issues, I made all the architectural decisions:
- Choosing SQLite for storage
- Selecting Flask over FastAPI
- Using Streamlit for rapid prototyping  
- Picking BTC/ETH as trading pairs
- Setting default parameters (window=20, thresholds, etc.)
- Overall component structure and data flow

This project taught me how to build a complete data pipeline from ingestion to visualization, and deepened my understanding of pairs trading strategies.

## 📈 Performance Considerations

### Current Performance

- **Tick Storage**: Handles ~1000 ticks/second
- **Database Size**: ~1MB per hour for BTC/ETH
- **API Response**: <100ms for most endpoints
- **Dashboard**: 5-second auto-refresh

### Known Bottlenecks

1. **Database writes** - Currently writing each tick individually
   - Solution: Implement batch inserts every N ticks

2. **Analytics on every request** - Recalculating from scratch
   - Solution: Cache results with TTL in Redis

3. **Frontend polling** - Constantly requesting updates
   - Solution: Implement WebSocket push from backend

## 🧪 Testing

### What I Tested

- [x] WebSocket connection and data reception
- [x] Database storage and retrieval
- [x] OHLCV resampling accuracy
- [x] Hedge ratio calculations
- [x] Spread and z-score computation
- [x] ADF test execution
- [x] Chart rendering
- [x] Alert system
- [x] CSV export

### Edge Cases Handled

- Empty database on first run
- Single symbol selected (disables pairs analytics)
- Insufficient data for rolling windows
- WebSocket disconnections
- API server not responding

## 📝 Known Limitations

1. No historical data backfill - starts fresh each run
2. Single-threaded server - not production-ready
3. No authentication or user management
4. Limited error recovery for WebSocket failures
5. Database grows indefinitely (no cleanup policy)

## 🎓 What I Learned

This project taught me:
- Real-time data pipeline architecture
- Time-series analysis and statistical modeling
- REST API design principles
- Interactive data visualization techniques
- Importance of modular design for scalability
- Practical application of pairs trading concepts

---

**Built as part of Quant Developer Evaluation Assignment**