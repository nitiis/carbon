import os
from fastapi import FastAPI

app = FastAPI()

# Namespace often serves as region in this scenario. We can pass REGION via env.
REGION = os.getenv("REGION", "unknown")

@app.get("/")
def read_root():
    return {"message": f"Hello from {REGION}"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
