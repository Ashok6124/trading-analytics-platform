from flask import Flask, jsonify, request
from flask_cors import CORS
import threading
import time
from websocket_receiver import BinanceWebSocketReceiver
from analytics_engine import AnalyticsEngine
import json

app = Flask(__name__)
CORS(app)  # Enable CORS for frontend access

# Global variables
receiver = None
analytics = AnalyticsEngine()
alerts = []

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'ok', 'message': 'API server is running'})

@app.route('/api/start_stream', methods=['POST'])
def start_stream():
    """Start WebSocket data stream"""
    global receiver
    
    data = request.json
    symbols = data.get('symbols', ['BTCUSDT', 'ETHUSDT'])
    
    if receiver and receiver.running:
        return jsonify({'status': 'error', 'message': 'Stream already running'})
    
    try:
        receiver = BinanceWebSocketReceiver(symbols)
        receiver.start()
        return jsonify({'status': 'success', 'message': f'Stream started for {symbols}'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/api/stop_stream', methods=['POST'])
def stop_stream():
    """Stop WebSocket data stream"""
    global receiver
    
    if receiver:
        receiver.stop()
        receiver = None
        return jsonify({'status': 'success', 'message': 'Stream stopped'})
    else:
        return jsonify({'status': 'error', 'message': 'No stream running'})

@app.route('/api/stream_status', methods=['GET'])
def stream_status():
    """Get WebSocket stream status"""
    global receiver
    
    if receiver and receiver.running:
        return jsonify({'status': 'running', 'symbols': receiver.symbols})
    else:
        return jsonify({'status': 'stopped', 'symbols': []})

@app.route('/api/data', methods=['GET'])
def get_data():
    """Get tick data"""
    symbols = request.args.getlist('symbols')
    hours = int(request.args.get('hours', 1))
    
    df = analytics.get_data(symbols if symbols else None, hours=hours)
    
    if df.empty:
        return jsonify({'status': 'error', 'message': 'No data available', 'data': []})
    
    # Convert to JSON-friendly format
    data = df.to_dict(orient='records')
    
    return jsonify({'status': 'success', 'count': len(data), 'data': data})

@app.route('/api/statistics', methods=['GET'])
def get_statistics():
    """Get summary statistics for symbols"""
    symbols = request.args.getlist('symbols')
    
    df = analytics.get_data(symbols if symbols else None, hours=24)
    
    if df.empty:
        return jsonify({'status': 'error', 'message': 'No data available', 'statistics': {}})
    
    stats = {}
    for symbol in df['symbol'].unique():
        stats[symbol] = analytics.calculate_statistics(df, symbol)
    
    return jsonify({'status': 'success', 'statistics': stats})

@app.route('/api/pairs_analytics', methods=['GET'])
def get_pairs_analytics():
    """Get complete analytics for a pair"""
    symbol1 = request.args.get('symbol1', 'BTCUSDT')
    symbol2 = request.args.get('symbol2', 'ETHUSDT')
    timeframe = request.args.get('timeframe', '1min')
    window = int(request.args.get('window', 20))
    regression = request.args.get('regression', 'ols')
    
    result = analytics.get_pairs_analytics(
        symbol1, symbol2, 
        timeframe=timeframe, 
        window=window, 
        regression_method=regression
    )
    
    if result is None:
        return jsonify({'status': 'error', 'message': 'Insufficient data', 'data': None})
    
    return jsonify({'status': 'success', 'data': result})

@app.route('/api/resampled_data', methods=['GET'])
def get_resampled_data():
    """Get OHLCV resampled data"""
    symbols = request.args.getlist('symbols')
    timeframe = request.args.get('timeframe', '1min')
    
    df = analytics.get_data(symbols if symbols else None, hours=24)
    
    if df.empty:
        return jsonify({'status': 'error', 'message': 'No data available', 'data': {}})
    
    resampled = analytics.resample_data(df, timeframe)
    
    result = {}
    for symbol, data in resampled.items():
        result[symbol] = {
            'timestamp': data.index.tolist(),
            'open': data['open'].tolist(),
            'high': data['high'].tolist(),
            'low': data['low'].tolist(),
            'close': data['close'].tolist(),
            'volume': data['volume'].tolist()
        }
    
    return jsonify({'status': 'success', 'data': result})

@app.route('/api/alerts', methods=['GET'])
def get_alerts():
    """Get all alerts"""
    return jsonify({'status': 'success', 'alerts': alerts})

@app.route('/api/alerts', methods=['POST'])
def add_alert():
    """Add a new alert"""
    data = request.json
    
    alert = {
        'id': len(alerts) + 1,
        'symbol1': data.get('symbol1'),
        'symbol2': data.get('symbol2'),
        'condition': data.get('condition'),  # e.g., 'zscore > 2'
        'threshold': data.get('threshold'),
        'active': True,
        'triggered': False
    }
    
    alerts.append(alert)
    return jsonify({'status': 'success', 'alert': alert})

@app.route('/api/alerts/<int:alert_id>', methods=['DELETE'])
def delete_alert(alert_id):
    """Delete an alert"""
    global alerts
    alerts = [a for a in alerts if a['id'] != alert_id]
    return jsonify({'status': 'success', 'message': f'Alert {alert_id} deleted'})

@app.route('/api/export_data', methods=['GET'])
def export_data():
    """Export data as CSV"""
    symbols = request.args.getlist('symbols')
    hours = int(request.args.get('hours', 24))
    
    df = analytics.get_data(symbols if symbols else None, hours=hours)
    
    if df.empty:
        return jsonify({'status': 'error', 'message': 'No data available'})
    
    csv_data = df.to_csv(index=False)
    
    return jsonify({'status': 'success', 'csv': csv_data})

# Background task to check alerts
def check_alerts_loop():
    """Background task to monitor alerts"""
    global alerts
    
    while True:
        time.sleep(5)  # Check every 5 seconds
        
        for alert in alerts:
            if not alert['active'] or alert['triggered']:
                continue
            
            try:
                result = analytics.get_pairs_analytics(
                    alert['symbol1'], 
                    alert['symbol2'],
                    timeframe='1min',
                    window=20
                )
                
                if result and result['current_zscore'] is not None:
                    zscore = result['current_zscore']
                    
                    # Check condition
                    if 'zscore >' in alert['condition']:
                        if zscore > alert['threshold']:
                            alert['triggered'] = True
                            print(f"🚨 Alert triggered: Z-score {zscore:.2f} > {alert['threshold']}")
                    
                    elif 'zscore <' in alert['condition']:
                        if zscore < alert['threshold']:
                            alert['triggered'] = True
                            print(f"🚨 Alert triggered: Z-score {zscore:.2f} < {alert['threshold']}")
            
            except Exception as e:
                print(f"Error checking alert: {e}")

if __name__ == '__main__':
    # Start alert monitoring in background
    alert_thread = threading.Thread(target=check_alerts_loop, daemon=True)
    alert_thread.start()
    
    print("🚀 Starting Flask API server...")
    print("📊 API endpoints available at http://localhost:5000")
    
    app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)