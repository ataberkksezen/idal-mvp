# Data-sharing consent (draft for a human to send; not legal advice, have counsel review)

**Purpose.** [Team name] is assessing whether cost-aware multi-source delivery would lower your content-delivery spend. We ask for one to three months of delivery bills and a request-log sample so we can replay your workload with your real prices.

**What we ask for**
- Bills: GB, requests, storage and commitments per provider, region and tier (`bill_template.csv`).
- A workload log sample: object sizes, request times, slack or deadlines, concurrency, coarse geography (`workload_log_template.csv`). No end-user personal data is needed. Please remove IP addresses, user IDs, emails and device identifiers, or let us pseudonymise them with `anonymise.py` on your own machine first.

**How we handle it**
- The data is stored only on [named machine(s)], in an access-restricted, unsynced folder. It is not committed to any repository and not uploaded to any external or AI service.
- Identifiers are pseudonymised before analysis. Free-text fields are dropped.
- Only [named people] can access it.
- We use it only for this assessment. The output is a report for you. Any aggregate we publish, if you allow it, is anonymous and cannot be traced to you.
- We delete the raw and pseudonymised data within [90] days of the report, or sooner on request, and confirm the deletion in writing.

**Your choices**
- [ ] I agree to share the data above for this assessment.
- [ ] I allow anonymous aggregate figures from my data to appear in [Team]'s findings.
- [ ] I want to review the report before any aggregate is used.

You may withdraw at any time. We then delete your data and leave it out of any aggregate not yet published.

Company: ______  Name and role: ______  Signature: ______  Date: ______
