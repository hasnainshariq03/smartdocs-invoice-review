# Questions & Assumptions · Hasnain Shariq

No customer answers were provided with the challenge. Proposed questions and the temporary prototype decisions:

| Question for the council | Working assumption |
| --- | --- |
| What system of record tells us an invoice was received, approved or paid? Can we access supplier IDs and historical records? | Use a new local register with four fictional entries seeded as paid. Match by normalized supplier and invoice ID. Local records are not evidence of actual payment. |
| Can invoice numbers be reused across supplier branches? How should corrections, reissues, credit notes and repeat invoices be handled? | No automatic override in this demo. A possible match is a stop-and-check case. Do not silently approve it. |
| Who can approve exceptions, and what do clerks need to verify? | A clerk compares the original with the extracted draft. Blank fields, mismatched totals and suspected duplicates block recording until handled. No payments are triggered. |
| What range of languages, date formats, taxes, discounts and tolerances is typical? | English, single-currency documents and nonnegative decimal amounts. Assume USD when the code is unreadable; an amber flag requires confirmation. Keep explicit currency codes and do not convert. Use ISO dates after review; any nonzero variance up to $0.02 is amber, and larger differences block recording. |
| Can we use redacted examples, or send any files to a cloud vendor? What retention and deletion rules apply? | Fictional materials only; local processing, no original-file storage. The local register stores structured data and must not be shared as a populated file. |
| What does a useful rollout look like? | Measure clerk review time, field corrections, and duplicate false positives on a redacted, representative sample before connecting a production system. |
