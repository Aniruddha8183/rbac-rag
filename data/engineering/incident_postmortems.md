# Incident Postmortems (Archive)

**Document ID:** `ENG-005`  
**Owner:** Platform & SRE Team  
**Last Updated:** 2026-11-25  
**Classification:** CONFIDENTIAL (Engineering Only)

This document summarizes recent `SEV1` and `SEV2` incidents for internal engineering learning. Do **not** share raw incident details, internal hostnames, or customer identifiers outside Engineering. External customer-facing RCA summaries are drafted separately by Customer Success and approved by the VP of Engineering.

---

## INC-2026-084 — Slot Booking Outage After Redis Failover
- **Date:** 2026-09-14  
- **Severity:** `SEV1`  
- **Duration:** 23 minutes (11:12–11:35 IST)  
- **Customer Impact:** ~68% of clinics saw intermittent `500` errors and elevated `ERR_SCHED_409` conflicts during peak morning booking hours. Zero data corruption or actual double-bookings occurred because the Postgres unique partial index held.

### Timeline (IST)
- **11:12** — Automated ElastiCache minor-version maintenance initiated primary node failover in `ap-south-1a`.
- **11:13** — PagerDuty fired `SEV1` (`scheduler-api 5xx > 2%`). Primary on-call acknowledged at **11:15** (within 5 min SLA).
- **11:18** — Incident Commander declared `#inc-20260914-redis-failover`; status page updated at **11:21**.
- **11:24** — Diagnosed that `redis-py` connection pool had stale DNS entries cached for the old primary endpoint and lacked automatic failover retry.
- **11:31** — Rolling restart of `scheduler-api` pods forced fresh DNS resolution; error rate dropped below `0.2%`.
- **11:35** — Incident resolved; monitoring confirmed stable for 15 minutes.

### Root Cause
`scheduler-api` pinned the resolved Redis IP inside a long-lived connection pool without enabling `retry_on_timeout=True` or periodic DNS refresh (`health_check_interval=15`).

### Action Items
- `[DONE]` Enable `health_check_interval=15` and sentinel/cluster reconnect handling in `scheduler-api` (Owner: Core Platform).
- `[DONE]` Move scheduled ElastiCache maintenance windows to **Sunday 02:00–04:00 IST** (Owner: SRE).
- `[OPEN]` Add automated Redis failover chaos test to `staging` quarterly game-day (Owner: SRE, Due: 2026-12-15).

---

## INC-2026-097 — Delayed Appointment Reminders (WhatsApp Provider Throttle)
- **Date:** 2026-10-22  
- **Severity:** `SEV2`  
- **Duration:** 47 minutes (09:05–09:52 IST)  
- **Customer Impact:** ~4,200 morning appointment reminders were delayed by 15–45 minutes. No appointments were lost or cancelled.

### Timeline (IST)
- **09:05** — Alert fired on `billing-and-notify`: `ERR_NOTIFY_429` spike > 300/min.
- **09:18** — Primary on-call acknowledged (within 30 min SLA).
- **09:29** — Discovered a large ClinicPro franchise bulk-rescheduled 1,800 patients in a single batch, exhausting our shared outbound WhatsApp rate limit.
- **09:41** — Enabled LaunchDarkly flag `notify_use_backup_sms` to drain urgent (< 2h away) reminders over backup SMS provider.
- **09:52** — Queue backlog cleared; lag returned under 30 seconds.

### Root Cause
All tenants shared a single global SQS priority queue (`notify-outbound`) with no per-tenant rate limiter or separation between urgent (< 2h) and next-day reminders.

### Action Items
- `[DONE]` Split queue into `notify-urgent` and `notify-standard` (Owner: Notifications Squad).
- `[IN PROGRESS]` Add per-tenant token bucket limiting bulk sends to 50 msgs/sec (Owner: Notifications Squad, Due: 2026-12-05).

---

## INC-2026-112 — Billing Webhook Backlog After Schema Lock
- **Date:** 2026-11-09  
- **Severity:** `SEV2`  
- **Duration:** 19 minutes (15:08–15:27 IST)  
- **Customer Impact:** Invoice payment confirmations were delayed for 19 minutes; 34 webhook events landed in `billing-webhooks-dlq` and were later replayed with zero revenue loss.

### Timeline (IST)
- **15:08** — Release `v2026.11.09.1` ran a migration adding an index to `invoice_events` (~3.4M rows) without `CONCURRENTLY`.
- **15:10** — `billing-webhooks-dlq` depth alert crossed 10 messages; API latency for `/v1/invoices` exceeded `1.2s`.
- **15:14** — On-call engineer cancelled the blocking DDL query (`pg_cancel_backend`) and aborted the rollout.
- **15:27** — DLQ replayed; all 34 invoice statuses reconciled cleanly.

### Root Cause
The CI `migration-check` rule had been skipped on an earlier refactor of `.github/workflows/ci.yml`, allowing a blocking `CREATE INDEX` to merge.

### Action Items
- `[DONE]` Re-enabled and locked `migration-check` as a mandatory branch-protection check on `main` (Owner: Platform SRE).
- `[DONE]` Re-applied the index safely using `CREATE INDEX CONCURRENTLY` with `SET lock_timeout = '2s';` (Owner: Billing Squad).
