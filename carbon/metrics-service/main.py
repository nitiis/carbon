from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import random

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

carbon_data = {
    "us-east": 400,
    "eu-west": 150,
    "asia-south": 600
}

cost_data = {
    "us-east": 20,
    "eu-west": 30,
    "asia-south": 10
}

@app.get("/carbon")
def get_carbon(region: str):
    return {"region": region, "carbon_intensity": carbon_data.get(region, 500)}

@app.get("/cost")
def get_cost(region: str):
    return {"region": region, "cost_score": cost_data.get(region, 50)}

@app.get("/latency")
def get_latency(region: str):
    # Random latency between 20ms and 200ms
    return {"region": region, "latency_ms": random.randint(20, 200)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
