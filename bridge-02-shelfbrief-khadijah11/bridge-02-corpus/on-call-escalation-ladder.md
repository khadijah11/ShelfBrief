---
doc_id: on-call-escalation-ladder
title: On-Call Escalation Ladder
effective_date: 2026-01-01
status: current
---

# On-Call Escalation Ladder

This document defines who gets paged, in what order, and for what severity of incident. It applies to both production incidents (ticketing platform, asset database) and facilities incidents (office access, power, internet at the Pune office).

## 1. Severity definitions

- **SEV1** — client-facing outage or data-loss risk affecting more than one client account.
- **SEV2** — degraded service for a single client account, or an internal tool outage blocking more than 5 staff.
- **SEV3** — minor bug or single-user issue with a workaround available.
- **FAC1** — facilities incident that blocks work for the whole Pune office (power, internet, building access).

Misclassifying severity to get faster attention is treated as a process issue and reviewed in the postmortem, not rewarded with a faster response.

## 2. Who owns paging

Only the on-call engineer, the on-call IT Operations lead, or a department head may trigger a page. Individual staff should never page directly — they open a ticket or post in #it-helpdesk, and the on-call rotation owner decides whether it meets the paging bar.

## 3. Production incident ladder (SEV1/SEV2)

1. **First 5 minutes**: on-call engineer acknowledges in #incidents and starts triage.
2. **15 minutes, unresolved**: on-call engineer pages the secondary on-call (next person in the PagerDuty rotation).
3. **30 minutes, unresolved SEV1 only**: page the Engineering Director.
4. **60 minutes, unresolved SEV1 only**: the Engineering Director decides whether to notify affected clients directly; the Sales account owner is looped in for messaging, not for technical decisions.

SEV3 incidents are never paged — they're triaged during normal working hours from the ticket queue.

## 4. Facilities incident ladder (FAC1)

1. Report to the Pune office facilities lead via the #facilities channel first — most FAC1 issues (power, building access) are resolved by building management within the hour and do not need IT involvement.
2. If the issue affects internet connectivity specifically, and lasts more than 30 minutes, the facilities lead pages the on-call IT Operations lead.
3. Remote staff are not affected by Pune FAC1 incidents and should continue normal work; do not page anyone about a Pune office issue if you are working remotely that day.

## 5. What does not warrant a page

The following are always ticket-queue items, never pages, regardless of how urgent they feel to the person reporting them:

- VPN connectivity issues for a single user (see the VPN and Device Access Runbook for troubleshooting steps).
- A single employee's laptop hardware failure.
- Password resets or MFA re-enrollment.
- Slow performance that does not fully block work.

## 6. Rotation and coverage

The on-call rotation covers one engineer and one secondary at all times, in weekly shifts starting Monday 9am IST. The rotation schedule lives in PagerDuty, not in this document — do not rely on a cached copy of the schedule from an old planning doc.

Coverage gaps (rotation gap, holiday overlap) must be flagged in #it-helpdesk at least 3 business days ahead by the outgoing on-call engineer, so a replacement can be arranged before the gap starts.

## 7. Postmortems

Every SEV1 and SEV2 incident gets a written postmortem within **5 business days**, owned by whoever was on-call when the incident started — not by whoever eventually fixed it, if that was a different person. Postmortems are blameless and reviewed in the weekly engineering sync, never used in performance reviews.

## 8. Escalating an escalation

If you believe the ladder above was not followed correctly for a past incident — wrong severity assigned, a page that skipped a step, wrong owner assigned a postmortem — raise it with the Engineering Director directly. This is the one case where going straight to a department head, rather than through #it-helpdesk, is expected.

## 9. Worked example

A single-client outage is reported at 2:00pm. The on-call engineer classifies it SEV2 and acknowledges in #incidents by 2:04pm. At 2:15pm it is still unresolved, so the secondary on-call is paged per Section 3. Because this is SEV2, not SEV1, the Engineering Director is not paged at the 30-minute mark even though the clock has passed — that escalation step only applies to SEV1. The incident resolves at 2:50pm, and the on-call engineer who acknowledged it at 2:04pm owns the postmortem, due within 5 business days per Section 7, even though a colleague ended up applying the actual fix.

## 10. FAQ

**Q: I'm not sure if my issue is SEV2 or SEV3 — what do I do?**
A: Post in #incidents with a description; the on-call engineer classifies it. Do not self-classify as SEV2 to get faster attention.

**Q: Can a Sales account owner request a page directly for an angry client?**
A: No. Sales can post context in #incidents, but only the roles listed in Section 2 can trigger a page.

**Q: Does a FAC1 incident at the Pune office ever get escalated to the Engineering Director?**
A: Only if it becomes a connectivity outage lasting more than 30 minutes and blocking production work — otherwise it stays with facilities and IT Operations.
