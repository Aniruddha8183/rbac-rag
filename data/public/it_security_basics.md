# IT Security Basics

**Document ID:** `PUB-003`  
**Owner:** IT & Security Team  
**Last Updated:** 2026-11-02  
**Classification:** PUBLIC

## Passwords & Multi-Factor Authentication
Security is every employee's responsibility, especially because Nimbus Labs processes sensitive clinic and patient-adjacent scheduling data.

- **Minimum Password Length:** At least **14 characters** for all corporate accounts (Google Workspace, GitHub, AWS, Keka, Slack, VPN). Passphrases made of 4+ random words are recommended.
- **Password Manager:** Use **1Password Business** (provisioned during onboarding). Never store credentials in browser autofill, plain-text notes, spreadsheets, or Slack DMs.
- **Password Rotation:** Passwords do not expire on a fixed schedule unless there is suspected compromise, exposure in a breach alert, or a security incident.
- **Multi-Factor Authentication (MFA):** Mandatory for **100% of corporate accounts**. Hardware security keys (YubiKey) or TOTP authenticator apps (1Password/Authy) are approved. **SMS OTP is disabled** for GitHub, AWS, and production admin panels due to SIM-swap risk.

## Device Security & MDM
All company-issued laptops (MacBook Pro / ThinkPad) are enrolled in **Kandji/Intune MDM** before handover.
- Full-disk encryption (FileVault on macOS, BitLocker on Windows) must remain enabled at all times.
- Automatic screen lock must trigger after **5 minutes** of inactivity.
- OS security patches must be installed within **7 days** of release (critical zero-day patches within **24 hours**).
- Do not install pirated software, unverified browser extensions, or local file-sharing tools (torrents) on company devices.
- **Personal Devices (BYOD):** Accessing production databases, downloading customer CSV exports, or cloning private source repositories onto personal laptops is strictly prohibited. Slack and Google Calendar are permitted on personal phones only when protected by a device passcode and biometric lock.

## Lost, Stolen, or Compromised Devices (`INC-SEC`)
If a company laptop or phone is lost, stolen, or suspected of being compromised:
1. Report it to the IT Helpdesk (`security@nimbuslabs.example` or `#help-it` + phone hotline) within **2 hours** of discovery.
2. IT will log a security ticket under prefix `INC-SEC-XXXX` and immediately revoke active SSO, Slack, GitHub, and VPN sessions.
3. Remote wipe will be triggered for any device that cannot be confirmed safely recovered within **4 hours** of reporting.
4. For stolen devices, file a local police report (FIR) within 24 hours and share the acknowledgement copy with IT for insurance purposes.

## Phishing & Suspicious Activity
- Never click unexpected links or approve unsolicited MFA push notifications ("MFA fatigue" attacks).
- If you receive a suspicious email or message, **do not forward it** to colleagues. Use the "Report Phishing" button in Gmail or message `#help-it` with the subject line and sender address.
- Employees who accidentally enter credentials on a phishing page must notify IT within **15 minutes** so credentials and sessions can be rotated immediately.

## Data Classification Tiers
| Tier | Description | Examples | Allowed Sharing |
| :--- | :--- | :--- | :--- |
| **PUBLIC** | Safe for external viewing | Marketing pages, public pricing, published blogs | Unrestricted |
| **INTERNAL** | General company operations | Office hours, holiday calendar, onboarding checklists | All Nimbus Labs staff & interns |
| **CONFIDENTIAL** | Business or role-sensitive data | Salary bands, hiring rubrics, incident postmortems, contracts | Explicitly authorized roles only |
| **RESTRICTED** | Regulated / critical secrets | Patient PII, API keys, DB credentials, production encryption keys | Least-privilege systems & break-glass only |

Never paste **CONFIDENTIAL** or **RESTRICTED** data into public AI tools or unapproved third-party websites. Only approved enterprise tools listed in `#help-it` may process internal documents.

## VPN & Remote Work Security
- Connect to the **WireGuard corporate VPN** whenever working from public Wi-Fi (cafes, airports, hotels) or accessing internal staging tools.
- Do not share your office building access badge or let unknown visitors "tailgate" through the Pune office door.
