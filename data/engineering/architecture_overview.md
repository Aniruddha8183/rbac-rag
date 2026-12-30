# Architecture Overview

**Document ID:** `ENG-004`  
**Owner:** Core Platform & Architecture  
**Last Updated:** 2026-10-28  
**Classification:** CONFIDENTIAL (Engineering Only)

## High-Level Topology
Nimbus Labs runs a modular microservices architecture hosted on AWS EKS (`ap-south-1`, Mumbai) across 3 availability zones. Traffic enters through CloudFront + AWS WAF → Kong API Gateway → internal Kubernetes services.

### Core Services
| Service | Language / Stack | Responsibility | Primary Data Store |
| :--- | :--- | :--- | :--- |
| **Auth Gateway** | Go | OAuth2/OIDC tokens, SAML SSO (Enterprise), JWT minting & RBAC scope checks | Redis (session/revocation) + Postgres |
| **Scheduler API** | Python (FastAPI) | Doctor availability, slot locking, appointment CRUD, waitlist management | Postgres (`rds-prod-primary`) + Redis |
| **Notification Worker** | Python (Celery/SQS) | SMS, WhatsApp, and email appointment reminders with retry/dead-letter queues | AWS SQS + Postgres |
| **Billing Service** | Go | Subscription metering, GST invoice PDFs, Razorpay/Stripe webhooks | Postgres (isolated schema) |
| **EHR Sync Worker** | Node.js (TypeScript) | Bi-directional webhook & polling sync with Enterprise clinic EHR systems | SQS + S3 (payload archive) |
| **Analytics Pipeline** | Python + dbt | Daily clinic utilization rollups and SLA reporting | Read Replica → ClickHouse |

## Reliability & Performance SLOs
| Metric | Target SLO | Error Budget (30-day) |
| :--- | :--- | :--- |
| Core API availability (`/v1/appointments`, `/v1/availability`) | **99.95%** | ~21.6 minutes downtime |
| Slot booking `p95` latency | **< 250ms** |Alert if > 400ms for 5m |
| Availability lookup `p95` latency | **< 120ms** | Alert if > 250ms for 5m |
| Appointment reminder delivery (within 2 min of scheduled send) | **99.5%** | Monitored per provider |
| Billing webhook processing lag | **< 60 seconds** | Dead-letter alert at > 10 msgs |

## Multi-Tenancy & Data Isolation
- **ClinicCore & ClinicPro:** Pooled multi-tenant Postgres database with **mandatory Row-Level Security (RLS)** keyed on `tenant_id`. Every database connection executes `SET app.current_tenant = '<uuid>';` via middleware before running queries.
- **Enterprise Dedicated Option:** Enterprise clinics may purchase an isolated Postgres database instance provisioned via Terraform module `infra/terraform/enterprise-tenant`.
- **Cross-Tenant Guardrails:** Static checks forbid raw SQL queries that bypass the tenant-scoped ORM session. Any endpoint returning `ERR_AUTH_403_TENANT` is logged to the security SIEM with request ID, user ID, and target tenant ID.

## Authentication & RBAC Scopes
- Access tokens are short-lived **JWTs (15-minute expiry)** signed with RS256; refresh tokens expire after **14 days** and rotate on every use.
- Key RBAC scopes embedded in JWT claims:
  - `appointments:read`, `appointments:write`
  - `billing:read`, `billing:admin`
  - `clinic:settings:write`
  - `audit:read` (Enterprise admins only)
- **Service-to-Service Auth:** Internal calls use mTLS enforced by Istio sidecars plus short-lived service tokens. External API keys for clinic integrations are SHA-256 hashed at rest and prefixed with `nl_live_` or `nl_test_`.

## Rate Limits
| Tier | Public API Rate Limit | Burst Allowance |
| :--- | :--- | :--- |
| ClinicCore | 60 req/min per tenant | 20 req |
| ClinicPro | 300 req/min per tenant | 60 req |
| Enterprise | 1,200 req/min per tenant | 200 req |

Exceeded limits return HTTP `429 Too Many Requests` with a `Retry-After` header. Webhook endpoints from Razorpay/Stripe are exempted from tenant rate limits and verified via HMAC-SHA256 signatures instead.

## Caching & Concurrency Strategy
To prevent double-bookings when two patients click the same slot simultaneously:
1. Acquire a short-lived Redis distributed lock (`lock:slot:{doctor_id}:{slot_ts}`, TTL 5 seconds).
2. Double-check slot availability inside a Postgres transaction using a **UNIQUE partial index** on `(doctor_id, slot_start) WHERE status IN ('confirmed', 'held')`.
3. If the unique constraint fails, rollback cleanly and return `ERR_SCHED_409` so the UI offers the next available slot.
