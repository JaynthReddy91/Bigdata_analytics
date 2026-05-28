import os
import time
import json
import sqlite3
import pandas as pd
from datetime import datetime, timedelta

INPUT_DIR = "data/input_stream"
DB_PATH = "db.sqlite"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS hotspots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            grid_lat REAL,
            grid_lon REAL,
            window_start TEXT,
            window_end TEXT,
            demand_count INTEGER,
            surge_multiplier REAL
        )
    ''')
    cursor.execute('DELETE FROM hotspots') # Clear old data for a fresh run
    conn.commit()
    conn.close()

def calculate_surge(demand_count):
    base = 1.0
    if demand_count > 5:
        base += ((demand_count - 5) // 5) * 0.2
    return min(base, 3.0)

def process_data():
    init_db()
    print(f"Listening for data in {INPUT_DIR} using Pandas...")
    
    while True:
        all_files = [f for f in os.listdir(INPUT_DIR) if f.endswith('.json') and not f.endswith('.tmp')]
        
        if not all_files:
            time.sleep(2)
            continue
            
        data = []
        for file in all_files:
            filepath = os.path.join(INPUT_DIR, file)
            try:
                with open(filepath, 'r') as f:
                    for line in f:
                        if line.strip():
                            data.append(json.loads(line))
                # Delete the file immediately to free up disk and memory
                os.remove(filepath)
            except Exception as e:
                print(f"Error reading/deleting {file}: {e}")
                
        if not data:
            continue
            
        df = pd.DataFrame(data)
        if df.empty:
            continue
            
        # Ensure timestamp is datetime
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # Round lat/lon
        df['grid_lat'] = df['latitude'].round(2)
        df['grid_lon'] = df['longitude'].round(2)
        
        # Group by grid and a fixed 30s window (simplified for pandas)
        # Using the current time as window_end
        now = datetime.utcnow()
        window_start = (now - timedelta(seconds=30)).isoformat()
        window_end = now.isoformat()
        
        # We only consider data from the last 60 seconds roughly
        df = df[df['timestamp'] > (now - timedelta(seconds=60))]
        
        grouped = df.groupby(['grid_lat', 'grid_lon']).size().reset_index(name='demand_count')
        
        if grouped.empty:
            continue
            
        grouped['surge_multiplier'] = grouped['demand_count'].apply(calculate_surge)
        grouped['window_start'] = window_start
        grouped['window_end'] = window_end
        
        conn = sqlite3.connect(DB_PATH)
        grouped.to_sql('hotspots', conn, if_exists='append', index=False)
        
        # Cleanup rows older than 10 minutes to prevent infinite DB growth
        ten_mins_ago = (now - timedelta(minutes=10)).isoformat()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM hotspots WHERE window_start < ?", (ten_mins_ago,))
        conn.commit()
        
        conn.close()
        
        print(f"Processed {len(all_files)} files, inserted {len(grouped)} hotspot records.")
        time.sleep(5)

if __name__ == "__main__":
    process_data()
