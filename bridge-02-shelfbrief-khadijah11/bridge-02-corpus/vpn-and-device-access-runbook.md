---
doc_id: vpn-and-device-access-runbook
title: VPN and Device Access Runbook
effective_date: 2026-01-01
status: current
---

# VPN and Device Access Runbook

This runbook is maintained by IT Operations and covers remote access setup, device enrollment, and the exception process for split-tunnel VPN configurations. It applies to all staff who work outside a Northline Desk office more than one day per week.

## 1. Overview

Northline Desk requires all remote connections to internal systems (ticketing platform, asset database, finance tools) to go through the company VPN. Direct access without VPN is blocked at the network edge and will show as a connection timeout, not an authentication error — do not confuse the two when troubleshooting.

## 2. Prerequisites

Before requesting VPN access you need: a company-issued or enrolled personal device (see Section 5), an active Okta account, and a completed security-awareness training module, which is renewed annually.

## 3. Standard VPN client setup

1. Install the "NorthlineConnect" client from the internal software portal.
2. Sign in with your Okta credentials and approve the push notification on your phone.
3. Select the "Full Tunnel" profile unless you have an approved exception (see Section 4).
4. Confirm connectivity by opening the internal status page at status.internal.northlinedesk.example.

Most new employees never need anything beyond this section. The remaining sections cover less common cases.

## 4. Split-tunnel exception scope

A small number of roles legitimately need a split-tunnel configuration — routing only internal traffic through the VPN while other traffic uses the local network directly. This is common for engineers running local Docker networks that conflict with the VPN's IP range, and for staff on shared or metered home connections where full-tunnel would be wasteful.

Split-tunnel is not granted by default because it reduces the traffic visibility that IT Security relies on for incident response. It is an exception, not a preference, and slowness alone is never sufficient justification on its own.

## 5. Mobile device enrollment

Personal phones used for Okta push approval or reading work email must be enrolled in the mobile device management (MDM) profile. Enrollment takes about 10 minutes and requires accepting a remote-wipe consent screen — this only wipes the managed work profile, not your personal data, if you offboard or lose the device.

## 6. Certificate renewal

VPN client certificates expire every 12 months. You will get an automated reminder email 14 days before expiry. Renewal is self-service from within the NorthlineConnect client under Settings → Certificates → Renew. If renewal fails twice, open a helpdesk ticket rather than retrying a third time, since repeated failed renewals can lock the certificate slot.

## 7. Requesting a split-tunnel exception

To request the split-tunnel exception described in Section 4:

1. File a ticket in the **#it-helpdesk** channel or ticketing portal, category "VPN — Split Tunnel Exception."
2. Include your manager's name and a one-line reason (e.g., "local Docker network conflicts with VPN subnet").
3. Your manager must reply with sign-off in the same ticket thread — a verbal or Slack DM approval is not sufficient for the audit trail.
4. IT Operations reviews and applies the exception within **2 business days** of receiving manager sign-off. There is no expedited path for this specific request type.
5. Exceptions are reviewed and can be revoked at the next quarterly access review if the original justification no longer applies.

## 8. Common connection errors

- **"Timeout" on internal URLs**: usually means the VPN never connected — check the client status icon, not the browser error.
- **Push notification never arrives**: check that Okta Verify has notifications enabled; a stale phone number in Okta is a common cause after a device swap.
- **Connects but internal tools are still unreachable**: likely a stale DNS cache — restart the NorthlineConnect client rather than the whole laptop.

## 9. Escalation path

If none of the above resolves the issue within 15 minutes, escalate in **#it-helpdesk** with the tag `@it-oncall`. Do not page the on-call engineer directly for VPN issues — see the On-Call Escalation Ladder for what does and does not warrant a page.

## 10. Offboarding and device wipe

When an employee leaves, or a device is reported lost, IT Operations triggers a remote wipe of the managed work profile within 4 hours of notification. Personal devices under BYOD enrollment only have the work profile wiped, never the full device.

## 11. FAQ

**Q: Can I use split-tunnel just because full-tunnel feels slow?**
A: No — see Section 4. Slowness alone is not an approved justification; file a ticket only if you believe there's a specific technical conflict, such as a Docker network collision.

**Q: Does the split-tunnel exception apply automatically to my next device?**
A: No. Exceptions are tied to a specific device and are re-requested on device refresh, following the same process in Section 7.

**Q: Who approves the exception if my manager is out?**
A: Your manager's manager may sign off in the same ticket thread; IT Operations does not accept a peer's sign-off as a substitute.
