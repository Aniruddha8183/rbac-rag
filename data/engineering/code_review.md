# Code Review Policy

**Document ID:** `ENG-001`  
**Owner:** Engineering Leadership  
**Last Updated:** 2026-10-20  
**Classification:** CONFIDENTIAL (Engineering Only)

## Purpose
Code reviews maintain reliability, security, and shared context across Nimbus Labs' clinic-scheduling platform. Every change merged to `main` must pass automated CI checks and human review according to the approval matrix below.

## Approval Matrix
| Change Type | Minimum Approvals | Required Reviewer Group |
| :--- | :--- | :--- |
| Standard feature / bug fix | 1 | Any engineer on the owning squad |
| Authentication, SSO, or RBAC (`services/auth/*`) | 2 | 1 squad peer + 1 from `@nimbus/security-owners` |
| Billing, invoicing, or payment webhooks (`services/billing/*`) | 2 | 1 squad peer + 1 from `@nimbus/billing-owners` |
| Database schema migrations (`migrations/*`) | 2 | 1 squad peer + 1 Staff/Senior Backend Engineer |
| Terraform / Kubernetes / CI workflows (`infra/*`, `.github/*`) | 2 | 1 squad peer + 1 from `@nimbus/platform-sre` |
| Documentation only (`*.md`, comments) | 1 | Any peer (or tech lead) |
| Emergency SEV1 hotfix | 1 (post-merge 2nd within 24h) | On-call engineer or Engineering Manager |

Authors **cannot** approve their own pull requests, even if they belong to the required CODEOWNERS group. Emergency bypass merges (`admin override`) are logged in `#eng-audit` and automatically trigger a mandatory follow-up review ticket within 24 hours.

## Pull Request Size & Structure
- **Target Size:** Keep PRs under **400 changed lines** (excluding auto-generated lockfiles, mocks, and snapshots).
- **Large PRs (400–800 lines):** Allowed only when splitting would leave the system broken or for mechanical refactors; add the `size/large` label and include a concise section-by-section walkthrough in the PR description.
- **Over 800 lines:** Requires prior sign-off from the Tech Lead or Engineering Manager before review begins. Prefer stacking PRs or putting incomplete work behind a LaunchDarkly feature flag.
- **PR Description Checklist:** Every non-trivial PR must include:
  1. Ticket ID (e.g., `NL-1420`) and problem statement.
  2. Summary of the approach and alternatives considered.
  3. Test plan (unit/integration tests added, manual staging verification steps).
  4. Rollback plan (especially for migrations or config changes).

## Required CI Checks
Branch protection on `main` enforces the following gates before the merge button is enabled:
- `lint` — `ruff` / `eslint` and formatting checks.
- `unit-tests` — Minimum **80% line coverage** on changed files (90% on `services/auth` and `services/billing`).
- `integration-tests` — Ephemeral Postgres + Redis container suite.
- `security-scan` — Dependency audit (`pip-audit` / `npm audit`) and secret scanning (`gitleaks`). High/critical CVEs block merge unless explicitly exempted by Security for up to 14 days.
- `migration-check` — Verifies migrations are backward-compatible and do not take blocking table locks on tables exceeding 1M rows.

## Review SLAs & Etiquette
- **First Response SLA:** Reviewers should provide initial feedback within **4 business hours** for small PRs (`< 150` lines) and within **1 business day** for standard PRs.
- **Hotfix PRs:** Tagged with `priority/hotfix` — reviewed immediately via Slack ping in `#eng-oncall`.
- **Feedback Labels:** Prefix comments to distinguish blockers from suggestions:
  - `blocking:` — Correctness, security, data-loss risk, or missing tests (must resolve before merge).
  - `nit:` — Minor naming or style preference (author may address or defer).
  - `question:` — Asking for context; does not block if clarified.
- Use **Squash and Merge** with Conventional Commits (`feat:`, `fix:`, `refactor:`, `chore:`, `docs:`). Include ticket ID in the footer (e.g., `Refs: NL-1420`).
