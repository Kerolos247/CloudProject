# Semantic Caching LLM API (CS489 Cloud Computing — Phase 2)

Production FastAPI service with persistent semantic caching (**PostgreSQL + pgvector**), lightweight **ONNX Runtime** embeddings (`all-MiniLM-L6-v2`, 384-dim, no PyTorch), **Groq Cloud LLM** (`qwen/qwen3.8-27b`) integration, peppered HMAC-SHA256 API key authentication, persistent PostgreSQL rate limiting, deterministic safety guards against false cache hits, and full **AWS** deployment via CloudFormation.

## Live AWS Deployment & Demo Video
- **HTTPS Interactive UI (CloudFront + ALB):** https://d2i5hsg3wa32dn.cloudfront.net/ui
- **Readiness Endpoint:** https://d2i5hsg3wa32dn.cloudfront.net/ready
- **Live Demo Video (Google Drive):** https://drive.google.com/file/d/1wWkVUcsprxIIALdOwyF9JXNTolDihibZ/view?usp=drive_link
- **GitHub Repository:** https://github.com/Kerolos247/CloudProject
- **AWS Region:** `eu-north-1` (Stockholm, AZs `eu-north-1a` & `eu-north-1b`)

## Dataset Source (Quora Question Pairs)
- **Source:** Kaggle — [Quora Question Pairs Dataset](https://www.kaggle.com/datasets/quora/question-pairs-dataset) (`questions.csv`, 60.7 MB, ~404,290 question pairs labeled `is_duplicate` ∈ `{0, 1}`).
- Download `questions.csv` from Kaggle and upload it to your S3 bucket's `raw/` prefix (see Step 2 below).

## Reproducibility: AWS Setup & Commands (Rubric A4)

### 1. Deploy the Full AWS Stack via CloudFormation (B1–B7, C1–C3)
```bash
aws cloudformation deploy \
  --stack-name semantic-cache-stack \
  --template-file infrastructure/cloudformation.yaml \
  --region eu-north-1 \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    ProjectName=semantic-cache-api \
    InstanceType=t3.micro \
    DatabaseUrl="<POSTGRES_PGVECTOR_URL>" \
    GroqApiKey="<GROQ_API_KEY>" \
    AdminApiKey="<ADMIN_API_KEY>" \
    ApiKeyPepper="<API_KEY_PEPPER>"
```

### 2. Upload Dataset to S3 & Run Real ONNX Evaluation + Chart Generation on EC2 (B2, B3, A3)
```bash
BUCKET=$(aws cloudformation describe-stacks --stack-name semantic-cache-stack --region eu-north-1 --query "Stacks[0].Outputs[?OutputKey=='S3BucketName'].OutputValue" --output text)
aws s3 cp questions.csv s3://$BUCKET/raw/questions.csv --region eu-north-1

# Execute directly inside the EC2 Docker container using its IAM Instance Profile (reads raw/, writes processed/ & results/ + PNG charts):
python evaluation/run_aws_s3_eval.py --bucket $BUCKET --max-rows 2000 --sample-size 400 --seed 42
```

### 3. Regenerate Comparison PNG Charts Locally from Benchmark JSON
```bash
python evaluation/generate_charts.py \
  --report docs/charts/aws_onnx_benchmark_report.json \
  --output-dir docs/charts
```

### 4. Invoke Serverless Results Summarizer Lambda (C2)
```bash
aws lambda invoke --function-name semantic-cache-api-results-summarizer --region eu-north-1 out.json && cat out.json
```

### 5. Run Auto Scaling Load Test Against AWS ALB/CloudFront (B6)
```bash
python evaluation/load_test.py \
  --url "https://d2i5hsg3wa32dn.cloudfront.net/ready" \
  --concurrency 20 --duration 120
```

### 6. Run Local Automated Tests (38 Tests)
```bash
python -m pytest -v
```

### 7. Local Docker Compose (Development)
```bash
cp .env.example .env
docker compose up --build
docker compose exec api python -m app.cli create-key --name demo-user
```

## Documentation & Evidence
- [AWS Architecture & Diagram](docs/AWS_ARCHITECTURE.md)
- [AWS Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [Evaluation Report (AWS EC2 Real ONNX)](docs/EVALUATION_REPORT.md)
- [Security Audit (AWS IAM, VPC & API)](docs/SECURITY_AUDIT.md)
- [CS489 Presentation Deck Notes](docs/CS489_PRESENTATION.md)
- [Comparison Charts & Raw JSON](docs/charts/)
