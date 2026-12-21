
# AWS Deployment Approach

## 1. Overview

This document describes the proposed deployment of the
containerized Flask application on Amazon Web Services (AWS).

The application has been developed and tested locally using
Python Flask, Pytest, Docker, GitHub Actions and Minikube.

The AWS deployment described here is a proposed implementation
and has not been provisioned as part of the local assignment.

## 2. AWS Runtime Selection

Selected runtime: Amazon EC2 with Docker.

EC2 was selected because it provides a simple and flexible
environment for running containerized applications without
introducing additional container orchestration complexity.

It provides control over the operating system, Docker runtime,
network configuration and application deployment process.

## 3. AWS Architecture

```mermaid
flowchart TD
    A[Developer] -->|Git Push| B[GitHub Repository]
    B --> C[GitHub Actions]
    C --> D[Install Dependencies]
    D --> E[Run Automated Tests]
    E --> F[Build Docker Image]

    subgraph AWS[AWS Cloud - ap-south-1]
        IAM[IAM Roles and Policies]
        ECR[Amazon ECR]

        subgraph VPC[Amazon VPC]
            IGW[Internet Gateway]

            subgraph SUBNET[Public Subnet]
                SG[Security Group]

                subgraph EC2[Amazon EC2]
                    Docker[Docker Engine]
                    App[Flask Container - Port 5000]
                    Docker --> App
                end

                SG -->|HTTP Port 80| Docker
            end

            IGW --> SG
        end

        CW[Amazon CloudWatch]
        ECR -->|Pull Docker Image| Docker
        IAM -.-> ECR
        IAM -.-> EC2
        App -->|Application Logs| CW
        EC2 -->|Instance Metrics| CW
    end

    F -->|Authenticate using OIDC| IAM
    F -->|Push Docker Image| ECR
    User[End User] -->|HTTP Request| IGW
```

## 4. Deployment Workflow

1. Developer pushes application code to GitHub.
2. GitHub Actions checks out the source code.
3. Python dependencies are installed.
4. Automated tests are executed using Pytest.
5. A Docker image is built if all tests pass.
6. GitHub Actions authenticates with AWS using OIDC.
7. The Docker image is tagged and pushed to Amazon ECR.
8. The EC2 instance authenticates with ECR using its IAM role.
9. The Docker image is pulled and started on EC2.
10. Users access the application through the EC2 public IP.
11. CloudWatch collects application logs and instance metrics.

## 5. AWS Infrastructure Configuration

| Resource | Proposed Configuration |
|----------|------------------------|
| AWS Region | ap-south-1 (Mumbai) |
| VPC CIDR | 10.0.0.0/16 |
| Public Subnet | 10.0.1.0/24 |
| Operating System | Amazon Linux 2023 |
| EC2 Instance Type | t3.micro |
| ECR Repository | devops-assignment |
| Container Runtime | Docker |
| Host Port | 80 |
| Container Port | 5000 |
| Health Endpoint | /health |

The instance type is suitable as a starting point for a
lightweight demonstration application.

## 6. IAM Configuration

Two separate IAM roles are recommended.

### GitHub Actions IAM Role

Configure GitHub as an OpenID Connect (OIDC) identity provider.

The role trust policy should restrict access to the intended
GitHub repository and main branch.

The role requires the following ECR permissions:

- ecr:GetAuthorizationToken
- ecr:BatchCheckLayerAvailability
- ecr:InitiateLayerUpload
- ecr:UploadLayerPart
- ecr:CompleteLayerUpload
- ecr:PutImage

GetAuthorizationToken requires Resource "*".
Other permissions should be restricted to the project
ECR repository ARN.

OIDC avoids storing permanent AWS access keys in GitHub.

### EC2 IAM Role

Create an IAM role trusted by the EC2 service and attach it
to the EC2 instance using an instance profile.

Attach the following managed policies:

- AmazonEC2ContainerRegistryReadOnly
- CloudWatchAgentServerPolicy

These permissions allow the instance to pull images from ECR
and publish monitoring data and logs to CloudWatch.

## 7. VPC and Networking Configuration

Create a custom VPC with CIDR block 10.0.0.0/16.

Create a public subnet with CIDR block 10.0.1.0/24.

Attach an Internet Gateway to the VPC.

Configure the public subnet route table:

| Destination | Target |
|-------------|--------|
| 10.0.0.0/16 | Local |
| 0.0.0.0/0 | Internet Gateway |

Launch the EC2 instance in the public subnet with a public
IPv4 address.

Outbound internet connectivity allows the instance to install
packages and communicate with Amazon ECR and CloudWatch.

## 8. Security Group Configuration

Configure the EC2 Security Group as follows:

| Type | Port | Source |
|------|------|--------|
| SSH | 22 | Administrator IP/32 |
| HTTP | 80 | 0.0.0.0/0 |

Allow outbound traffic for package installation and
communication with AWS services.

Port 5000 does not need to be publicly accessible because
Docker maps host port 80 to container port 5000.

SSH access should never be opened to all IP addresses
unless specifically required for a controlled temporary test.

## 9. Create Amazon ECR Repository

Create a private ECR repository using the AWS Console or CLI.

```bash
aws ecr create-repository \
  --repository-name devops-assignment \
  --region ap-south-1 \
  --image-scanning-configuration scanOnPush=true \
  --image-tag-mutability IMMUTABLE
```

Example repository URI:

```text
ACCOUNT_ID.dkr.ecr.ap-south-1.amazonaws.com/devops-assignment
```

Amazon ECR stores versioned Docker images that can be pulled
by authorized AWS workloads.

## 10. Push Docker Image to Amazon ECR

After configuring AWS authentication, execute:

```bash
AWS_REGION=ap-south-1

AWS_ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account --output text)

ECR_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

IMAGE_TAG=$(git rev-parse --short HEAD)

aws ecr get-login-password --region "$AWS_REGION" | \
docker login --username AWS --password-stdin "$ECR_URI"

docker build -t devops-assignment:v1 .

docker tag devops-assignment:v1 \
  "$ECR_URI/devops-assignment:$IMAGE_TAG"

docker push "$ECR_URI/devops-assignment:$IMAGE_TAG"
```

Each image is tagged using its Git commit identifier.

This improves traceability and supports deployment rollback.

## 11. GitHub Actions Integration

The existing CI pipeline installs dependencies, runs tests
and builds the Docker image.

For AWS deployment, the workflow can be extended with an
additional ECR publishing job that runs only after successful
testing and image building.

The publishing job should run only for pushes to main.

The job should:

1. Checkout the source code.
2. Assume the AWS IAM role using GitHub OIDC.
3. Authenticate with Amazon ECR.
4. Build the Docker image.
5. Tag the image using the Git commit SHA.
6. Push the image to the ECR repository.

The workflow requires:

```yaml
permissions:
  contents: read
  id-token: write
```

Recommended GitHub Actions integrations:

- aws-actions/configure-aws-credentials
- aws-actions/amazon-ecr-login

The AWS role ARN and region can be stored as GitHub
repository variables.

No permanent AWS access keys should be committed or stored
in the application repository.

The existing CI workflow remains independent of AWS access
so that local assignment verification works without an
AWS account.

## 12. Launch and Configure EC2

Launch an Amazon Linux 2023 EC2 instance in the public subnet.

Attach the configured Security Group and EC2 IAM role.

Connect to the instance using SSH.

Install Docker:

```bash
sudo dnf update -y
sudo dnf install docker -y
sudo systemctl enable --now docker
```

Verify Docker and AWS CLI:

```bash
sudo docker --version
aws --version
aws sts get-caller-identity
```

Amazon Linux 2023 standard AMIs generally include AWS CLI.
Install AWS CLI v2 if it is unavailable.

## 13. Pull Docker Image from ECR

Configure the required values:

```bash
AWS_REGION=ap-south-1

AWS_ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account --output text)

ECR_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"

IMAGE_TAG=REPLACE_WITH_COMMIT_TAG

IMAGE="$ECR_URI/devops-assignment:$IMAGE_TAG"
```

Authenticate Docker with ECR:

```bash
aws ecr get-login-password --region "$AWS_REGION" | \
sudo docker login --username AWS --password-stdin "$ECR_URI"
```

Pull the application image:

```bash
sudo docker pull "$IMAGE"
```

Verify the image:

```bash
sudo docker images
```

## 14. Run the Application Container

Start the Flask application:

```bash
sudo docker run -d \
  --name devops-app \
  --restart unless-stopped \
  -p 80:5000 \
  -e APP_NAME="Payplex AWS Application" \
  -e PORT=5000 \
  --log-driver=awslogs \
  --log-opt awslogs-region=ap-south-1 \
  --log-opt awslogs-group=/devops-assignment/application \
  --log-opt awslogs-create-group=true \
  "$IMAGE"
```

The container runs as a non-root user as defined in the
Dockerfile.

The restart policy allows Docker to restart the container
after unexpected failures or Docker daemon restarts.

The awslogs logging driver forwards application logs
to Amazon CloudWatch Logs.

## 15. Application Access and Verification

Verify the running container:

```bash
sudo docker ps
```

Test the application locally on EC2:

```bash
curl http://localhost/
curl http://localhost/health
```

Access the application from a browser:

```text
http://EC2_PUBLIC_IP/
http://EC2_PUBLIC_IP/health
```

Expected health response:

```json
{
  "status": "healthy"
}
```

The request flow is:

User -> Internet Gateway -> EC2 Security Group ->
Host Port 80 -> Docker Port Mapping ->
Container Port 5000 -> Flask Application.

## 16. CloudWatch Logging and Monitoring

Amazon CloudWatch is used to monitor application
and infrastructure health.

### EC2 Monitoring

Monitor the following standard EC2 metrics:

- CPUUtilization
- NetworkIn
- NetworkOut
- StatusCheckFailed

Install and configure the CloudWatch Agent for additional
operating system metrics such as memory and disk usage.

### Application Logging

The Docker awslogs driver sends container standard output
and standard error to CloudWatch Logs.

Proposed log group:

```text
/devops-assignment/application
```

Configure a suitable log retention period, such as 7 days.

### CloudWatch Alarms

Example alarms:

- CPU utilization above 80 percent for 5 minutes.
- EC2 instance status check failure.

SNS can be integrated with CloudWatch alarms to send
notifications to the administrator.

## 17. Application Update and Rollback

When new code is pushed to GitHub:

1. GitHub Actions runs automated tests.
2. A new Docker image is built.
3. The image is tagged with the Git commit SHA.
4. The new image is pushed to Amazon ECR.
5. The EC2 instance pulls the new image.
6. The old container is stopped and removed.
7. A new container is started using the updated image.
8. The application health endpoint is verified.

To roll back, redeploy the previously working image tag
using the same Docker run configuration.

This single-instance approach may experience brief downtime
during container replacement.

## 18. Security Best Practices

- Use GitHub OIDC instead of permanent AWS access keys.
- Apply least-privilege IAM permissions.
- Run the application container as a non-root user.
- Restrict SSH access to the administrator IP address.
- Keep the ECR repository private.
- Enable container image vulnerability scanning.
- Do not commit passwords, tokens or private keys.
- Use environment variables for non-sensitive configuration.
- Use AWS Secrets Manager for sensitive configuration.
- Keep operating system packages updated.

## 19. Future Improvements

For a production-grade environment:

- Replace the Flask development server with Gunicorn.
- Use an Application Load Balancer with HTTPS.
- Use AWS Certificate Manager for TLS certificates.
- Deploy EC2 instances across multiple Availability Zones.
- Place application instances in private subnets.
- Configure an Auto Scaling Group.
- Automate deployment using AWS Systems Manager or CodeDeploy.
- Consider Amazon ECS or EKS for container orchestration.

## 20. Conclusion

The proposed AWS architecture demonstrates how a locally
developed and containerized Flask application can be
transferred to a cloud environment using GitHub Actions,
Amazon ECR, Amazon EC2, IAM, VPC and CloudWatch.

The solution provides a simple, secure and reproducible
deployment approach while maintaining separation between
application code, container images, configuration and
infrastructure.
