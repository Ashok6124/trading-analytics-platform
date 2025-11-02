"""
Database handler for storing tick data
"""
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseHandler:
    """Handles all database operations"""
    
    def __init__(self, db_path='data/trading_data.db'):
        """Initialize database connection"""
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._create_tables()
        
    def _create_tables(self):
        """Create necessary tables"""
        cursor = self.conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tick_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP NOT NULL,
                symbol TEXT NOT NULL,
                price REAL NOT NULL,
                quantity REAL NOT NULL,
                trade_id INTEGER
            )
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_symbol_timestamp 
            ON tick_data(symbol, timestamp)
        ''')
        
        self.conn.commit()
        logger.info("Database initialized")
    
    def insert_tick(self, tick):
        """Insert a single tick"""
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT INTO tick_data (timestamp, symbol, price, quantity, trade_id)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                tick['timestamp'],
                tick['symbol'],
                tick['price'],
                tick['quantity'],
                tick.get('trade_id')
            ))
            self.conn.commit()
            logger.info(f"✅ Inserted tick: {tick['symbol']} @ {tick['price']}")
        except Exception as e:
            logger.error(f"❌ Error inserting tick: {e}")
            logger.error(f"Tick data: {tick}")
    
    def get_recent_ticks(self, symbol, minutes=60):
        """Get recent tick data"""
        query = '''
            SELECT timestamp, symbol, price, quantity
            FROM tick_data
            WHERE symbol = ? AND timestamp > ?
            ORDER BY timestamp DESC
            LIMIT 10000
        '''
        cutoff = datetime.now() - timedelta(minutes=minutes)
        
        df = pd.read_sql_query(query, self.conn, params=(symbol, cutoff))
        if not df.empty:
            df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
        return df
    
    def close(self):
        """Close database connection"""
        self.conn.close()