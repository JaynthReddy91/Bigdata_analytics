import time
import json
import random
import os
from datetime import datetime

# Hyderabad Coordinates
LAT_MIN = 17.30
LAT_MAX = 17.55
LON_MIN = 78.30
LON_MAX = 78.60

OUTPUT_DIR = "data/input_stream"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def generate_request(lat_min=LAT_MIN, lat_max=LAT_MAX, lon_min=LON_MIN, lon_max=LON_MAX):
    return {
        "request_id": f"REQ-{random.randint(10000, 99999)}",
        "latitude": round(random.uniform(lat_min, lat_max), 5),
        "longitude": round(random.uniform(lon_min, lon_max), 5),
        "timestamp": datetime.utcnow().isoformat(),
        "user_id": f"U-{random.randint(1, 1000)}"
    }

def simulate_traffic():
    print(f"Starting Uber simulation in Hyderabad...")
    print(f"Writing data to {OUTPUT_DIR}")
    
    batch_num = 0
    event_active = False
    event_batches_left = 0
    event_lat_min, event_lat_max = 0, 0
    event_lon_min, event_lon_max = 0, 0
    
    while True:
        # Check if we should start a new event
        if not event_active and random.random() < 0.05: # 5% chance per batch
            event_active = True
            event_batches_left = random.randint(10, 20)
            
            # Pick a random 0.02 x 0.02 degree area for the event
            base_lat = random.uniform(LAT_MIN, LAT_MAX - 0.02)
            base_lon = random.uniform(LON_MIN, LON_MAX - 0.02)
            event_lat_min = base_lat
            event_lat_max = base_lat + 0.02
            event_lon_min = base_lon
            event_lon_max = base_lon + 0.02
            print(f"*** SPECIAL EVENT STARTED! Spiking demand at [{event_lat_min:.2f}, {event_lon_min:.2f}] for {event_batches_left} batches ***")

        requests = []
        
        # Base background traffic
        num_bg_requests = random.randint(5, 15)
        requests.extend([generate_request() for _ in range(num_bg_requests)])
        
        # Add event traffic
        if event_active:
            num_event_requests = random.randint(20, 50)
            requests.extend([generate_request(event_lat_min, event_lat_max, event_lon_min, event_lon_max) for _ in range(num_event_requests)])
            
            event_batches_left -= 1
            if event_batches_left <= 0:
                event_active = False
                print("*** SPECIAL EVENT ENDED ***")
        
        filename = f"batch_{batch_num}_{int(time.time())}.json"
        filepath = os.path.join(OUTPUT_DIR, filename)
        temp_filepath = filepath + ".tmp"
        
        with open(temp_filepath, 'w') as f:
            for req in requests:
                f.write(json.dumps(req) + "\n")
                
        os.rename(temp_filepath, filepath)
        
        print(f"Generated batch {batch_num} with {len(requests)} requests.")
        batch_num += 1
        
        time.sleep(random.uniform(0.5, 2.0))

if __name__ == "__main__":
    simulate_traffic()
