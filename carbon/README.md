# Carbon-Aware K8s Scheduler

This project demonstrates a carbon-aware workload scheduler running on Kubernetes.

## Prerequisites
- Docker
- Minikube (or Kind)
- Kubeconfig properly set up

## Setup Instructions

### 1. Start Minikube
```bash
minikube start
# Configure docker env so images build directly into minikube
@FOR /f "tokens=*" %i IN ('minikube -p minikube docker-env --shell cmd') DO @%i
```
*(On powershell: `minikube docker-env | Invoke-Expression`)*

### 2. Build Docker Images
Run these commands from the `carbon` project root where this README is located. Ensure your terminal is tied to the minikube docker daemon.

```bash
# Build App Service
cd app-service
docker build -t app-service:latest .
cd ..

# Build Metrics Service
cd metrics-service
docker build -t metrics-service:latest .
cd ..

# Build Scheduler Service
cd scheduler
docker build -t scheduler-svc:latest .
cd ..
```

### 3. Apply Kubernetes Manifests
```bash
kubectl apply -f k8s/namespaces.yaml
kubectl apply -f k8s/rbac.yaml
kubectl apply -f k8s/metrics-service.yaml
kubectl apply -f k8s/scheduler.yaml
```

### 4. Port Forward the Scheduler
To allow the local Dashboard to connect to the scheduler:
```bash
kubectl port-forward svc/scheduler-svc 8002:80 -n default
```
*(Keep this running in a separate terminal)*

### 5. Open the Dashboard
- Simply navigate to the `dashboard` folder.
- Double click `index.html` to open it in your web browser.
- Click "Run Scheduler" to see the active region dynamically determined based on carbon, cost, and latency metrics!

### How it Works
1. When you hit the Scheduler API (via dashboard), K8s Python Client queries the `metrics-service`.
2. A score is derived per region: `score = (0.5 * low carbon) + (0.3 * low cost) + (0.2 * low latency)`.
3. The K8s Client deploys (or updates) `app-service` to the winning region's namespace and deletes it from all other region namespaces.
