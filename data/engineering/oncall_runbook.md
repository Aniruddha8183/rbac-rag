# On-Call Runbook

**Document ID:** `ENG-003`  
**Owner:** Platform & SRE Team  
**Last Updated:** 2026-11-18  
**Classification:** CONFIDENTIAL (Engineering Only)

## Rotation & Handoff
- **Shift Duration:** One full week, starting **Monday at 10:00 IST** and ending the following Monday at 10:00 IST.
- **Primary & Secondary:** Every rotation has a **Primary** (first responder in PagerDuty) and a **Secondary** (escalated automatically if Primary does not acknowledge within the SLA, or for parallel comms).
- **Handoff Meeting:** Held Mondays at **10:00–10:15 IST**. Outgoing Primary reviews open alerts, flaky monitors, upcoming risky deploys, and unresolved `SEV1`/`SEV2` action items.
- **Eligibility:** Engineers join the rotation after completing **60 days** of tenure and shadowing at least 1 full week as Secondary. Interns are never placed on call.
- **Compensation / Recovery:** On-call engineers who respond to an incident lasting > 1 hour between **22:00 and 07:00 IST** are eligible for a half-day recovery rest the next business day (coordinate in `#eng-oncall`).

## Severity Levels & SLAs
| Severity | Definition | Ack SLA | Internal Update Cadence | Customer Comms | Postmortem Required |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **SEV1** | Complete outage, data loss, active security breach, or scheduling broken for all clinics | **5 minutes** | Every 15 min in incident channel | Status page within 15 min | Yes (within 48h) |
| **SEV2** | Major feature broken (e.g., payments/reminders down) or > 20% clinics degraded | **30 minutes** | Every 30 min | Status page within 30 min | Yes (within 5 days) |
| **SEV3** | Minor bug, isolated tenant issue, or non-critical background job delayed with workaround | **4 business hours** | Daily in ticket | Support replies directly | Optional |
| **SEV4** | Cosmetic issue, warning alert, or low-impact tech debt | Next business day | As needed | None | No |

## Escalation Ladder
1. **Primary On-Call** (PagerDuty page #1).
2. **Secondary On-Call** (auto-escalates at 5 min for SEV1 / 15 min for SEV2).
3. **On-Call Engineering Manager** (auto-escalates at 15 min for SEV1 / 45 min for SEV2).
4. **VP of Engineering / CTO** (manual page for SEV1 exceeding 60 minutes, or any confirmed `INC-SEC` data exposure).

When a `SEV1` or `SEV2` is declared, immediately create a dedicated Slack channel (`#inc-YYYYMMDD-short-name`), assign an **Incident Commander (IC)** (coordinates timeline & comms), and keep the responder focused on mitigation.

## Common Error Codes & First Actions
| Error Code | Component | Meaning | First Diagnostic Step |
| :--- | :--- | :--- | :--- |
| `ERR_SCHED_409` | Scheduler API | Slot booking race condition / double-book conflict | Check Redis lock TTL metrics (`redis_lock_wait_ms`) and Postgres advisory lock contention. |
| `ERR_PAY_502` | Billing Service | Upstream Razorpay/Stripe gateway timeout or bad response | Check provider status page; verify webhook queue backlog in SQS (`billing-webhooks-dlq`). |
| `ERR_SYNC_TIMEOUT` | EHR Sync Worker | Enterprise clinic EHR webhook timed out (> 10s) | Inspect failing `tenant_id` in Grafana `ehr-sync-errors`; verify retry backoff circuit breaker. |
| `ERR_NOTIFY_429` | Notification Worker | SMS/WhatsApp provider rate limit exceeded | Check outbound burst queue; switch failover provider flag `notify_use_backup_sms`. |
| `ERR_AUTH_403_TENANT` | Auth Gateway | Cross-tenant access blocked or stale JWT scope | Confirm tenant claim matches route param; **do not disable** tenant middleware to mitigate. |

## Useful Emergency Checks
- **Check live pod health:** `kubectl get pods -n prod -l app=scheduler-api`
- **Inspect recent error logs (last 15m):** Open Grafana Loki explorer with `{env="prod", app="scheduler-api"} |= "ERROR"`.
- **Pause runaway notification retries:** Toggle LaunchDarkly flag `notifications_dispatch_enabled` to `false` (queues messages safely in SQS for later replay).
- **Restore read-replica lag:** If Postgres read-replica lag exceeds **30 seconds**, disable read-replica routing via flag `db_route_reads_to_primary` until lag clears.

## Blameless Postmortem Timeline
- Draft postmortem document within **48 hours** for `SEV1` (or **5 business days** for `SEV2`).
- Required sections: Summary, Customer Impact, Root Cause (5 Whys), Detection & Mitigation Timeline (IST), What Went Well / Poorly, and Action Items with owners + due dates.
- Action items marked `P0` must be scheduled into the **very next sprint**.
