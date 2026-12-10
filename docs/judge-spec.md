# Deterministic Judge and bounded loop

- Verify every EvidenceRef via `store.verify`. Validity = verified / cited. Invalid evidence listed.
- Score only `cause`: confidence * validity; multiply by 0.3 when `first_signal` is more than 60 seconds after onset; add 0.1 per corroborating agent in the same category (max 0.2); cap 0.99.
- Conflict = two causes in different categories with original confidence >= 0.4; open if both scored >= 0.4; otherwise `resolved_by_timeline` or `resolved_by_evidence`.
- Converge only if top >= 0.75, margin over runner-up >= 0.2, and no open conflict.
- If not converged, ask the Database agent to investigate `slow_queries, schema_changes` when it reported a symptom; ask Application to check `traces` if it disagrees with Observability; ask Infrastructure to check `timeline` if it claims a cause after onset.
- Maximum 3 iterations. Agent recursion limit 12. Carry forward unqueried agents; merge duplicate requests by agent.
- Human-confirmed lessons only. Hints unlock deeper tools; they never raise confidence.
- Consolidated report: probable cause, verified evidence, conflicts, confidence, iteration history, read-only checks, proposed actions requiring human approval, human decision.
- Optional Grok Judge Reviewer is separate and advisory-only; it cannot change deterministic outputs or execute tools.
