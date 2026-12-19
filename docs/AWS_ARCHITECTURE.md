# AWS Cloud Architecture (CS489 Phase 2 — `eu-north-1`, Stockholm)

## 1. Exact Deployed Architecture Diagram (Matches Live AWS + `infrastructure/cloudformation.yaml`)

```mermaid
flowchart TB
    User["Internet Client / Browser"] -->|HTTPS :443 TLS 1.2+| CF["Amazon CloudFront (d2i5hsg3wa32dn.cloudfront.net)"]
    CF -->|HTTP :80| IGW["Internet Gateway"]
    IGW --> ALB["Application Load Balancer (semantic-cache-api-alb)<br/>Multi-AZ: eu-north-1a & eu-north-1b"]
    ALB -->|HTTP :8000 (ALBSecurityGroup only)| ASG["Auto Scaling Group (Min 1 / Max 2, CPU 60% Target Tracking)"]

    subgraph Region["AWS Region: eu-north-1 (Stockholm) — VPC 10.0.0.0/16"]
        subgraph AZ1["Availability Zone: eu-north-1a"]
            subgraph PubA["Public Subnet A (10.0.1.0/24)"]
                EC2A["EC2 t3.micro (Ubuntu 24.04 SSM AMI)<br/>Docker + FastAPI + ONNX (~138 MiB RAM)<br/>16 GiB Encrypted gp3 EBS"]
            end
            subgraph PrivA["Private Subnet A (10.0.11.0/24)"]
                ResA["Isolated Private Tier<br/>(Reserved for RDS / Private Services)"]
            end
        end
        subgraph AZ2["Availability Zone: eu-north-1b"]
            subgraph PubB["Public Subnet B (10.0.2.0/24)"]
                EC2B["EC2 t3.micro Scale-Out Instance<br/>(Launched by ASG under >60% CPU)"]
            end
            subgraph PrivB["Private Subnet B (10.0.12.0/24)"]
                ResB["Isolated Private Tier<br/>(Reserved for Multi-AZ DB Standby)"]
            end
        end
    end

    ASG --> EC2A
    ASG --> EC2B
    EC2A -->|EC2AppRole IAM Profile (Zero Keys)| S3["Amazon S3 (raw/ processed/ results/)<br/>Block Public Access ON · Versioning ON · SSE-S3 AES256"]
    EC2A -->|Docker awslogs driver| CW["Amazon CloudWatch<br/>LogGroup /aws/ec2/semantic-cache-api · Dashboard · 5XX Alarm"]
    S3 -->|s3:GetObject results/*| Lambda["AWS Lambda (semantic-cache-api-results-summarizer)<br/>LambdaSummaryRole · Parses Metrics JSON"]
    Lambda --> CW
    ECR["Amazon ECR (ScanOnPush ON)<br/>158.5 MB Docker Image"] -.->|Container Artifact| EC2A
    EC2A -->|TLS sslmode=require| DB["External Neon PostgreSQL 16 + pgvector 0.8.7<br/>(HNSW Cosine Index + usage_buckets)"]
    EC2A -->|HTTPS :443| Groq["Groq Cloud LLM API<br/>(qwen/qwen3.8-27b)"]
```

---

## 2. Architectural Decisions & Trade-Off Justifications

| Design Decision | Rationale & Cloud Trade-Off |
|---|---|
| **Amazon CloudFront (`d2i5hsg3wa32dn.cloudfront.net`)** | Provides free managed **HTTPS (TLS 1.2+)** termination and edge routing in front of the HTTP `:80` ALB without requiring a purchased custom domain + ACM certificate. Provisioned separately from `cloudformation.yaml` pointing to `PublicALBUrl`. |
| **EC2 `t3.micro` + Docker + Quantized ONNX (B2)** | `t3.micro` (2 vCPU, 1 GiB RAM, AWS Free Tier) runs FastAPI + `all-MiniLM-L6-v2` quantized ONNX (`~138 MiB` RSS) with zero GPU cost, avoiding Lambda cold starts (2–5 s for model download) and keeping continuous HNSW cache access fast (`< 200 ms`). |
| **AWS SSM Session Manager Instead of SSH Key Pairs (B2, B4, B5)** | `AppLaunchTemplate` intentionally omits an EC2 `KeyName` and locks port `22` to `127.0.0.1/32`. Interactive administration is performed via **AWS Systems Manager (SSM) Session Manager** using `AmazonSSMManagedInstanceCore`, eliminating exposed SSH ports (`0.0.0.0/0`) and static `.pem` key files. |
| **Private Subnets (`10.0.11.0/24`, `10.0.12.0/24`) & Free-Tier NAT Cost Avoidance (B5)** | Private subnets are provisioned across both AZs (`eu-north-1a`, `eu-north-1b`) with a dedicated `PrivateRouteTable` (no IGW route) to enforce network tiering for future RDS/private workloads. EC2 instances run in Public Subnets with strict Security Group isolation (`EC2SecurityGroup` allows port `8000` **only** from `ALBSecurityGroup`) to avoid AWS NAT Gateway hourly + per-GB charges (~$32/month), which are excluded from AWS Free Tier. |
| **External Neon PostgreSQL 16 + `pgvector 0.8.7` vs. AWS RDS / DynamoDB** | DynamoDB lacks native HNSW vector similarity search (`<=>`). Neon Free provides managed PostgreSQL 16 with `pgvector 0.8.7` and HNSW indexing over TLS (`sslmode=require`) at $0 cost, while preserving 100% SQL compatibility with Amazon RDS for PostgreSQL in enterprise production. |
| **S3 (`raw/`, `processed/`, `results/`) + 16 GiB Encrypted `gp3` EBS (B3)** | S3 Standard with **Versioning Enabled**, **Block Public Access ON**, and **SSE-S3 AES256** durably stores datasets and versioned experiment artifacts; `gp3` EBS provides predictable 3,000 IOPS at 20% lower cost than `gp2`. |

---

## 3. CS489 Rubric Mapping Summary
- **B1:** Diagram matches live AWS (`eu-north-1`, AZs `1a`/`1b`, CloudFront + `infrastructure/cloudformation.yaml`) 1:1.
- **B2 (Gate):** EC2 `t3.micro`, Ubuntu 24.04 SSM AMI, 16 GiB encrypted `gp3` EBS, `UserData` runs Docker container + S3 ONNX evaluation; stopped when idle.
- **B3:** S3 bucket (`raw/`, `processed/`, `results/`), Block Public Access ON, Versioning Enabled, SSE-S3 AES256; `evaluation/run_aws_s3_eval.py` reads/writes via `boto3`.
- **B4:** Least-privilege `EC2AppRole` + `EC2InstanceProfile`, `LambdaSummaryRole`, zero AWS keys in code/Git, one IAM user per team member.
- **B5:** 2-AZ VPC (`10.0.0.0/16`) with Public + Private Subnets, IGW, `ALBSecurityGroup` + `EC2SecurityGroup` (no SSH from `0.0.0.0/0`).
- **B6:** ALB + Launch Template + Auto Scaling Group (`Min=1, Max=2`, 60% CPU Target Tracking) across 2 AZs, tested with `evaluation/load_test.py`.
- **B7:** CloudWatch Log Group (`/aws/ec2/semantic-cache-api`), Dashboard (`semantic-cache-api-dashboard`), and `HTTPCode_Target_5XX_Count` Alarm.
- **C1 / C2 / C3 Bonus:** Amazon ECR (`ScanOnPush: true`), AWS Lambda results metrics parser (`semantic-cache-api-results-summarizer`), and full CloudFormation IaC stack.
