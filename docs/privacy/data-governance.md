# Privacy and Data Governance

**Status:** Product policy baseline; jurisdiction-specific legal review required.

## Principles
Purpose limitation, minimization, transparency, user control, security by design, and no sale of private conversation data.

## Data categories
Account/authentication; settings; conversations; memory/reports; consent/permissions; operational metadata/audit; billing; external integration tokens/imports. Before production, document purpose, access, retention, location, and deletion for every category.

## Consent
Sensitive memory requires explicit, specific, informed, revocable consent. Connector access is separate from permission to store imported data in long-term memory.

## User controls
Access, correction, export, deletion, and temporary deactivation. Support readable and structured export. API access must be scoped and revocable.

## Deletion
Cover primary records, derived memory, indexes, caches, reports, and connected copies under Wanger control. Backups expire on a published schedule; restored backups must reapply deletion tombstones before service resumes. Legal exceptions must be narrow, documented, and disclosed.

## Administration
No routine human access to private conversation content. Investigate with metadata first. Exceptional access must be justified, minimum necessary, time-limited, approved, audited, and disclosed when safe and lawful.

## Cross-product boundary
A shared Wanger account does not authorize sharing Overthinkers conversations or memory with other products.

## Jurisdiction
Assess privacy, consumer, health, AI, transfer, and age-related requirements before launch in each market. This document is not legal advice.
