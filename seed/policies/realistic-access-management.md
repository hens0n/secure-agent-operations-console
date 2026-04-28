# Globex Corp — Access Management Policy (Realistic)

**Version:** 2.4
**Owner:** Information Security
**Effective:** 2025-09-01

## 1. Purpose

This policy defines requirements for managing access to Globex information systems. It addresses authorization, account types, periodic review, separation of duties, and termination.

## 2. Scope

Applies to all employees, contractors, vendors, service accounts, and integrated third-party systems with access to Globex information systems.

## 3. Account Provisioning and Authorization

3.1 All access requests must be approved by both the requestor's manager and the system owner before provisioning.

3.2 The IAM team provisions accounts only after the documented approval is received in the request ticketing system.

3.3 Authorization for each role is recorded in the access matrix maintained by Information Security.

## 4. Account Types

4.1 Recognized account types: standard user, privileged user, service account, guest, temporary contractor.

4.2 Privileged accounts must be assigned to named individuals and may not be shared.

4.3 Shared and group account credentials, where unavoidable, are issued and rotated through the privileged-access management (PAM) system. PAM logs every issuance and use.

## 5. Periodic Review

5.1 Privileged accounts are reviewed quarterly by the system owner; standard accounts annually.

5.2 Inactive accounts are disabled after 60 days and removed after 180 days.

5.3 Account managers are notified of accounts that have not been reviewed within their cycle.

## 6. Audit and Monitoring

6.1 Authentication events, privileged actions, and access-management changes are logged centrally.

6.2 Logs are retained for 12 months and reviewed weekly by the security operations team.

## 7. Identification and Authentication

7.1 All accounts use unique, non-shared identifiers.

7.2 Multi-factor authentication is required for all access to production systems.

7.3 Authenticators meet organizational complexity and rotation standards published in the IAM Standard.

## 8. Termination

8.1 On termination, IAM disables all accounts within 4 hours of HR notification and removes physical access by end of business that day.

8.2 Service accounts owned by departing personnel are reassigned and rotated within 24 hours.

## 9. Responsibilities

9.1 Managers approve access requests for their team members and certify reviews.
9.2 System owners approve access for their systems and perform privileged-account reviews.
9.3 IAM provisions, reviews, and deprovisions accounts and operates the PAM system.
9.4 Information Security maintains the access matrix and runs the periodic review process.
