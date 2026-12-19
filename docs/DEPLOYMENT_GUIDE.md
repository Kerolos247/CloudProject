# AWS Cloud Deployment Guide (CS489 Phase 2 — IaC via CloudFormation)

This guide documents the end-to-end deployment of **Semantic Caching LLM API** on **AWS (`eu-north-1`, Stockholm)** using Infrastructure as Code ([infrastructure/cloudformation.yaml](../infrastructure/cloudformation.yaml)), Amazon CloudFront (HTTPS), Amazon S3, Amazon ECR, AWS Lambda, and external Neon PostgreSQL (`pgvector`).

---

## 1. Prerequisites

1. **AWS CLI v2** configured with an IAM user profile (never use the root account; each team member uses their own least-privilege IAM user).
2. **PostgreSQL 16 + `pgvector` Database:** Provision a managed PostgreSQL database (e.g., Neon Free with `CREATE EXTENSION IF NOT EXISTS vector;` enabled) and copy the connection string (`postgresql+psycopg://...?sslmode=require`).
3. **Groq API Key:** Create a key at [console.groq.com/keys](https://console.groq.com/keys) for model `qwen/qwen3.8-27b`.
4. **Strong Application Secrets:** Generate random ≥ 32-char strings for `ADMIN_API_KEY` and `API_KEY_PEPPER`.

---

## 2. Deploy the Full AWS Stack via CloudFormation (B1–B7, C1–C3)

```bash
aws cloudformation deploy \
  --stack-name semantic-cache-stack \
  --template-file infrastructure/cloudformation.yaml \
  --region eu-north-1 \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    ProjectName=semantic-cache-api \
    InstanceType=t3.micro \
    AllowedSSHAndAdminCidr=127.0.0.1/32 \
    DatabaseUrl="<POSTGRES_PGVECTOR_URL>" \
    GroqApiKey="<GROQ_API_KEY>" \
    AdminApiKey="<ADMIN_API_KEY>" \
    ApiKeyPepper="<API_KEY_PEPPER>"
```

Retrieve stack outputs:
```bash
aws cloudformation describe-stacks \
  --stack-name semantic-cache-stack \
  --region eu-north-1 \
  --query "Stacks[0].Outputs" \
  --output table
```

---

## 3. Attach Amazon CloudFront for HTTPS Termination

1. In the AWS CloudFront Console, create a distribution pointing to the `PublicALBUrl` origin (`semantic-cache-api-alb-*.eu-north-1.elb.amazonaws.com`) over HTTP `:80`.
2. Set Viewer Protocol Policy to **Redirect HTTP to HTTPS**, disable caching (`CachingDisabled`) for API endpoints, and forward all headers (`X-API-Key`, `X-Admin-Key`, `Content-Type`).
3. Verify the live HTTPS endpoint:
   - UI: `https://d2i5hsg3wa32dn.cloudfront.net/ui`
   - Readiness: `https://d2i5hsg3wa32dn.cloudfront.net/ready`

---

## 4. Push Docker Image to Amazon ECR (C1 Bonus)

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
ECR_URI="${ACCOUNT_ID}.dkr.ecr.eu-north-1.amazonaws.com/semantic-cache-api"

aws ecr get-login-password --region eu-north-1 | docker login --username AWS --password-stdin "${ACCOUNT_ID}.dkr.ecr.eu-north-1.amazonaws.com"
docker build -t semantic-cache-api:latest .
docker tag semantic-cache-api:latest "${ECR_URI}:latest"
docker push "${ECR_URI}:latest"
```

---

## 5. Upload Quora Dataset to S3 & Run Real ONNX Evaluation on EC2 (B2, B3, A3)

1. Download **Quora Question Pairs** (`questions.csv`) from Kaggle: https://www.kaggle.com/datasets/quora/question-pairs-dataset
2. Upload to the private S3 bucket (`raw/`):
   ```bash
   BUCKET=$(aws cloudformation describe-stacks --stack-name semantic-cache-stack --region eu-north-1 --query "Stacks[0].Outputs[?OutputKey=='S3BucketName'].OutputValue" --output text)
   aws s3 cp questions.csv s3://$BUCKET/raw/questions.csv --region eu-north-1
   ```
3. Connect to the EC2 instance via **AWS SSM Session Manager** (no SSH port open) and run inside the container:
   ```bash
   docker exec -it semantic-cache-api \
     python evaluation/run_aws_s3_eval.py --bucket $BUCKET --max-rows 2000 --sample-size 400 --seed 42
   ```
   This reads `raw/questions.csv`, writes `processed/split_metadata.json`, and uploads `results/aws_onnx_benchmark_report.json` + comparison PNG charts back to S3 using `EC2AppRole`.

---

## 6. Invoke AWS Lambda Results Summarizer (C2 Bonus)

```bash
aws lambda invoke \
  --function-name semantic-cache-api-results-summarizer \
  --region eu-north-1 \
  out.json && cat out.json
```

---

## 7. Provision User API Key & Verify Live Deployment

```bash
# 1. Create a user API key (shown once)
curl -X POST "https://d2i5hsg3wa32dn.cloudfront.net/admin/keys" \
  -H "Content-Type: application/json" \
  -H "X-Admin-Key: <ADMIN_API_KEY>" \
  -d '{"name": "cs489-demo-user", "rpm_limit": 15, "daily_llm_quota": 50}'

# 2. Verify readiness
curl "https://d2i5hsg3wa32dn.cloudfront.net/ready"

# 3. Verify unauthenticated rejection (must return 401)
curl -i -X POST "https://d2i5hsg3wa32dn.cloudfront.net/query" \
  -H "Content-Type: application/json" -d '{"prompt":"test"}'

# 4. Run Auto Scaling Load Test (B6)
python evaluation/load_test.py \
  --url "https://d2i5hsg3wa32dn.cloudfront.net/ready" \
  --concurrency 20 --duration 120
```

> **Cost Hygiene (Rubric B2):** When idle between demos, set the Auto Scaling Group `DesiredCapacity=0` and `MinSize=0` (or stop EC2 instances) to avoid unnecessary Free-Tier hour consumption.
