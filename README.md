# SRE Role-Based Lab: Multi-Agent Incident Diagnosis

Welcome to the Breezewood Hotels SRE role-based lab. This is your **participant starter repository**. Follow the SRE HTML Implementation Guide in order to build four read-only LangChain agents, an evidence-validating Judge, a bounded adaptive loop and a consolidated report.

## Prerequisites
- Python 3.11 or later, Cursor Agent, Git, GitHub CLI.
- xAI Grok 4.6 API key (`XAI_API_KEY`), provisioned through your approved training process.
- Internet access for Python dependencies and the xAI API.

## Set up
1. Open this repository root in Cursor.
2. Create a virtual environment and install dependencies:

    python -m venv .venv
    # Windows PowerShell: .venv\Scripts\Activate.ps1
    # macOS/Linux: source .venv/bin/activate
    pip install -r requirements.txt

3. Set `XAI_API_KEY` privately in your terminal (never commit it). The default model is `xai:grok-4.6`.
4. Run:

    python -m sre_lab.cli model-check
    python -m unittest discover -s tests -t .
    python -m sre_lab.cli list

The starter tests pass with the unfinished exercise modules skipped. The `diagnose` command is intentionally incomplete until you build the loop and report.

## Build order
| Step | File(s) you build | Check |
|---|---|---|
| 1 | `.cursor/rules/sre-guardrails.mdc` | Review read-only rule |
| 2 | `docs/inc-4821-timeline.md` | MCP evidence timeline |
| 3.2 | `sre_lab/agents/tools.py` | `python -m unittest tests.test_tools_contract -v` |
| 3.3 | `sre_lab/agents/factory.py` | Next agent run |
| 3.4 | Skill + `observability.py` | `python -m sre_lab.cli agent observability INC-4821` |
| 3.5 | `database.py` | `python -m sre_lab.cli agent database INC-4821 --focus slow_queries schema_changes` |
| 3.6 | `application.py`, `infrastructure.py` | Individual agent runs |
| 4 | Judge Skill + `judge.py` | `python -m sre_lab.cli judge-once INC-4821` |
| 5 | `memory.py`, `loop.py` | `python -m sre_lab.cli trace INC-4821 --no-memory` |
| 6 | `report.py` | `python -m sre_lab.cli diagnose INC-4821` |
| Final | Optional Grok Judge Reviewer | `python -m sre_lab.judge_llm INC-4821` |

## Read-only and approval boundaries
All agent tools must use `EvidenceStore`. The guard blocks writes. The optional reviewer requires explicitly verified evidence IDs in the report; if the report omits these it safely returns unavailable. The deterministic Judge makes the core decision; the Grok Judge Reviewer can only provide an advisory critique and cannot override it. Human approval is required for any remediation.

## Working with Grok
`SRE_LAB_MODEL=xai:grok-4.6` is the default. The offline reference model can be selected with `SRE_LAB_MODEL=offline` for reproducible tests and troubleshooting. Reference outputs in the HTML guide were captured with a deterministic reference implementation; hosted Grok wording may vary.

## Repository contents
- `incidents/`: three synthetic incidents.
- `sre_lab/`: platform, starter agent classes, Judge, loop and report modules.
- `mcp/evidence_server.py`: read-only incident-evidence MCP server for Cursor.
- `docs/`: contracts and specifications.
- `tests/`: baseline and tool-contract tests.
- `.cursor/`: MCP configuration and locations for your project rule and Skills.

Do not modify the incident data, `guard.py`, `models.py`, `evidence.py`, or the provided test contracts to force a result.
