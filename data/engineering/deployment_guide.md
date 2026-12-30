# Deployment Guide

**Document ID:** `ENG-002`  
**Owner:** Platform & SRE Team  
**Last Updated:** 2026-11-12  
**Classification:** CONFIDENTIAL (Engineering Only)

## Environments
Nimbus Labs operates three isolated environments in AWS (`ap-south-1`, Mumbai):

| Environment | Purpose | URL / Cluster | Deployment Trigger |
| :--- | :--- | :--- | :--- |
| **dev** | Continuous integration & sandbox | `dev.nimbuslabs.internal` | Auto-deploy on merge to `main` (unstable OK) |
| **staging** | Pre-production QA & clinic demos | `staging.nimbuslabs.internal` | Auto-deploy daily at 09:30 IST or manual workflow |
| **prod** | Live customer traffic | `app.nimbuslabs.com` | Scheduled release train (manual promote tag) |

Production secrets are stored exclusively in **AWS Secrets Manager** and injected via External Secrets Operator into Kubernetes. Never hardcode or print environment variables in CI logs.

## Release Schedule & Freeze Windows
- **Standard Production Releases:** Every **Tuesday and Thursday** between **11:30 and 16:00 IST**.
- **Restricted Windows:** No standard deployments are allowed **after 17:00 IST**, on **Fridays**, on weekends, or on public holidays listed in `PUB-002`.
- **Exception (Hotfix):** Only `SEV1` or customer-blocking `SEV2` fixes may deploy outside the release window. Requires sign-off from the active on-call lead (`@nimbus/oncall-lead`) or Engineering Manager in `#eng-oncall`.
- **Quarterly Release Freeze:** Full freeze during the last 3 business days of March (FY close) and during major scheduled database maintenance windows announced in `#eng-status`.

## Standard Canary Rollout Procedure
All production deployments use **Argo Rollouts** with gradual traffic shifting:
1. Cut a release tag (`vYYYY.MM.DD.N`) on a green commit verified in `staging`.
2. Deploy to **5% canary** and hold for **10 minutes** — inspect Grafana dashboard `prod-api-canary`.
3. Shift to **25% canary** and hold for **15 minutes** — check HTTP 5xx rate, `p95` latency, and Stripe/Razorpay webhook queue depth.
4. Shift to **100% production** and monitor for an additional **15 minutes**.
5. Post release summary (`tag`, `author`, `PR list`) in `#eng-status` (automated by GitHub Action `release-notify`).

Before stepping up from 5% to 25%, verify:
- Error rate (HTTP 5xx) remains **< 0.5%** (baseline is `< 0.1%`).
- `p95` latency on `/v1/appointments` remains **< 250ms**.
- Zero new `CRITICAL` alerts fired in PagerDuty.

## Rollback Triggers & Exact Steps
Trigger an **immediate rollback** without waiting for committee approval if any of the following occurs within **15 minutes** of a rollout step:
- HTTP 5xx error rate exceeds **2.0%** for 2 consecutive minutes.
- `p95` latency exceeds **800ms** for 5 consecutive minutes.
- Any confirmed double-booking (`ERR_SCHED_409` spike > 10x baseline) or payment webhook failure (`ERR_PAY_502`).

**Rollback Command (preferred — Kubernetes / Argo):**
```bash
kubectl argo rollouts abort scheduler-api -n prod
kubectl argo rollouts undo scheduler-api -n prod
kubectl argo rollouts status scheduler-api -n prod
```

After rolling back:
1. Confirm error rate returns to baseline (`< 0.1%`) within 5 minutes.
2. Notify the on-call engineer in `#eng-oncall` and update `#eng-status` with the rolled-back tag.
3. Keep the failing release tag blocked from auto-promote by adding the `do-not-deploy` label in GitHub.
4. Open a follow-up ticket before the next release train explaining root cause and added regression tests.

## Database Migrations (Expand-and-Contract)
All schema changes on production Postgres (`rds-prod-primary`) must follow the **expand-and-contract** pattern so old and new application code can coexist during canary rollouts:
1. **Expand (Release N):** Add nullable columns, new tables, or indexes using `CREATE INDEX CONCURRENTLY`. Never drop or rename columns in the same release that removes code references.
2. **Backfill (Out-of-band):** Run batched backfill scripts (max 1,000 rows/batch, 100ms sleep) outside peak clinic hours (09:00–13:00 IST and 17:00–20:00 IST are peak).
3. **Contract (Release N+1):** Once 100% of pods run the new code and zero queries reference the old column, drop the legacy column or add `NOT NULL` constraints (`NOT VALID` first, then `VALIDATE CONSTRAINT`).
4. **Lock Safety:** Always set `SET lock_timeout = '2s';` and `SET statement_timeout = '30s';` at the top of migration files.
