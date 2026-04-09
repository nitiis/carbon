const SCHEDULER_URL = "http://localhost:8002";

document.addEventListener("DOMContentLoaded", () => {
    const triggerBtn = document.getElementById("trigger-schedule");
    const activeRegionName = document.getElementById("active-region-name");
    const appStatus = document.getElementById("app-status");
    const regionsGrid = document.getElementById("regions-grid");

    async function evaluateScheduler() {
        triggerBtn.textContent = "Working...";
        triggerBtn.style.pointerEvents = "none";
        
        try {
            const res = await fetch(`${SCHEDULER_URL}/evaluate`);
            const data = await res.json();
            
            updateUI(data.best_region, data.regions);
        } catch (err) {
            console.error("Error communicating with scheduler", err);
            // In a real scenario, handle error UI here.
            appStatus.textContent = "Error connecting to Scheduler API (Port 8002)";
        } finally {
            triggerBtn.textContent = "Run Scheduler";
            triggerBtn.style.pointerEvents = "auto";
        }
    }

    function updateUI(bestRegion, regions) {
        activeRegionName.textContent = bestRegion;
        appStatus.textContent = "App Deployment Validated";
        
        regionsGrid.innerHTML = "";
        
        regions.forEach(r => {
            const isBest = r.region === bestRegion;
            const card = document.createElement("div");
            card.className = `region-card ${isBest ? 'best-region' : ''}`;
            
            card.innerHTML = `
                <div class="region-title">${r.region}</div>
                <div class="metric-row">
                    <span class="metric-label">Carbon Intensity</span>
                    <span class="metric-value">${r.carbon} gCO2/kWh</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Power Cost Score</span>
                    <span class="metric-value">${r.cost}</span>
                </div>
                <div class="metric-row">
                    <span class="metric-label">Network Latency</span>
                    <span class="metric-value">${r.latency} ms</span>
                </div>
                <div class="total-score">
                    <span>Final Score</span>
                    <span>${r.score.toFixed(2)}</span>
                </div>
            `;
            
            regionsGrid.appendChild(card);
        });
    }

    triggerBtn.addEventListener("click", evaluateScheduler);
    
    // Initial fetch
    evaluateScheduler();
});
