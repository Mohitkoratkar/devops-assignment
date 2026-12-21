# DevOps Assignment - Containerized Flask Application

An end-to-end DevOps implementation for a small HTTP service using Python Flask, Docker, GitHub Actions and Kubernetes (Minikube), with a documented AWS deployment approach using Amazon ECR and EC2.

**Author:** Mohit Koratkar  
**Repository:** [Mohitkoratkar/devops-assignment](https://github.com/Mohitkoratkar/devops-assignment)  
**CI workflow:** [DevOps CI Pipeline](https://github.com/Mohitkoratkar/devops-assignment/actions/workflows/ci.yml)

## Overview

The application exposes a home endpoint and a health-check endpoint, supports environment-based configuration, and includes automated tests. It runs locally, in a non-root Docker container, and on a local Kubernetes cluster with two replicas, a Service, ConfigMap, readiness probe and liveness probe.

The AWS deployment is a **documented implementation approach**, not a provisioned cloud environment. The existing GitHub Actions pipeline performs continuous integration (testing and image building); AWS image publishing and deployment are proposed extensions.

## Architecture

```mermaid
flowchart LR
    Dev[Developer] -->|Git push| GitHub[GitHub repository]
    GitHub --> CI[GitHub Actions]
    CI --> Test[Pytest]
    Test -->|Tests pass| Build[Docker image build]
    Test -->|Tests fail| Stop[CI fails]
    subgraph Local[Local verification]
        Docker[Docker container]
        Minikube[Minikube Service and 2 Pods]
    end
    Code[Local source code] --> LocalBuild[Local Docker image]
    LocalBuild --> Docker
    LocalBuild --> Minikube
    subgraph Proposed[Proposed AWS deployment]
        ECR[Amazon ECR] --> EC2[EC2 with Docker]
        EC2 --> App[HTTP application]
        EC2 --> CW[CloudWatch]
    end
    Build -. Proposed image publishing .-> ECR
```

## Technology stack

| Component | Technology |
| --- | --- |
| Application | Python 3.12, Flask |
| Automated tests | Pytest |
| Containers | Docker |
| Continuous integration | GitHub Actions |
| Local Kubernetes | Minikube, kubectl |
| Proposed cloud runtime | AWS EC2 with Docker |
| Proposed image registry and logging | Amazon ECR, CloudWatch |

## Repository structure

```text
devops-assignment/
├── .github/
│   └── workflows/
│       └── ci.yml
├── app/
│   └── app.py
├── tests/
│   └── test_app.py
├── k8s/
│   ├── configmap.yaml
│   ├── deployment.yaml
│   └── service.yaml
├── docs/
│   ├── aws-deployment.md
│   └── linux-networking.md
├── .dockerignore
├── .gitignore
├── Dockerfile
├── requirements.txt
└── README.md
```

## Prerequisites

- Git
- Python 3.12 recommended, with pip
- Docker Desktop (Windows, Linux containers) or Docker Engine (Linux)
- kubectl
- Minikube with Docker driver
- Internet access to install packages and download base images

An AWS account is not needed for local execution. Commands below use Windows PowerShell unless otherwise indicated.

## 1. Clone the repository

```powershell
git clone https://github.com/Mohitkoratkar/devops-assignment.git
cd devops-assignment
```

Run subsequent project commands from this repository root.

## 2. Run the application locally

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:APP_NAME="Payplex DevOps Application"
$env:PORT="5000"
python app/app.py
```

For Linux/macOS, activate the virtual environment with `source venv/bin/activate` and set environment variables using `export APP_NAME="Payplex DevOps Application"` and `export PORT=5000`.

If PowerShell blocks the activation script, run the virtual environment's Python directly (for example, `.\venv\Scripts\python.exe -m pip install -r requirements.txt` and `.\venv\Scripts\python.exe app/app.py`).

Use another terminal or a browser to test:

```powershell
curl.exe -i http://localhost:5000/
curl.exe -i http://localhost:5000/health
```

| Endpoint | Expected response |
| --- | --- |
| GET / | HTTP 200 with a welcome message, application name and running status |
| GET /health | HTTP 200 with JSON `{"status":"healthy"}` |

Configuration:

| Variable | Purpose | Default application value |
| --- | --- | --- |
| APP_NAME | Application display name | DevOps Assignment App |
| PORT | Flask listening port | 5000 |

The Flask server binds to `0.0.0.0` to accept traffic arriving through container networking. The development server is used only for this demonstration.

## 3. Run automated tests

In the virtual environment, from the repository root:

```powershell
python -m pytest -v
```

The tests cover the home and health endpoints and should complete successfully. An assertion failure returns a non-zero exit status and fails the CI workflow.

## 4. Build and run with Docker

Start Docker Desktop or Docker Engine and verify it is running.

```powershell
docker version
docker build -t devops-assignment:v1 .
docker images devops-assignment
docker run -d --name devops-app -p 8080:5000 -e APP_NAME="Payplex Docker Application" -e PORT=5000 devops-assignment:v1
docker ps
```

If a container named `devops-app` already exists, reuse it with `docker start devops-app`, or remove it after stopping it if you need to replace its configuration.

```powershell
curl.exe -i http://localhost:8080/
curl.exe -i http://localhost:8080/health
docker logs --tail 20 devops-app
docker exec devops-app whoami
docker stats --no-stream devops-app
docker port devops-app
```

Expected user: `appuser`. Host port 8080 forwards requests to container port 5000. The Dockerfile uses a slim Python base image, and the .dockerignore excludes unnecessary local and sensitive files.

## 5. Continuous integration with GitHub Actions

The workflow is defined in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) and runs on pushes to main, pull requests targeting main, and manual dispatch.

1. Check out repository source code.
2. Set up Python and install dependencies.
3. Run automated tests.
4. Build the Docker image if tests pass.
5. Verify the image build.

The workflow is marked failed if testing or image building fails. Images built on the hosted runner are ephemeral; ECR publishing is not part of the implemented CI workflow.

Open the [Actions tab](https://github.com/Mohitkoratkar/devops-assignment/actions) to inspect the latest workflow and logs. The run history includes a failed workflow followed by successful workflows, demonstrating that failed checks are visible and recoverable.

## 6. Deploy to Kubernetes using Minikube

With Docker running, start Minikube and ensure kubectl targets it:

```powershell
minikube start --driver=docker
minikube status
kubectl config use-context minikube
kubectl get nodes
```

Build the local image if not already built, then load it into Minikube:

```powershell
docker build -t devops-assignment:v1 .
minikube image load devops-assignment:v1
minikube image ls
```

Apply the manifests:

```powershell
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl rollout status deployment/devops-deployment --timeout=120s
kubectl get deployments
kubectl get pods -o wide
kubectl get svc devops-service
kubectl get configmap devops-config
```

The expected deployment status is 2/2 ready replicas. The ConfigMap supplies non-sensitive environment variables. The readiness probe controls Service traffic eligibility; repeated liveness probe failures trigger a container restart. Both use /health.

| Service setting | Port |
| --- | --- |
| NodePort | 30080 |
| Service port | 80 |
| Target/container port | 5000 |

Access the service on Windows:

```powershell
minikube service devops-service --url
```

Open the printed URL and append /health to test the health endpoint. Keep the terminal running while accessing the tunnel. Alternatively, use:

```powershell
kubectl port-forward service/devops-service 9090:80
```

Then test from another terminal:

```powershell
curl.exe -i http://localhost:9090/
curl.exe -i http://localhost:9090/health
```

Inspect runtime configuration and logs:

```powershell
kubectl exec deployment/devops-deployment -- printenv APP_NAME PORT
kubectl describe pods -l app=devops-app
kubectl logs -l app=devops-app --tail=20
kubectl get endpointslices -l kubernetes.io/service-name=devops-service
```

To demonstrate self-healing in this local cluster, delete one application Pod using its actual name from `kubectl get pods`, then watch `kubectl get pods -w`. The controller creates a replacement Pod. Two Pods on one Minikube node demonstrate replica recovery, not node-level high availability.

## 7. AWS deployment approach

The proposed deployment flow is GitHub to GitHub Actions, Docker image to a private Amazon ECR repository, and ECR to an Amazon EC2 instance running Docker.

GitHub Actions would use AWS IAM OIDC authentication to publish versioned images. EC2 would use its own IAM role to pull the image, map host port 80 to container port 5000, and publish container logs to CloudWatch. VPC routing and a Security Group would control connectivity.

See [AWS deployment approach and architecture diagram](docs/aws-deployment.md) for the full design and proposed implementation commands.

## 8. Linux, networking and troubleshooting

See [Linux and networking operations guide](docs/linux-networking.md) for resource monitoring, processes, ports, IP addresses, routing, TCP/HTTP, Docker and Kubernetes logs, and AWS Security Groups.

Common verification commands:

| Component | Command |
| --- | --- |
| Docker | `docker ps -a`, `docker logs devops-app`, `docker port devops-app` |
| Kubernetes | `kubectl get pods -o wide`, `kubectl describe pods -l app=devops-app` |
| Kubernetes logs | `kubectl logs -l app=devops-app --tail=20` |
| Kubernetes events | `kubectl get events --sort-by=.lastTimestamp` |
| HTTP | `curl.exe -i http://localhost:8080/health` |
| Linux host | `top`, `free -h`, `df -h`, `ss -lntp`, `ip route` |

If Kubernetes reports ErrImageNeverPull, confirm that the image tag matches the manifest and load the local image using Minikube.

## 9. Cleanup

Stop the Flask server or port-forward with Ctrl+C. To remove only the resources created by this assignment:

```powershell
docker stop devops-app
docker rm devops-app
kubectl delete -f k8s/
minikube stop
```

Cleanup is optional and should be performed after evidence capture and demonstration.

## Security and scope

- Non-root container execution.
- No passwords, access tokens or private keys should be committed.
- ConfigMap is used for non-sensitive configuration only.
- Proposed AWS access uses IAM roles rather than hard-coded credentials.
- The local implementation is designed for demonstration; production deployment would require a production WSGI server, HTTPS, a hardened network and additional availability controls.
