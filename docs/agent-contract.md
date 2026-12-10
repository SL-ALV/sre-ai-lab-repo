# LangChain SRE agent contract

Each agent subclasses `BaseAgent` with `name`, `category`, `SYSTEM_PROMPT`, and `tools(store,ctx)`; do not override `investigate()`.
The factory calls `langchain.agents.create_agent` with `ToolStrategy(FindingOut)` and `recursion_limit=12`.

## Tools

`build_tools(store,actor)` returns a dict of nine `StructuredTool` objects; each tool reads only through `EvidenceStore` with `actor=actor` and returns JSON text.

- `get_alert`: alert dict.
- `get_threshold_breaches`: first point above `error_rate_pct` and `p99_ms` threshold, sorted by time; returns `first_breaches` with `series, threshold, ts, value, locator, excerpt`, and `onset`. Locator is `series@ts`; excerpt is `"value": <value>`.
- `get_failing_trace_breakdown`: failing traces with `status >= 500`, `share_pct` per span component, and `dominant`.
- `get_service_changes`: changes matching alert service.
- `get_error_logs(limit=20)`: `note` contains UNTRUSTED; `total`, `signatures`, `lines` (limit clamped 1..50).
- `get_infra_events`: sorted events.
- `get_db_pool`: `instance, pool, replication_lag_s, locks`.
- `get_slow_queries`: slow queries with before/after plan and latency.
- `get_schema_changes`: schema migrations.

## Agents

| Agent | First-pass tools | First pass | Deeper focus |
|---|---|---|---|
| Observability | threshold breaches, failing traces | `attribution`, `first_signal=onset`, **finding category=dominant span component**, 0.7 with 2+ failing traces else 0.6 | none |
| Application | alert, service changes, error logs | changes **30 minutes before to 15 minutes after onset** -> `cause` 0.55, `first_signal=change timestamp`; none -> `symptom` 0.3 | `traces` or `timeline`: add failing trace breakdown. Change after onset -> `no_fault` 0.1; handler not dominant -> `supporting` in dominant category 0.3 |
| Infrastructure | alert, infra events | evictions after pressure -> `cause` 0.7; pressure only -> `cause` 0.45; none -> `no_fault` | `timeline`: warning after onset -> `consequence` 0.15 |
| Database | db pool | saturated -> `symptom` 0.5; otherwise `no_fault` | `slow_queries`/`schema_changes`: add both tools. 10x regression with preceding DROP INDEX -> `cause` 0.85, first signal=schema change |

Every finding cites exact evidence record IDs and verbatim excerpts. No agent may write or remediate.
