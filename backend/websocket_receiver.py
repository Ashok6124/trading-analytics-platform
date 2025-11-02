import json
import websocket
import threading
import time
from datetime import datetime

class BinanceWebSocketReceiver:
    def __init__(self, symbols, on_message_callback):
        """
        Args:
            symbols: List of trading pairs like ['BTCUSDT', 'ETHUSDT']
            on_message_callback: Function to call when new data arrives
        """
        self.symbols = [s.lower() for s in symbols]
        self.on_message_callback = on_message_callback
        self.ws = None
        self.running = False
    
    def on_message(self, ws, message):
        """Handle incoming WebSocket messages"""
        try:
            data = json.loads(message)
            
            # Handle stream wrapper format
            if 'data' in data:
                data = data['data']
            
            # Binance trade stream format
            if 'e' in data and data['e'] == 'trade':
                timestamp = datetime.fromtimestamp(data['T'] / 1000)
                symbol = data['s']
                price = float(data['p'])
                quantity = float(data['q'])
                
                # Create tick dictionary
                tick = {
                    'timestamp': timestamp,
                    'symbol': symbol,
                    'price': price,
                    'quantity': quantity,
                    'trade_id': data['t']
                }
                
                # Call the callback function
                self.on_message_callback(tick)
                
                # Print to console for debugging
                print(f"{timestamp} | {symbol} | Price: ${price:,.2f} | Qty: {quantity}")
                
        except Exception as e:
            print(f"Error processing message: {e}")
    
    def on_error(self, ws, error):
        print(f"WebSocket Error: {error}")
    
    def on_close(self, ws, close_status_code, close_msg):
        print("WebSocket connection closed")
        self.running = False
    
    def on_open(self, ws):
        print("WebSocket connection opened")
        print(f"Subscribed to symbols: {self.symbols}")
        self.running = True
    
    def start(self):
        """Start the WebSocket connection"""
        # Create stream URL for multiple symbols
        streams = "/".join([f"{symbol}@trade" for symbol in self.symbols])
        url = f"wss://stream.binance.com:9443/stream?streams={streams}"
        
        print(f"Connecting to: {url}")
        
        self.ws = websocket.WebSocketApp(
            url,
            on_message=self.on_message,
            on_error=self.on_error,
            on_close=self.on_close,
            on_open=self.on_open
        )
        
        # Run in separate thread
        ws_thread = threading.Thread(target=self.ws.run_forever)
        ws_thread.daemon = True
        ws_thread.start()
        
        print("WebSocket client started")
        return ws_thread
    
    def stop(self):
        """Stop the WebSocket connection"""
        self.running = False
        if self.ws:
            self.ws.close()
        print("WebSocket client stopped")