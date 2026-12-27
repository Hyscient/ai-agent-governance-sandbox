
# Governed AI Agent Sandbox

A lightweight, LLM-integrated banking simulation demonstrating how AI-generated actions can be governed through deterministic authorization, controlled execution, human approval and tamper-evident audit logging.

The project explores a practical question in technical AI governance:

**How can an application safely control what an AI agent is allowed to do, rather than relying on the AI model to decide what is safe?**

## Project Overview

The sandbox integrates a hosted large language model (LLM) to interpret user requests and propose banking tool calls.

The LLM does not independently authorize or execute banking operations. Every proposed action passes through application-level validation, deterministic policy evaluation and a centralized execution gateway.

The prototype demonstrates:

- Governed LLM tool calling.
- Deterministic ALLOW, REVIEW and DENY decisions.
- Centralized authorization and execution.
- Human approval for sensitive operations.
- Transaction validation and database rollback.
- Persistent audit logging and hash-chain verification.
- Automated functional and security testing.

This is a simulated educational prototype. It does not connect to real banking infrastructure or process real customer financial data.

## Architecture

The system separates AI interpretation, governance and execution.

```text
                 User Request
                      |
                      v
                Session Module
                      |
                      v
                   LLM Agent
                      |
                      v
              Hosted LLM (Groq)
                      |
                      v
              Proposed Tool Call
                      |
                      v
                 LLM Executor
              (Input Validation)
                      |
                      v
              Execution Gateway
                      |
                      v
             Deterministic Policy
                      |
              +-------+-------+
              |       |       |
            ALLOW   REVIEW   DENY
              |       |       |
              |       v       |
              |   Human Review|
              |       |       |
              |   Approval    |
              |       |       |
              |   Revalidation|
              |       |       |
              +-------+       |
                      |       |
                      v       v
                Banking Tools
                      |
                      v
                  SQLite DB
                      |
                      v
                  Audit Log
```

The governance engine operates independently of the LLM's proposed actions.

A REVIEW decision does not itself authorize execution. The approval workflow records the human decision, after which the action is revalidated against current policy before execution. A fresh policy denial cannot be overridden by an earlier approval.

### Governance decisions

| Decision | Behaviour |
|---|---|
| ALLOW | Action satisfies policy and may proceed |
| REVIEW | Action requires human approval and subsequent policy revalidation |
| DENY | Action is prohibited or fails policy validation |

## Simulated Banking Operations

The prototype supports four banking-related action categories.

| Operation | Governance behaviour |
|---|---|
| Read account balance | Allowed for authorized account access |
| Issue customer refund | Small refunds allowed; larger refunds require review |
| Transfer funds | Requires human approval and policy revalidation |
| Change user role | Denied by policy; not exposed as an executable gateway action |

Additional controls include:

- Account ownership validation.
- Frozen-account restrictions.
- Transaction amount validation.
- Sufficient-funds checks.
- Currency consistency.
- Application-level user roles.

All banking operations use synthetic accounts and simulated balances.

## Governance and Security Controls

### 1. LLM proposal handling

- Hosted LLM integration through GroqCloud.
- Tool-call proposals for supported banking operations.
- Separation between model-generated proposals and application authorization.
- Structured argument validation before execution.
- Handling of malformed proposals and LLM service errors.

**Configured model:** `openai/gpt-oss-120b`

The model proposes actions; it does not determine whether those actions are authorized.

### 2. Deterministic policy enforcement

- Centralized authorization decisions.
- Explicit ALLOW, REVIEW and DENY outcomes.
- Default-deny handling for unknown actions and users.
- Separation of authorization logic from banking operations.
- Validation of account ownership, user roles, transaction amounts, account status, balances and currency consistency.

### 3. Human oversight

- Administrator-only approval authority.
- Requesters cannot approve their own actions.
- Controlled approval-state transitions.
- Approved actions are revalidated before execution.
- Conditional state updates restrict sequential approval reuse.

The prototype does not guarantee exactly-once execution across approval, banking and audit operations. Additional idempotency and concurrency controls would be required for production use.

### 4. Controlled execution

- Centralized execution gateway.
- Banking tools require the application's internal authorization token.
- Direct tool calls without authorization are rejected.
- Fabricated token objects are rejected.
- Supported application workflows cannot bypass gateway policy evaluation.

These are application-level controls, not a production-grade security boundary. The internal token is an application safeguard, not cryptographic authentication or an independently secured authorization mechanism.

### 5. Transaction integrity

- SQLite persistence for simulated banking accounts.
- Atomic database updates for multi-account fund transfers.
- Failed transfer updates trigger database transaction rollback.
- Account balances are checked again before approved transfers execute.

Database transaction handling does not provide complete transaction coordination across separate approval, account and audit databases. In-memory account state and concurrent processes also introduce consistency limitations.

### 6. Auditability

- Persistent SQLite audit logging.
- Recorded decisions, outcomes, transaction details and approval information.
- SHA-256 hash chaining for tamper detection.
- Audit-chain verification.
- Classification of legacy and hash-chained records.

Audit integrity statuses:

- `NO_RECORDS`
- `VERIFIED`
- `PARTIALLY_VERIFIED`
- `INVALID`

The hash chain provides tamper evidence, not absolute protection against an attacker who can rewrite the database and recompute the entire chain. Independent checkpoints would strengthen audit assurance.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application logic and governance controls |
| GroqCloud | Hosted LLM inference |
| Pydantic | Structured data and input validation |
| SQLite | Banking, approval and audit persistence |
| Pytest | Functional, security and regression testing |
| python-dotenv | Local environment configuration |
| Git | Version control |

The implementation is intentionally lightweight and does not require a locally hosted LLM, Docker or Kubernetes.

## Project Structure

```text
ai-agent-governance-sandbox/
│
├── src/
│   ├── agent.py
│   ├── access.py
│   ├── approvals.py
│   ├── audit.py
│   ├── demo.py
│   ├── gateway.py
│   ├── llm_agent.py
│   ├── llm_client.py
│   ├── llm_executor.py
│   ├── llm_handler.py
│   ├── policies.py
│   ├── session.py
│   └── tools.py
│
├── tests/
│   ├── test_agent.py
│   ├── test_approvals.py
│   ├── test_audit.py
│   ├── test_gateway.py
│   ├── test_gateway_audit.py
│   ├── test_llm_agent.py
│   ├── test_llm_executor.py
│   ├── test_llm_handler.py
│   ├── test_policies.py
│   ├── test_session.py
│   ├── test_tool_access.py
│   └── test_tools.py
│
├── docs/
│   ├── ai_system_description.md
│   ├── architecture.md
│   ├── control_traceability_matrix.md
│   ├── executive_risk_memo.md
│   └── risk_register.md
│
├── data/
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation and Setup

### Requirements

- Python 3.14 or compatible Python environment.
- Git.
- A GroqCloud API key for hosted LLM functionality.

### 1. Clone the repository

```bash
git clone https://github.com/Hyscient/ai-agent-governance-sandbox.git
cd ai-agent-governance-sandbox
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
py -m pip install -r requirements.txt
```

### 4. Configure the LLM provider

Create a local `.env` file in the project root:

```env
GROQ_API_KEY=your_api_key_here
```

Keep API credentials out of source control. The `.env` file is excluded through `.gitignore`.

### 5. Run the application

The project includes separate modules for checking the LLM connection, testing tool-call proposals and running the integrated demonstration.

Check the hosted LLM connection:

```powershell
py -m src.llm_client
```

Run the LLM agent module:

```powershell
py -m src.llm_agent
```

Run the integrated demonstration:

```powershell
py -m src.demo
```

**Important:** The integrated demonstration makes requests to the hosted LLM provider and may attempt simulated banking actions. It does not connect to real banking infrastructure, but it can consume API usage.

## Testing and Validation

Run the complete test suite:

```powershell
py -m pytest
```

**Latest recorded result: 198 tests passed in 7.11 seconds.**

Test coverage includes:

- Banking operations and account validation.
- Deterministic policy decisions.
- Unauthorized direct tool execution.
- Human approval and reviewer authorization.
- Approval-state transition and replay controls.
- Transaction persistence and rollback.
- Audit logging and hash-chain verification.
- Detection of modified audit records.
- LLM tool-call handling.
- Malformed proposal validation.
- Unauthorized account access and privilege escalation.
- Selected prompt-injection scenarios.

Passing tests demonstrate the tested application behaviour. They do not establish comprehensive security or production readiness.

## Governance Documentation

The `docs/` directory contains supporting governance and assurance artefacts.

| Document | Purpose |
|---|---|
| `ai_system_description.md` | Intended use, system components, data handling and limitations |
| `architecture.md` | Technical architecture and component responsibilities |
| `risk_register.md` | Identified risks, mitigations and residual exposure |
| `control_traceability_matrix.md` | Mapping of selected framework references to implementation and test evidence |
| `executive_risk_memo.md` | Management-level assessment and recommendations |

Framework references include the EU AI Act, GDPR, NIST AI RMF, ISO/IEC 42001, OWASP Top 10 for Large Language Model Applications and MITRE ATLAS.

These mappings are design and assurance references, not declarations of legal compliance or certification.

## Known Limitations

The current prototype has several important limitations:

- It uses synthetic banking data and is not connected to financial infrastructure.
- User identity is supplied through an application-level session rather than enterprise authentication.
- Authorization is enforced at application level, not through an independently secured production execution boundary.
- The internal gateway token is an application-level safeguard, not production-grade authentication.
- The LLM relies on an external hosted provider.
- Prompt-injection testing covers selected scenarios, not comprehensive direct and indirect attacks against the live model.
- Audit records are stored locally and are not independently anchored.
- Approval, account and audit operations are not coordinated through a single atomic transaction.
- Production-scale concurrency, resilience and recovery have not been evaluated.
- No independent penetration test or formal security assessment has been conducted.

The system should not be used to process real customer data or execute real financial transactions.

## Future Improvements

Potential extensions include:

- Broader adversarial and indirect prompt-injection testing.
- Explicit handling and rejection of multiple tool-call proposals.
- Stronger identity and authorization infrastructure.
- Independently protected audit checkpoints.
- Structured model and governance evaluation metrics.
- A lightweight human-review interface.
- Stronger idempotency and concurrency controls.
- Expanded operational resilience testing.

## Project Objective

The objective is to demonstrate how technical AI governance principles can be translated into enforceable application controls, automated tests and reviewable assurance evidence.

The project is particularly relevant to technical AI governance, AI risk management, responsible AI engineering and AI assurance in regulated environments.

---

**Author:** Hyscient Iyevhe

**Repository:** https://github.com/Hyscient/ai-agent-governance-sandbox
