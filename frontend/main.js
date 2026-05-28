// Initialize the map centered on Hyderabad
const map = L.map('map', {
    zoomControl: false // We'll add it to a different position
}).setView([17.4065, 78.4772], 11);

L.control.zoom({
    position: 'bottomright'
}).addTo(map);

// Add standard colorful OpenStreetMap tile layer
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19
}).addTo(map);

// Initialize heatmap layer
// Configured to look like Uber's surge map
let heatLayer = L.heatLayer([], {
    radius: 40,
    blur: 25,
    maxZoom: 15,
    max: 3.0, // Max surge multiplier
    gradient: {
        0.33: 'blue',
        0.50: 'lime',
        0.70: 'yellow',
        1.00: 'red'
    }
}).addTo(map);

// Layer for surge pricing text markers
let markerLayer = L.layerGroup().addTo(map);

// DOM Elements
const hotspotCountEl = document.getElementById('hotspot-count');
const maxSurgeEl = document.getElementById('max-surge');
const totalDemandEl = document.getElementById('total-demand');

// Chart.js Setup
const ctx = document.getElementById('demandChart').getContext('2d');
let demandChart = new Chart(ctx, {
    type: 'line',
    data: {
        labels: [],
        datasets: [{
            label: 'Citywide Demand',
            data: [],
            borderColor: '#3b82f6',
            backgroundColor: 'rgba(59, 130, 246, 0.1)',
            borderWidth: 2,
            pointRadius: 0,
            fill: true,
            tension: 0.4
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: {
            duration: 0
        },
        plugins: {
            legend: {
                display: false
            }
        },
        scales: {
            x: {
                display: false // Hide X axis labels for cleaner look
            },
            y: {
                beginAtZero: true,
                grid: {
                    color: 'rgba(255, 255, 255, 0.05)'
                },
                ticks: {
                    color: '#8b92a5',
                    precision: 0
                }
            }
        }
    }
});

// Function to fetch data from FastAPI backend
async function fetchHotspotData() {
    try {
        const response = await fetch('http://localhost:8000/api/hotspots');
        if (!response.ok) throw new Error('Network response was not ok');
        const data = await response.json();
        updateDashboard(data);
    } catch (error) {
        console.error("Error fetching data:", error);
    }
}

// Function to fetch demand history
async function fetchDemandHistory() {
    try {
        const response = await fetch('http://localhost:8000/api/demand-history');
        if (!response.ok) throw new Error('Network response was not ok');
        const data = await response.json();
        
        // Extract timestamps and demands
        const labels = data.map(d => {
            const date = new Date(d.timestamp + "Z");
            return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        });
        const demands = data.map(d => d.total_demand);
        
        demandChart.data.labels = labels;
        demandChart.data.datasets[0].data = demands;
        demandChart.update();
    } catch (error) {
        console.error("Error fetching history:", error);
    }
}

// Function to update map and dashboard
function updateDashboard(data) {
    if (!data || data.length === 0) return;

    // Update Metrics
    let maxSurge = 1.0;
    let totalDemand = 0;
    
    // Prepare data for heatmap
    const heatData = [];
    markerLayer.clearLayers();

    data.forEach(point => {
        // Find max surge and total demand
        if (point.surge_multiplier > maxSurge) maxSurge = point.surge_multiplier;
        totalDemand += point.demand_count;

        // Add to heatmap (lat, lon, intensity)
        // Intensity is driven by surge_multiplier
        heatData.push([point.grid_lat, point.grid_lon, point.surge_multiplier]);

        // Add text marker for surge pricing if it's > 1.0
        if (point.surge_multiplier > 1.0) {
            const icon = L.divIcon({
                className: 'surge-label',
                html: `<div style="
                    background: rgba(0,0,0,0.7); 
                    color: white; 
                    padding: 4px 8px; 
                    border-radius: 12px; 
                    font-weight: bold;
                    border: 1px solid rgba(255,255,255,0.2);
                    backdrop-filter: blur(4px);
                    font-size: 12px;
                    text-align: center;
                    width: max-content;
                ">${point.surge_multiplier.toFixed(1)}x</div>`,
                iconSize: [40, 20],
                iconAnchor: [20, 10]
            });
            L.marker([point.grid_lat, point.grid_lon], {icon: icon}).addTo(markerLayer);
        }
    });

    // Update DOM
    hotspotCountEl.textContent = data.length;
    maxSurgeEl.textContent = maxSurge.toFixed(1) + 'x';
    totalDemandEl.textContent = totalDemand;

    // Update visual cue for high surge
    if (maxSurge >= 2.0) {
        maxSurgeEl.style.color = '#ef4444';
        maxSurgeEl.style.textShadow = '0 0 10px rgba(239, 68, 68, 0.5)';
    } else if (maxSurge >= 1.5) {
        maxSurgeEl.style.color = '#eab308';
        maxSurgeEl.style.textShadow = 'none';
    } else {
        maxSurgeEl.style.color = 'var(--text-primary)';
        maxSurgeEl.style.textShadow = 'none';
    }

    // Update Heatmap
    heatLayer.setLatLngs(heatData);
}

// Start polling every 2 seconds
setInterval(() => {
    fetchHotspotData();
    fetchDemandHistory();
}, 2000);

// Initial fetch
fetchHotspotData();
fetchDemandHistory();
