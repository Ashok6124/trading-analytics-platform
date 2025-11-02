import pandas as pd
import numpy as np
import sqlite3
from datetime import datetime, timedelta
from scipy import stats
from statsmodels.tsa.stattools import adfuller
from sklearn.linear_model import LinearRegression, HuberRegressor
import json

class AnalyticsEngine:
    def __init__(self, db_path="data/trading_data.db"):
        self.db_path = db_path
    
    def get_data(self, symbols=None, hours=24):
        """Fetch tick data from database"""
        conn = sqlite3.connect(self.db_path)
        
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        if symbols:
            placeholders = ','.join(['?' for _ in symbols])
            query = f'''
                SELECT timestamp, symbol, price, quantity 
                FROM tick_data 
                WHERE symbol IN ({placeholders}) AND timestamp > ?
                ORDER BY timestamp ASC
            '''
            df = pd.read_sql_query(query, conn, params=(*symbols, cutoff_time))
        else:
            query = '''
                SELECT timestamp, symbol, price, quantity 
                FROM tick_data 
                WHERE timestamp > ?
                ORDER BY timestamp ASC
            '''
            df = pd.read_sql_query(query, conn, params=(cutoff_time,))
        
        conn.close()
        
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
        
        return df
    
    def resample_data(self, df, timeframe='1min'):
        """Resample tick data to OHLCV format"""
        if df.empty:
            return pd.DataFrame()
        
        df_resampled = {}
        
        for symbol in df['symbol'].unique():
            symbol_data = df[df['symbol'] == symbol].copy()
            
            # Use 'timestamp' column and set as index
            symbol_data.set_index('timestamp', inplace=True)
            
            # Resample to OHLCV
            ohlcv = symbol_data['price'].resample(timeframe).ohlc()
            ohlcv['volume'] = symbol_data['quantity'].resample(timeframe).sum()
            ohlcv['symbol'] = symbol
            ohlcv = ohlcv.dropna()
            
            df_resampled[symbol] = ohlcv
        
        return df_resampled
    
    def calculate_hedge_ratio(self, price1, price2, method='ols'):
        """Calculate hedge ratio using regression"""
        if len(price1) < 2 or len(price2) < 2:
            return None, None
        
        X = price1.values.reshape(-1, 1)
        y = price2.values
        
        if method == 'ols':
            model = LinearRegression()
        elif method == 'huber':
            model = HuberRegressor()
        else:
            model = LinearRegression()
        
        model.fit(X, y)
        hedge_ratio = model.coef_[0]
        intercept = model.intercept_
        
        return hedge_ratio, intercept
    
    def calculate_spread(self, price1, price2, hedge_ratio):
        """Calculate spread between two assets"""
        if hedge_ratio is None:
            return None
        spread = price2 - (hedge_ratio * price1)
        return spread
    
    def calculate_zscore(self, series, window=20):
        """Calculate rolling z-score"""
        if len(series) < window:
            return pd.Series([np.nan] * len(series), index=series.index)
        
        rolling_mean = series.rolling(window=window).mean()
        rolling_std = series.rolling(window=window).std()
        zscore = (series - rolling_mean) / rolling_std
        return zscore
    
    def adf_test(self, series):
        """Perform Augmented Dickey-Fuller test for stationarity"""
        if len(series) < 10:
            return {
                'test_statistic': None,
                'p_value': None,
                'critical_values': None,
                'is_stationary': False
            }
        
        try:
            result = adfuller(series.dropna())
            return {
                'test_statistic': result[0],
                'p_value': result[1],
                'critical_values': result[4],
                'is_stationary': result[1] < 0.05
            }
        except Exception as e:
            print(f"ADF test error: {e}")
            return {
                'test_statistic': None,
                'p_value': None,
                'critical_values': None,
                'is_stationary': False
            }
    
    def calculate_correlation(self, price1, price2, window=20):
        """Calculate rolling correlation"""
        if len(price1) < window or len(price2) < window:
            return pd.Series([np.nan] * len(price1), index=price1.index)
        
        correlation = price1.rolling(window=window).corr(price2)
        return correlation
    
    def calculate_statistics(self, df, symbol):
        """Calculate summary statistics for a symbol"""
        symbol_data = df[df['symbol'] == symbol]
        
        if symbol_data.empty:
            return {}
        
        prices = symbol_data['price']
        
        stats_dict = {
            'symbol': symbol,
            'count': len(prices),
            'mean': prices.mean(),
            'std': prices.std(),
            'min': prices.min(),
            'max': prices.max(),
            'latest': prices.iloc[-1] if len(prices) > 0 else None,
            'change': ((prices.iloc[-1] - prices.iloc[0]) / prices.iloc[0] * 100) if len(prices) > 1 else 0
        }
        
        return stats_dict
    
    def get_pairs_analytics(self, symbol1, symbol2, timeframe='1min', window=20, regression_method='ols'):
        """Complete analytics for a pair of symbols"""
        # Get data
        df = self.get_data([symbol1, symbol2], hours=24)
        
        if df.empty:
            return None
        
        # Resample
        resampled = self.resample_data(df, timeframe)
        
        if symbol1 not in resampled or symbol2 not in resampled:
            return None
        
        df1 = resampled[symbol1]
        df2 = resampled[symbol2]
        
        # Align data
        common_idx = df1.index.intersection(df2.index)
        price1 = df1.loc[common_idx, 'close']
        price2 = df2.loc[common_idx, 'close']
        
        if len(price1) < 2:
            return None
        
        # Calculate analytics
        hedge_ratio, intercept = self.calculate_hedge_ratio(price1, price2, regression_method)
        spread = self.calculate_spread(price1, price2, hedge_ratio)
        
        if spread is not None:
            zscore = self.calculate_zscore(spread, window)
            adf_result = self.adf_test(spread)
        else:
            zscore = None
            adf_result = None
        
        correlation = self.calculate_correlation(price1, price2, window)
        
        # Prepare results
        result = {
            'symbol1': symbol1,
            'symbol2': symbol2,
            'timeframe': timeframe,
            'window': window,
            'hedge_ratio': hedge_ratio,
            'intercept': intercept,
            'current_spread': spread.iloc[-1] if spread is not None and len(spread) > 0 else None,
            'current_zscore': zscore.iloc[-1] if zscore is not None and len(zscore) > 0 else None,
            'correlation': correlation.iloc[-1] if len(correlation) > 0 else None,
            'adf_test': adf_result,
            'data': {
                'timestamp': common_idx.tolist(),
                'price1': price1.tolist(),
                'price2': price2.tolist(),
                'spread': spread.tolist() if spread is not None else [],
                'zscore': zscore.tolist() if zscore is not None else [],
                'correlation': correlation.tolist()
            }
        }
        
        return result

# Test the analytics
if __name__ == "__main__":
    engine = AnalyticsEngine()
    
    print("Testing analytics engine...")
    
    # Get some data
    df = engine.get_data(hours=1)
    print(f"\nTotal ticks in database: {len(df)}")
    
    if not df.empty:
        symbols = df['symbol'].unique()
        print(f"Symbols: {symbols}")
        
        for symbol in symbols:
            stats = engine.calculate_statistics(df, symbol)
            print(f"\n{symbol} Statistics:")
            print(json.dumps(stats, indent=2, default=str))