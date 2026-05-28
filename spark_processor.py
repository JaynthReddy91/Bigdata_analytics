import os

# Dynamically fix misconfigured environment variables if they end with '\bin' or '/bin'
for var in ['JAVA_HOME', 'HADOOP_HOME']:
    if var in os.environ:
        val = os.environ[var]
        if val.lower().endswith('\\bin') or val.lower().endswith('/bin') or val.lower().endswith('\\bin\\') or val.lower().endswith('/bin/'):
            # Strip the 'bin' part
            parts = val.rstrip('\\/').replace('/', '\\').split('\\')
            if parts[-1].lower() == 'bin':
                corrected = '\\'.join(parts[:-1])
                os.environ[var] = corrected
                print(f"Corrected {var} from '{val}' to '{corrected}'")

import sqlite3
import pandas as pd
from pyspark.sql import SparkSession
from pyspark.sql.functions import col, from_json, window, round
from pyspark.sql.types import StructType, StructField, StringType, DoubleType, TimestampType

# Define schema for the incoming JSON data
SCHEMA = StructType([
    StructField("request_id", StringType(), True),
    StructField("latitude", DoubleType(), True),
    StructField("longitude", DoubleType(), True),
    StructField("timestamp", TimestampType(), True),
    StructField("user_id", StringType(), True)
])

INPUT_DIR = "data/input_stream"
DB_PATH = "db.sqlite"

# Ensure the database and table exist
def init_db():
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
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
    """
    Simple surge pricing logic:
    Base multiplier is 1.0. Increases by 0.1 for every 5 requests above a threshold (e.g., 5).
    Max surge is 3.0.
    """
    base = 1.0
    if demand_count > 5:
        base += ((demand_count - 5) // 5) * 0.2
    return min(base, 3.0)

def process_batch(df, epoch_id):
    """
    Process each micro-batch and save to SQLite.
    """
    # Convert PySpark DataFrame to Pandas DataFrame for easy SQLite insertion
    pdf = df.toPandas()
    
    if pdf.empty:
        return
        
    # Calculate surge for each row
    pdf['surge_multiplier'] = pdf['demand_count'].apply(calculate_surge)
    
    # Clean up timestamp columns to string format for SQLite
    pdf['window_start'] = pdf['window'].apply(lambda x: x['start'].isoformat() if x else None)
    pdf['window_end'] = pdf['window'].apply(lambda x: x['end'].isoformat() if x else None)
    pdf.drop(columns=['window'], inplace=True)
    
    # Save to SQLite
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    pdf.to_sql('hotspots', conn, if_exists='append', index=False)
    conn.close()
    print(f"Batch {epoch_id} processed: inserted {len(pdf)} rows.")

def start_streaming():
    init_db()
    
    spark = SparkSession.builder \
        .appName("UberHotspotDetection") \
        .master("local[*]") \
        .getOrCreate()
        
    spark.sparkContext.setLogLevel("ERROR")
    
    print(f"Listening for data in {INPUT_DIR}...")
    
    # Read streaming data from JSON files
    raw_stream = spark.readStream \
        .schema(SCHEMA) \
        .json(INPUT_DIR)
        
    # Process data:
    # 1. Round lat/lon to 2 decimal places to create "grids" or "zones" (approx 1km x 1km)
    # 2. Group by grid and a 30-second time window
    # 3. Count requests
    processed_stream = raw_stream \
        .withColumn("grid_lat", round(col("latitude"), 2)) \
        .withColumn("grid_lon", round(col("longitude"), 2)) \
        .withWatermark("timestamp", "1 minute") \
        .groupBy(
            window(col("timestamp"), "30 seconds", "15 seconds"),
            col("grid_lat"),
            col("grid_lon")
        ).count().withColumnRenamed("count", "demand_count")
        
    # Write stream to SQLite using foreachBatch
    query = processed_stream.writeStream \
        .outputMode("update") \
        .foreachBatch(process_batch) \
        .start()
        
    query.awaitTermination()

if __name__ == "__main__":
    start_streaming()
