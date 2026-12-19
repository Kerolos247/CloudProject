# Security Audit Report — AWS Production Deployment (B4 & B5)

## 1. Remediation of Research Prototype Findings (`Untitled76.ipynb`)

All security vulnerabilities identified in the original Phase 1 Colab prototype were remediated in the production AWS service:

1. **Hardcoded `GROQ_API_KEY`:** Removed completely. Rotated and injected strictly via environment configuration (never committed to Git).
2. **Hardcoded `NGROK_AUTH_TOKEN` & Unauthenticated Tunnel:** `pyngrok` removed completely. Replaced with AWS CloudFront (HTTPS) → Application Load Balancer → EC2 Security Group isolation.
3. **Unauthenticated `POST /query` Endpoint:** Protected by peppered HMAC-SHA256 API keys (`X-API-Key`), separate admin authentication (`X-Admin-Key`), and persistent PostgreSQL-backed rate limiting & daily quotas.

---

## 2. AWS Cloud & Infrastructure Security Controls (Rubric B4 & B5)

| Layer | Control | Implementation & Evidence |
|---|---|---|
| **IAM Roles (No Static Keys)** | Zero AWS access keys in code, `.env`, or Git | EC2 uses `EC2AppRole` + `EC2InstanceProfile` (`infrastructure/cloudformation.yaml`). Lambda uses dedicated `LambdaSummaryRole`. |
| **IAM Least Privilege** | Scoped S3 & CloudWatch policies | `EC2AppRole` grants `s3:ListBucket` on the project bucket and `s3:GetObject`/`s3:PutObject` **only** on `raw/*`, `processed/*`, `results/*`, plus `logs:PutLogEvents` on `/aws/ec2/semantic-cache-api`. `LambdaSummaryRole` has read-only `s3:GetObject` on `results/*`. |
| **IAM Team Governance** | Individual member accounts | One least-privilege IAM user per team member (4 IAM users) for AWS Console/CLI access instead of sharing the root account. |
| **Network Isolation (VPC)** | 2-AZ Custom VPC (`10.0.0.0/16`) | 2 Public Subnets (`10.0.1.0/24`, `10.0.2.0/24`) + 2 Private Subnets (`10.0.11.0/24`, `10.0.12.0/24`) across `eu-north-1a` and `eu-north-1b`. |
| **Security Groups** | Zero SSH from `0.0.0.0/0` | `ALBSecurityGroup` accepts HTTP `:80` from Internet; `EC2SecurityGroup` accepts port `:8000` **only** from `ALBSecurityGroup` and defaults SSH `:22` to `127.0.0.1/32` (shell access handled via **AWS SSM Session Manager**). |
| **Encryption at Rest** | S3 + EBS + PostgreSQL | S3 bucket enforces **SSE-S3 (`AES256`)**, **Block Public Access (all 4 flags ON)**, and **Versioning Enabled**. EC2 16 GiB `gp3` EBS root volume has `Encrypted: true`. |
| **Encryption in Transit** | TLS/HTTPS | End-user traffic terminates over **HTTPS (TLS 1.2+)** at Amazon CloudFront (`https://d2i5hsg3wa32dn.cloudfront.net`). Outbound calls to PostgreSQL (`sslmode=require`) and Groq API use TLS/HTTPS. *(Note: CloudFront → ALB uses HTTP `:80` on the AWS backbone; upgrading ALB to HTTPS `:443` with ACM is documented as future hardening.)* |
| **Secrets Management** | NoEcho CloudFormation parameters + `.gitignore` | Secrets (`DatabaseUrl`, `GroqApiKey`, `AdminApiKey`, `ApiKeyPepper`) are passed via `NoEcho: true` parameters and excluded from Git. *(Future hardening: migrate from EC2 `UserData` `.env` to AWS Secrets Manager / SSM Parameter Store `SecureString` fetched at container boot.)* |

---

## 3. Application-Level Security Controls (`semantic-cache-api`)

| Control | Implementation |
|---|---|
| **Zero Hardcoded Secrets** | All settings loaded via Pydantic `BaseSettings` ([app/config.py](../app/config.py)); verified with automated regex scan. |
| **API Key Storage** | Peppered HMAC-SHA256 digests (`api_keys.key_hash`) in [app/security/auth.py](../app/security/auth.py); plaintext returned once on creation. |
| **Timing-Safe Comparison** | `hmac.compare_digest` for key & admin verification. |
| **Admin Separation** | `/admin/*` endpoints require `X-Admin-Key` (returns `503` if unconfigured, `403` if invalid). |
| **Persistent Rate Limiting & Quotas** | **PostgreSQL atomic `usage_buckets` upserts** ([app/security/rate_limit.py](../app/security/rate_limit.py)) enforcing per-key RPM, daily total request quota, and daily Cloud LLM miss quota. Survives restarts, scale-out across ASG instances, and concurrent requests. |
| **Input & Payload Limits** | Strict Pydantic validation + `MAX_PROMPT_CHARS=4000` + `Content-Length` body size limit (`413`). |
| **CORS Restriction** | Explicit CloudFront origin allowlist (`CORS_ORIGINS=["https://d2i5hsg3wa32dn.cloudfront.net"]`), `allow_credentials=False`. |
| **HTTP Security Headers** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`. |
| **Log Secret Redaction** | [app/security/logging.py](../app/security/logging.py) (`RedactingJsonFormatter`) automatically strips `gsk_*`, `sk_*`, PostgreSQL URLs with credentials, `Bearer` tokens, and `X-API-Key` headers before shipping logs to CloudWatch. |
| **Container Hardening** | Runs as non-root user `appuser` (UID 1000) in [Dockerfile](../Dockerfile). |
