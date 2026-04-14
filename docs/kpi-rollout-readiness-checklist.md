# Supply Chain AI KPI Rollout — Readiness Checklist

> **Issue:** BUI-94 | **Priority:** P0 (Urgent) | **Last updated:** 2026-04-13
>
> This document is the single source of truth for tracking pre-launch dependencies across all three KPI launches. It is maintained by the product team and updated as gates are cleared.

---

## Gate 1 — NPS Pilot: April 29, 2026
**Audience:** Supply Chain VPs (limited)

| # | Dependency | Owner | Status | Linked Issue | Notes |
|---|-----------|-------|--------|--------------|-------|
| 1 | RCA agent — production-ready, rendering NPS supply chain insights from live data | TBD | 🔴 Open | — | Required for VP-facing pilot |
| 2 | **Notification Agent (BUI-93) — Kunthal sync + enterprise email delivery approved** | Kunthal / Platform | 🔴 **BLOCKER** | BUI-93 | Hard blocker for Apr 29. Enterprise approval must be confirmed before pilot. |
| 3 | NPS dashboard — VP-accessible view, NPS KPI only, RCA + recommended actions rendered | TBD | 🔴 Open | — | Scoped to NPS only at pilot |
| 4 | Contractor code quality review (BUI-88) — risk mitigated before pilot | TBD | 🟡 Risk | BUI-88 | Risk to Apr 29 delivery; ensure no critical defects shipped |
| 5 | Pilot access control — only Supply Chain VPs can access NPS view | TBD | 🔴 Open | — | Confirm row-level security or access group in Power BI |

**Gate 1 status:** 🔴 NOT READY — BUI-93 blocker unresolved as of 2026-04-13

---

## Gate 2 — NPS Full Rollout + Speed Pilot: June 2, 2026
**Audience:** Broader supply chain team (NPS via Power BI) + Speed pilot limited audience

> ⚠️ **Dual-KPI crunch:** NPS full rollout and Speed pilot land on the same day. May capacity must account for both tracks simultaneously.

| # | Dependency | Owner | Status | Linked Issue | Notes |
|---|-----------|-------|--------|--------------|-------|
| 1 | NPS insights published to Power BI supply chain space — no manual intervention required | TBD | 🔴 Open | — | Full automation required; no manual publish step |
| 2 | Speed prototype (BUI-90) — stakeholder validation scheduled by **May 15** | TBD | 🔴 Open | BUI-90 | Must be validated 2 weeks before Jun 2 to allow QA cycle |
| 3 | Speed recommended actions golden set (BUI-92) — development-ready by **May 19** | TBD | 🔴 Open | BUI-92 | 2-week QA window before Jun 2 pilot |
| 4 | Speed pilot — limited audience access configured | TBD | 🔴 Open | — | Speed KPI scoped to pilot cohort only on Jun 2 |
| 5 | Notification agent (BUI-93) — confirmed working for NPS full rollout distribution | TBD | 🟡 Dependent | BUI-93 | Depends on Gate 1 blocker being resolved |

**Gate 2 status:** 🔴 NOT READY — Speed prototype validation and NPS automation pipeline pending

---

## Gate 3 — Splits/Rejects Pilot: June 16, 2026
**Audience:** Limited pilot audience

> ⚠️ **GAP — ACTION REQUIRED BY MAY 1, 2026:**
> No Splits/Rejects user stories or acceptance criteria exist in Linear as of 2026-04-13.
> Product owner must create Splits/Rejects stories in Linear **by May 1** to allow adequate development time before the Jun 16 pilot.
> Without this, the Jun 16 gate cannot be staffed or tracked.

| # | Dependency | Owner | Status | Linked Issue | Notes |
|---|-----------|-------|--------|--------------|-------|
| 1 | **Splits/Rejects user stories created in Linear** | Product (Wade) | 🔴 **GAP** | — | **Must exist by May 1** |
| 2 | Splits/Rejects agent — follows NPS architecture pattern (Darwin Gold → RCA → BQ → notification → dashboard) | TBD | ⬜ Not started | — | Cannot start until stories are written |
| 3 | Splits/Rejects dashboard variant — pilot-scoped | TBD | ⬜ Not started | — | Cannot start until stories are written |
| 4 | Pilot access control — limited audience configured | TBD | ⬜ Not started | — | — |

**Gate 3 status:** ⬜ NOT STARTED — Blocked on story creation

---

## Gate 4 — Final Full Rollout: July 14, 2026
**Audience:** Broader supply chain team (all three KPIs in Power BI)

| # | Dependency | Owner | Status | Linked Issue | Notes |
|---|-----------|-------|--------|--------------|-------|
| 1 | NPS KPI — published in Power BI supply chain space, fully automated | TBD | ⬜ Pending Gate 1 | — | |
| 2 | Speed KPI — published in Power BI supply chain space, fully automated | TBD | ⬜ Pending Gate 2 | — | |
| 3 | Splits/Rejects KPI — published in Power BI supply chain space, fully automated | TBD | ⬜ Pending Gate 3 | — | |
| 4 | All three KPIs: no manual intervention required for ongoing publish cadence | TBD | ⬜ Not started | — | Final acceptance criterion for full program |

**Gate 4 status:** ⬜ NOT STARTED — All upstream gates must clear first

---

## KPI Architecture Pattern (reference)

All three KPIs follow the same pipeline pattern established for NPS:

```
Darwin Gold layer
  → RCA Agent (Gemini / Google ADK)
  → BigQuery output table
  → Notification Agent (BUI-93) — email delivery
  → Power BI Dashboard
```

Splits/Rejects must be designed to this pattern when stories are written.

---

## Open Risks & Blockers Summary

| Risk / Blocker | Severity | Date Needed | Notes |
|---------------|----------|-------------|-------|
| BUI-93 enterprise email approval | 🔴 Blocker | Before Apr 29 | Hard gate for NPS pilot |
| BUI-88 contractor code quality | 🟡 Risk | Before Apr 29 | Could delay pilot if defects found late |
| Splits/Rejects stories missing | 🔴 Gap | May 1 | Jun 16 pilot cannot proceed without |
| Speed prototype (BUI-90) validation | 🟡 Risk | May 15 | Must be scheduled to protect Jun 2 Speed pilot |
| Dual-KPI crunch (Jun 2) | 🟡 Risk | May capacity planning | NPS full + Speed pilot on same day |

---

## Rollout Timeline Summary

```
Apr 13  →  Today (this checklist created)
Apr 29  →  NPS Pilot (Supply Chain VPs)
May 1   →  Splits/Rejects stories must exist in Linear [ACTION REQUIRED]
May 15  →  Speed prototype (BUI-90) stakeholder validation deadline
May 19  →  Speed recommended actions (BUI-92) dev-complete deadline
Jun 2   →  NPS Full Rollout (Power BI) + Speed Pilot [DUAL KPI CRUNCH]
Jun 16  →  Splits/Rejects Pilot
Jul 14  →  Final Full Rollout — all 3 KPIs in Power BI
```
