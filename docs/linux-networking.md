# Linux and Networking Operations Guide

## 1. Overview

This guide describes the commands and networking concepts used to operate and troubleshoot the containerized Python Flask application. The application exposes `GET /` and `GET /health`, listens on TCP port 5000, and is deployed locally using Docker and Minikube. EC2 deployment is a proposed approach, not a verified cloud deployment.

Linux commands below are intended for a Linux host, such as an Amazon Linux EC2 instance or a WSL distribution. Docker and kubectl commands can also be executed from Windows PowerShell when the relevant tools and cluster are available. Some Linux utilities may require installation or elevated privileges.

## 2. CPU, Memory and Disk Monitoring

| Command | Purpose |
|---|---|
| `lscpu` | Display CPU architecture and core information. |
| `top` | Monitor CPU, memory and processes interactively. |
| `uptime` | Display uptime and system load averages. |
| `free -h` | Display memory and swap usage in readable units. |
| `vmstat 1 5` | Sample CPU, memory and system activity. |
| `df -h` | Check filesystem capacity and free space. |
| `du -sh /var/log` | Estimate disk space used by system logs. |
| `lsblk` | Display block devices and partitions. |
| `docker stats --no-stream devops-app` | Inspect application container CPU and memory usage. |
| `docker system df` | Inspect Docker storage usage. |

If the application responds slowly, check CPU load, available memory and disk space before investigating application logs. Load average is not a CPU percentage. The available memory column in `free -h` is generally more useful than free memory alone.

For Kubernetes resource usage, enable the Minikube metrics server if needed and wait until metrics are available:

```bash
minikube addons enable metrics-server
kubectl top nodes
kubectl top pods
```

## 3. Running Processes and Services

```bash
ps aux
pgrep -af 'python.*app.py'
top
sudo systemctl status docker
```

`ps` provides a process snapshot, `pgrep` searches processes, and `systemctl` checks system services on a systemd-based Linux host.

For the Docker application:

```bash
docker ps
docker ps -a
docker top devops-app
docker inspect devops-app
```

For Kubernetes:

```bash
kubectl get deployments
kubectl get pods -o wide
kubectl describe deployment devops-deployment
```

The Deployment maintains two desired replicas. A failed or deleted Pod can be replaced by Kubernetes. Both replicas in the local single-node Minikube cluster share the same node, so this does not provide node-level high availability.

## 4. Listening Ports

```bash
sudo ss -lntp
sudo ss -lntp 'sport = :80'
sudo lsof -iTCP:80 -sTCP:LISTEN
```

`ss -lntp` displays listening TCP sockets, numeric addresses and process information. `lsof` can identify processes using a port. On the proposed EC2 host, port 80 is published by Docker; depending on Docker's networking implementation, published ports may be implemented by NAT rather than a visible listening process.

Verify Docker port publishing directly:

```bash
docker port devops-app
```

On the local Docker host, the expected mapping is `8080 -> 5000`. On the proposed EC2 host it is `80 -> 5000`.

## 5. Network Interfaces, Routes and Connectivity

| Command | Purpose |
|---|---|
| `ip addr show` | Display interface IP addresses. |
| `ip link show` | Display interface state. |
| `ip route show` | Display routing table and default gateway. |
| `ip route get 1.1.1.1` | Identify the route used for a destination. |
| `ping -c 4 1.1.1.1` | Test ICMP reachability. |
| `getent hosts example.com` | Test hostname resolution. |
| `curl -i http://localhost:8080/health` | Test local Docker HTTP health endpoint. |

A failed ping does not necessarily mean HTTP is unavailable, because ICMP may be blocked. Use curl to test the actual application protocol.

Docker and Kubernetes networking can be inspected using:

```bash
docker network ls
docker network inspect bridge
kubectl get pods -o wide
kubectl get svc devops-service
kubectl get endpointslices -l kubernetes.io/service-name=devops-service
```

## 6. Application Logs

### Linux system logs

```bash
sudo journalctl -u docker -n 50 --no-pager
sudo journalctl -u docker -f
```

These commands inspect Docker daemon logs on a systemd-based Linux host, rather than the Flask application's own logs.

### Docker application logs

```bash
docker logs --tail 50 devops-app
docker logs -f devops-app
```

Flask writes request and diagnostic messages to standard output and standard error, which Docker captures using its configured logging driver.

### Kubernetes application logs

```bash
kubectl logs -l app=devops-app --tail=50 --prefix=true
kubectl describe pods -l app=devops-app
kubectl get events --sort-by=.lastTimestamp
```

For a restarted container, replace `POD_NAME` with its actual name:

```bash
kubectl logs POD_NAME --previous
```

In the proposed AWS architecture, the Docker awslogs driver forwards container logs to CloudWatch Logs under `/devops-assignment/application`. EC2 standard metrics and optional CloudWatch Agent metrics support infrastructure monitoring.

## 7. 127.0.0.1 vs 0.0.0.0

| Address | Meaning |
|---|---|
| `127.0.0.1` | IPv4 loopback address, accessible within the same network namespace. |
| `0.0.0.0` | Wildcard bind address, listening on all available IPv4 interfaces. |

The Flask application uses:

```python
app.run(host="0.0.0.0", port=PORT)
```

Binding to `0.0.0.0` allows requests arriving through the container network interface to reach Flask. Binding only to `127.0.0.1` inside a container would normally prevent requests arriving through Docker port publishing or a Kubernetes Service from reaching it.

`0.0.0.0` is a bind address, not the destination URL users should enter. Users connect to localhost, a reachable IP address or a hostname. Binding to all interfaces does not itself configure firewalls or grant public access.

## 8. Public IP vs Private IP

| Public IP | Private IP |
|---|---|
| Globally routable address, subject to routing and firewall rules. | Used for internal networking and not directly routable on the public internet. |
| Proposed EC2 public IPv4 provides external application access. | EC2 private IPv4 supports internal VPC communication. |
| External clients can connect when access is permitted. | External access requires an appropriate gateway, proxy or other connectivity mechanism. |

RFC 1918 private IPv4 ranges are `10.0.0.0/8`, `172.16.0.0/12` and `192.168.0.0/16`.

The proposed VPC uses `10.0.0.0/16` with a public subnet of `10.0.1.0/24`. The EC2 instance requires a public IPv4 address, a route to an Internet Gateway and suitable Security Group rules for direct internet access.

## 9. Host Port vs Container Port

The local Docker container is started using:

```bash
docker run -d --name devops-app -p 8080:5000 -e APP_NAME="Payplex Docker Application" devops-assignment:v1
```

- Host port 8080: port used by clients on the Docker host.
- Container port 5000: port on which Flask listens inside the container.
- Docker forwards traffic from the published host port to the container port.
- `EXPOSE 5000` documents the intended container port but does not publish it automatically.

```mermaid
flowchart LR
    U[Browser] --> H[Host port 8080]
    H --> C[Container port 5000]
    C --> A[Flask application]
```

| Environment | Client access | Application port |
|---|---|---|
| Local Flask | localhost:5000 | 5000 |
| Local Docker | localhost:8080 | 5000 |
| Kubernetes | NodePort 30080 via Minikube service access | 5000 |
| Proposed AWS EC2 | EC2 public IP, port 80 | 5000 |

The Kubernetes Service uses port 80, targetPort 5000 and nodePort 30080. On Windows with the Minikube Docker driver, `minikube service devops-service --url` provides an accessible URL that may use a different local port. Keep that terminal running.

## 10. Basic TCP and HTTP Concepts

TCP is a transport-layer protocol that provides reliable, ordered delivery of bytes. A TCP connection is normally established using the SYN, SYN-ACK and ACK three-way handshake.

HTTP is an application-layer request-response protocol. Our Flask application receives HTTP GET requests and returns JSON responses. HTTP typically uses TCP port 80, while HTTPS commonly uses TCP port 443 and TLS encryption.

| HTTP status | Meaning |
|---|---|
| 200 | Request succeeded. |
| 404 | Requested resource was not found. |
| 500 | Internal server error. |
| 503 | Service unavailable. |

Test the local Docker endpoints:

```bash
curl -i http://localhost:8080/
curl -i http://localhost:8080/health
```

Expected health response: HTTP 200 with `{"status":"healthy"}`.

The Kubernetes readiness probe uses `/health` to determine whether a Pod should receive Service traffic. Repeated liveness probe failures trigger a container restart. This simple health endpoint checks application responsiveness, not external dependencies.

## 11. AWS Security Groups

A Security Group is a stateful virtual firewall associated with network interfaces. It controls allowed inbound and outbound traffic. Response traffic for permitted connections is automatically allowed.

Proposed EC2 inbound rules:

| Protocol | Port | Source | Purpose |
|---|---|---|---|
| TCP | 22 | Administrator public IP/32 | Restricted SSH administration. |
| TCP | 80 | 0.0.0.0/0 | Public HTTP demonstration. |

Outbound connectivity permits package installation and access to ECR and CloudWatch. Port 5000 does not need a public inbound rule because Docker publishes host port 80 to container port 5000.

For production, use HTTPS through an Application Load Balancer, restrict backend access to the load balancer Security Group, and consider Systems Manager instead of public SSH. The proposed single-instance HTTP architecture is for demonstration only.

## 12. Practical Troubleshooting Workflow

If the local Docker application is inaccessible:

```bash
docker ps -a
docker port devops-app
docker logs --tail 50 devops-app
curl -i http://localhost:8080/health
```

If the Kubernetes application is inaccessible:

```bash
minikube status
kubectl get pods -o wide
kubectl get svc devops-service
kubectl describe pods -l app=devops-app
kubectl logs -l app=devops-app --tail=50
kubectl get endpointslices -l kubernetes.io/service-name=devops-service
minikube service devops-service --url
```

Alternatively, use `kubectl port-forward service/devops-service 9090:80` and test `http://localhost:9090/health` from another terminal.

For a future EC2 deployment, verify instance status, public IP, subnet route table, Internet Gateway, Security Group, Docker port mapping and application logs. Test `curl -i http://localhost/health` on EC2 before testing external access.

| Symptom | Possible cause | Diagnostic action |
|---|---|---|
| Connection refused | Application stopped or incorrect port | Check container status and port mapping. |
| Connection timeout | Firewall, routing or network issue | Check routes, Security Groups and connectivity. |
| HTTP 404 | Incorrect endpoint | Verify request path. |
| HTTP 500 | Application error | Inspect application logs. |
| ErrImageNeverPull | Image missing from Minikube | Load `devops-assignment:v1` into Minikube. |
| Pod not ready | Probe failure or startup issue | Describe Pod and inspect logs. |
| High resource utilization | CPU or memory pressure | Check top, free and docker stats. |

## 13. Conclusion

Linux monitoring commands, Docker and Kubernetes diagnostics, TCP/HTTP fundamentals and AWS networking controls provide a systematic approach to operating the Flask application. These techniques help identify resource bottlenecks, application failures and connectivity problems while maintaining secure access.
