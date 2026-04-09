from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os
import requests
from kubernetes import client, config
import logging
from kubernetes.client.rest import ApiException

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO)

REGIONS = ["us-east", "eu-west", "asia-south"]
# We will deploy metrics-service in the default namespace
METRICS_URL = os.getenv("METRICS_URL", "http://metrics-service.default.svc.cluster.local:8001")

# Initialize K8s client
try:
    config.load_incluster_config()
except Exception:
    try:
        config.load_kubeconfig()
    except Exception as e:
        logging.warning(f"Could not load K8s config. Runs without orchestration: {e}")

try:
    apps_v1 = client.AppsV1Api()
    core_v1 = client.CoreV1Api()
except Exception:
    apps_v1 = None
    core_v1 = None

@app.get("/evaluate")
def evaluate():
    metrics = {}
    for r in REGIONS:
        try:
            carbon = requests.get(f"{METRICS_URL}/carbon?region={r}", timeout=2).json().get("carbon_intensity", 500)
            cost = requests.get(f"{METRICS_URL}/cost?region={r}", timeout=2).json().get("cost_score", 50)
            latency = requests.get(f"{METRICS_URL}/latency?region={r}", timeout=2).json().get("latency_ms", 100)
        except Exception as e:
            logging.error(f"Error fetching from {r}: {e}")
            carbon, cost, latency = 500, 50, 100
        
        metrics[r] = {
            "carbon": carbon,
            "cost": cost,
            "latency": latency
        }
    
    scored_regions = []
    for r in REGIONS:
        c = metrics[r]["carbon"]
        co = metrics[r]["cost"]
        l = metrics[r]["latency"]
        # Score = (0.5 * carbon) + (0.3 * cost) + (0.2 * latency)
        # Lower score is considered "best" for low impact
        score = (0.5 * c) + (0.3 * co) + (0.2 * l)
        
        scored_regions.append({
            "region": r,
            "carbon": c,
            "cost": co,
            "latency": l,
            "score": score
        })
    
    # Sort ascending so [0] is lowest score
    scored_regions.sort(key=lambda x: x["score"])
    best_region = scored_regions[0]["region"]
    
    enforce_placement(best_region)
    
    return {
        "best_region": best_region,
        "regions": scored_regions
    }

def enforce_placement(best_namespace):
    if apps_v1 is None or core_v1 is None:
        logging.warning(f"K8s not configured! Skipping deployment move to {best_namespace}.")
        return

    deployment_name = "app-service"
    
    deployment_manifest = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": deployment_name,
            "namespace": best_namespace
        },
        "spec": {
            "replicas": 1,
            "selector": {
                "matchLabels": {
                    "app": "carbon-app"
                }
            },
            "template": {
                "metadata": {
                    "labels": {
                        "app": "carbon-app"
                    }
                },
                "spec": {
                    "containers": [
                        {
                            "name": "app",
                            "image": "app-service:latest", 
                            "imagePullPolicy": "Never", 
                            "env": [
                                {
                                    "name": "REGION",
                                    "value": best_namespace
                                }
                            ],
                            "ports": [
                                {"containerPort": 8000}
                            ]
                        }
                    ]
                }
            }
        }
    }

    service_manifest = {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {
            "name": "app-service-svc",
            "namespace": best_namespace
        },
        "spec": {
            "selector": {
                "app": "carbon-app"
            },
            "ports": [
                {"protocol": "TCP", "port": 80, "targetPort": 8000}
            ],
            "type": "NodePort"
        }
    }
    
    # Ensure deployment in the best namespace
    try:
        apps_v1.read_namespaced_deployment(name=deployment_name, namespace=best_namespace)
        apps_v1.patch_namespaced_deployment(name=deployment_name, namespace=best_namespace, body=deployment_manifest)
        logging.info(f"Updated deployment in {best_namespace}")
    except ApiException as e:
        if e.status == 404:
            apps_v1.create_namespaced_deployment(namespace=best_namespace, body=deployment_manifest)
            logging.info(f"Created deployment in {best_namespace}")
            
    # Ensure service exists in the best namespace
    try:
        core_v1.read_namespaced_service(name="app-service-svc", namespace=best_namespace)
    except ApiException as se:
        if se.status == 404:
            core_v1.create_namespaced_service(namespace=best_namespace, body=service_manifest)

    # Delete from other regions
    for r in REGIONS:
        if r != best_namespace:
            try:
                apps_v1.delete_namespaced_deployment(name=deployment_name, namespace=r)
                logging.info(f"Deleted deployment in {r}")
                core_v1.delete_namespaced_service(name="app-service-svc", namespace=r)
            except ApiException:
                pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
