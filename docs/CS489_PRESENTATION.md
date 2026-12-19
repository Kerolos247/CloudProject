# CS489 Cloud Computing — Phase 2 Presentation Deck (17 Slides)

**Presentation File:** `D:\CloudLast\Semantic Caching LLM API on AWS.pptx`  
**Live HTTPS Demo:** https://d2i5hsg3wa32dn.cloudfront.net/ui  
**Live Demo Video (Google Drive):** https://drive.google.com/file/d/1wWkVUcsprxIIALdOwyF9JXNTolDihibZ/view?usp=drive_link  
**GitHub Repository:** https://github.com/Kerolos247/CloudProject  
**AWS Region:** `eu-north-1` (Stockholm, AZs `eu-north-1a` & `eu-north-1b`)

---

## Slide-by-Slide Mapping to `DoctorDiscription.txt` (15 Required Sections)

| Slide # | Section in `DoctorDiscription.txt` | Rubric Alignment | Key Content & Visuals |
|---:|---|---|---|
| **1** | 1. Project Title & Team Members | D2 | Title, 4 members + IDs, live HTTPS URL, GitHub link |
| **2** | 2. Problem Statement, Objectives & Motivation | A1 | 3.87s Groq latency, 31% query repetition (MeanCache), baseline failures, 4 objectives |
| **3** | 3. Related Work & Research Gap (1 slide) | A1, Phase 1 | Table of all 5 Phase 1 papers (Liu 2026, MVR-cache 2026, SmartCache 2025, vCache 2026, MeanCache 2025) + GPTCache + Research Gap |
| **4** | 4. Dataset Description & Source | A3, B3 | Kaggle Quora Question Pairs (60.7 MB, ~404k pairs), S3 `raw/processed/results`, connected-component zero-leakage split |
| **5** | 5. Methodology & Implementation Details | A2 | 4-stage pipeline (Auth/Rate Limit → SHA-256 → ONNX + pgvector HNSW → 6 Safety Guards + Groq LLM), ~138 MiB RAM, 38/38 tests |
| **6** | 6. Cloud Platform & Services Used | B1–B7, C1–C3 | Every cloud service, Service Model (**IaaS / PaaS / SaaS / Serverless**), and **Why Chosen Over Alternatives** |
| **7** | 7. Cloud Architecture Diagram | B1 | Placeholder for Official AWS Icons Diagram + Exact Deployed Topology summary |
| **8** | Compute & Storage Deep Dive | B2, B3 | `t3.micro` justification, Ubuntu 24.04 SSM AMI, 16 GiB encrypted `gp3` EBS, S3 layout/controls + 2 Console Screenshot placeholders |
| **9** | 8. Deployment & Live Demo | C3, D2 | CloudFormation single-command IaC + 5-step Live Demo script + CloudFormation & `/ui` Screenshot placeholder |
| **10** | 9. Security | B4, B5 | IAM roles & 4 IAM users, zero keys, encryption at rest/in transit, VPC/SGs (no SSH `0.0.0.0/0`), secrets & API auth + Screenshot placeholder |
| **11** | 10. Scalability, Reliability & Monitoring | B6, B7, C1, C2 | Multi-AZ ALB + ASG (60% CPU), `load_test.py`, CloudWatch Logs/Dashboard/5XX Alarm, ECR, Lambda metrics parser + 2 Screenshot placeholders |
| **12** | 11. Experimental Results — Offline Accuracy | A3 | Full table (Hit Rate, False-Hit Rate + 95% CI, Precision, Recall, F1) + **embedded `cache_accuracy_comparison.png`** |
| **13** | 11. Experimental Results — Live Latency | A3 | KPI cards (`3,873.73 ms` → `192.01 ms` ~20.2x → `138.83 ms` ~27.9x) + **embedded `latency_speedup_comparison.png`** |
| **14** | 12. Discussion, Limitations & Future Work | A3, B5 | Honest precision-vs-recall analysis, Free-Tier constraints, roadmap (Secrets Manager, ACM, ECS Fargate, vCache/SmartCache) |
| **15** | 13. Team Roles & Individual Contributions | D2 | 4-member ownership matrix across Phase 1, Phase 2 & Live Demo |
| **16** | 14. Conclusion | A1–D2 | Concise summary of technical & cloud engineering achievements |
| **17** | 15. References | Phase 1 | Full bibliography of all 5 Phase 1 papers, GPTCache, Quora Kaggle, AWS, ONNX & pgvector |
