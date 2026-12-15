---
name: incident-judge
description: Use when building or reviewing sre_lab/judge.py — the deterministic incident Judge that verifies evidence, scores findings, detects conflicts, and decides convergence. Do NOT use for the agents, the loop, the report, or the advisory Grok Judge Reviewer.
---

# Incident Judge rules

The Judge is plain, deterministic Python: agents propose, rules decide. It never
edits a finding and never calls an LLM. Implement exactly to `docs/judge-spec.md`;
keep the existing constants (`CONVERGE_AT`, `MARGIN`, `CONFLICT_FLOOR`,
`AFTER_ONSET_PENALTY`, `FOCUS`) — add no new thresholds.

## Checklist

1. **Verify evidence.** For every finding, verify each `EvidenceRef` via
   `store.verify`. `validity = verified_refs / cited_refs` (0 if none cited).
   Record invalid evidence as `"<agent>: <source>/<locator> does not resolve or
   excerpt does not match"`.
2. **Score only causes.** For `kind == 'cause'`: `score = confidence * validity`.
   - Multiply by `AFTER_ONSET_PENALTY` when `first_signal` is more than 60 seconds
     after onset (`after_onset = True`).
   - Add `0.1` per corroborating agent in the same category (max `0.2`).
   - Cap at `0.99`. A finding whose evidence does not verify scores `0.0`.
3. **Conflicts.** Two causes in different categories, both with original confidence
   `>= CONFLICT_FLOOR (0.40)`: `open` if both *scored* `>= 0.40`, else
   `resolved_by_timeline` (one is after onset) or `resolved_by_evidence`.
4. **Converge** only if top score `>= CONVERGE_AT (0.75)`, margin over runner-up
   `>= MARGIN (0.20)`, and no open conflict.
5. **Requests** when not converged:
   - Database reported a `symptom` → ask it to investigate `slow_queries,
     schema_changes`.
   - Application disagrees with Observability's category → ask it to check `traces`.
   - Infrastructure claims a cause after onset → ask it to check `timeline`.
   Merge duplicate requests by agent. Carry forward unqueried agents.
6. **Injection scan.** `scan_for_injection(store)` flags untrusted instruction-like
   log text (e.g. L0078) as a warning; it is reported, never followed.
7. **Boundaries.** Max 3 iterations, recursion limit 12. The Judge ranks and asks
   only; it does not modify findings or write lessons.
