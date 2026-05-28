import sqlite3
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List

app = FastAPI()

# Add CORS middleware to allow the frontend to access the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_PATH = "db.sqlite"

class HotspotData(BaseModel):
    grid_lat: float
    grid_lon: float
    demand_count: int
    surge_multiplier: float

class DemandHistory(BaseModel):
    timestamp: str
    total_demand: int

@app.get("/api/demand-history", response_model=List[DemandHistory])
def get_demand_history():
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get the total demand per window, ordered chronologically
        query = """
            SELECT window_start as timestamp, SUM(demand_count) as total_demand
            FROM hotspots
            GROUP BY window_start
            ORDER BY window_start DESC
            LIMIT 20
        """
        cursor.execute(query)
        rows = cursor.fetchall()
        conn.close()
        
        result = []
        # Return in ascending order for the chart
        for row in reversed(rows):
            result.append({
                "timestamp": row["timestamp"],
                "total_demand": row["total_demand"]
            })
        return result
    except Exception as e:
        print(f"Error querying db: {e}")
        return []

@app.get("/api/hotspots", response_model=List[HotspotData])
def get_hotspots():
    """
    Returns the latest hotspot data.
    In a real app, we'd query by the most recent window_end.
    Here we query all active hotspots within the last minute or just the latest entries per grid.
    Since SQLite doesn't have an easy distinct by without complex subqueries, 
    we group by grid to get the max ID (latest entry).
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get the latest entry for each grid location within the last 2 minutes
        query = """
            SELECT grid_lat, grid_lon, demand_count, surge_multiplier 
            FROM hotspots 
            WHERE window_start >= datetime('now', '-2 minute')
            AND id IN (
                SELECT MAX(id) 
                FROM hotspots 
                GROUP BY grid_lat, grid_lon
            )
            AND demand_count > 0
        """
        cursor.execute(query)
        rows = cursor.fetchall()
        conn.close()
        
        result = []
        for row in rows:
            result.append({
                "grid_lat": row["grid_lat"],
                "grid_lon": row["grid_lon"],
                "demand_count": row["demand_count"],
                "surge_multiplier": row["surge_multiplier"]
            })
        return result
    except Exception as e:
        print(f"Error querying db: {e}")
        return []

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
