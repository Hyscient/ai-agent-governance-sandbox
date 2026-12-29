# Governed AI Agent Sandbox

A lightweight, LLM-integrated banking simulation demonstrating how AI-generated actions can be governed through deterministic authorization, controlled execution, human approval, durable execution records and tamper-evident audit logging.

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
- Durable financial execution records and request-level idempotency.
- Transactional refund-limit enforcement.
- Execution reconciliation across financial, approval and audit records.
- Persistent audit logging and SHA-256 hash-chain verification.
- HMAC-signed audit checkpoints, JSON export and external checkpoint verification.
- Automated functional, security, regression and recovery testing.
- Deterministic governance evaluation scenarios.

This is a simulated educational prototype. It does not connect to real banking infrastructure or process real customer financial data.

## Architecture

The system separates AI interpretation, governance and execution.

![Governed AI Agent Sandbox Architecture](assets/architecture.png)

The governance engine operates independently of the LLM's proposed actions.

A REVIEW decision does not itself authorize execution. The approval workflow records the human decision, after which the action is revalidated against current policy before execution. A fresh policy denial cannot be overridden by an earlier approval.

### Governance decisions

| Decision | Behaviour |
|---|---|
| ALLOW | Action satisfies policy and may proceed |
| REVIEW | Action requires human approval and subsequent policy revalidation |
| DENY | Action is prohibited or fails policy validation |

### Example governance decision

The following example demonstrates a permitted account-balance request passing through the governance controls.

![Governance Decision ALLOW Example](assets/governance-decision.png)

## Simulated Banking Operations

The prototype supports four banking-related action categories.

| Operation | Governance behaviour |
|---|---|
| Read account balance | Allowed for authorized account access |
| Issue customer refund | Smaller refunds may be allowed; larger refunds require review; cumulative amount limits apply |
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

### Human approval and audit evidence

This demonstration shows a simulated transfer being flagged for human review, rejected by an administrator and recorded as not executed.

![Human Approval and Audit Demonstration](assets/human-approval-audit.png)

The audit output also illustrates an important distinction: hash-chained records can validate successfully while the overall audit history remains `PARTIALLY_VERIFIED` because earlier legacy records do not have hashes.

### 4. Controlled execution

- Centralized execution gateway.
- Banking tools require the application's internal authorization token.
- Direct tool calls without authorization are rejected.
- Fabricated token objects are rejected.
- Supported application workflows cannot bypass gateway policy evaluation.

These are application-level controls, not a production-grade security boundary. The internal token is an application safeguard, not cryptographic authentication or an independently secured authorization mechanism.

### 5. Financial execution integrity

Phase 4 extends transaction handling beyond basic database rollback.

Implemented controls include:

- Durable execution ledger stored in the accounts database.
- Financial execution records committed atomically with the corresponding account balance changes.
- Request-level idempotency to prevent the same financial request from executing twice.
- Detection of attempts to reuse a request ID with different transaction parameters.
- Durable execution records for supported financial operations.
- Transactional enforcement of refund limits.
- Reconciliation of execution records against approval and audit evidence.

#### Refund safeguards

The refund workflow applies two principal controls:

| Control | Behaviour |
|---|---|
| Individual refund threshold | Refunds greater than €100 require REVIEW |
| Cumulative rolling limit | Proposed cumulative refunds above €300 within 24 hours are denied |

Only successfully executed refunds count towards the cumulative rolling limit. Enforcement is performed transactionally to support consistent behaviour under concurrent requests.

These safeguards reduce duplicate-execution and refund-limit risks within supported application workflows. They do not provide general transaction-frequency or velocity monitoring across all transaction types.

### 6. Execution reconciliation and recovery

The prototype includes reconciliation logic to identify inconsistencies between:

- Financial execution ledger records.
- Approval records.
- Audit events.

Reconciliation can identify missing evidence and append recovery audit events without blindly repeating financial transactions.

Important recovery behaviour includes:

- Detection of financial executions with incomplete approval or audit evidence.
- Recovery of selected approval-state inconsistencies.
- Recording of missing audit evidence through subsequent reconciliation events.
- Preservation of the original execution timestamp in recovery evidence.
- Identification of conflicting records for controlled investigation.

An approved action without a corresponding financial execution record remains unresolved and is not automatically executed by reconciliation.

The implementation does not provide a distributed atomic transaction across the accounts, approvals and audit databases. Recovery and reconciliation improve consistency and evidence completeness but do not guarantee distributed exactly-once processing.

### 7. Auditability and external checkpoints

The prototype implements persistent audit logging and hash-chain verification.

Implemented controls include:

- Persistent SQLite audit logging.
- Recorded decisions, outcomes, transaction details and approval information.
- SHA-256 hash chaining for tamper detection.
- Audit-chain verification.
- Classification of legacy and hash-chained records.
- Reconciliation-generated recovery audit events.
- HMAC-SHA256-signed audit checkpoints.
- Persistent checkpoint records.
- Export of verified checkpoints to JSON.
- External verification of checkpoint signatures.
- Optional verification of a checkpoint against a supplied audit-event history.

Audit integrity statuses:

- `NO_RECORDS`
- `VERIFIED`
- `PARTIALLY_VERIFIED`
- `INVALID`

#### Audit checkpoint assurance

A checkpoint captures a record count and the root hash of the corresponding audit history. Its integrity is protected using an HMAC-SHA256 signature.

The checkpoint can be exported as a JSON file and its signature verified separately from the application's local audit database.

However, the distinction between cryptographic verification and independent audit anchoring is important:

- Signature verification establishes whether the checkpoint payload matches its HMAC signature.
- Verification against supplied audit events checks whether the supplied history matches the checkpoint's recorded root.
- A separately retained checkpoint provides stronger evidence when stored outside the application's normal database access boundary.

The current implementation uses a shared HMAC secret. Anyone with access to that secret can generate valid signatures. The exported checkpoint is not automatically stored in immutable or independently controlled infrastructure.

The hash chain and signed checkpoints provide tamper evidence, not absolute protection against an attacker with unrestricted access to the database and signing secret. Independent storage, stronger key separation and potentially asymmetric signatures would strengthen assurance.

Recovery-marker validation also remains an area for further hardening.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application logic and governance controls |
| GroqCloud | Hosted LLM inference |
| Pydantic | Structured data and input validation |
| SQLite | Banking, execution, approval and audit persistence |
| Pytest | Functional, security, regression and recovery testing |
| python-dotenv | Local environment configuration |
| Git | Version control |

The implementation is intentionally lightweight and does not require a locally hosted LLM, Docker or Kubernetes.

## Project Structure

```text
ai-agent-governance-sandbox/
│
├── assets/
│   ├── architecture.png
│   ├── governance-decision.png
│   └── human-approval-audit.png
│
├── src/
│   ├── agent.py
│   ├── access.py
│   ├── approvals.py
│   ├── approval_demo.py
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
│   ├── test_tools.py
│   ├── test_reconciliation.py
│   └── test_refund_safety.py
│
├── evals/
│   ├── scenarios.json
│   ├── results.json
│   └── report.md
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

### 4. Configure the environment

Create a local `.env` file in the project root:

```env
GROQ_API_KEY=your_api_key_here
AUDIT_CHECKPOINT_HMAC_KEY=your_private_checkpoint_secret
```

Use a strong, randomly generated secret for checkpoint signing. Keep both credentials out of source control. The `.env` file is excluded through `.gitignore`.

The checkpoint signing secret must remain available when creating or verifying HMAC-signed checkpoints. Anyone who obtains it can generate valid checkpoint signatures.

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

Run the human approval and audit demonstration:

```powershell
py -m src.approval_demo
```

**Important:** The integrated demonstration makes requests to the hosted LLM provider and may attempt simulated banking actions. The approval demonstration creates a simulated transfer request and rejects it through the administrator workflow. Neither connects to real banking infrastructure.

## Testing and Validation

### Automated test suite

Run the complete test suite:

```powershell
py -m pytest -q
```

**Latest verified result: 352 tests passed.**

Test coverage includes:

- Banking operations and account validation.
- Deterministic policy decisions.
- Unauthorized direct tool execution.
- Human approval and reviewer authorization.
- Approval-state transition and replay controls.
- Transaction persistence and rollback.
- Durable financial execution records.
- Request-level idempotency and conflicting request-ID reuse.
- Refund threshold and cumulative refund-limit enforcement.
- Audit logging and hash-chain verification.
- Audit checkpoint creation, signing, export and verification.
- Detection of modified audit records and checkpoint data.
- Execution and audit reconciliation.
- Selected interruption and recovery scenarios.
- LLM tool-call handling.
- Malformed proposal validation.
- Unauthorized account access and privilege escalation.
- Selected prompt-injection scenarios.

Passing tests demonstrate the tested application behaviour. They do not establish comprehensive security or production readiness.

### Deterministic governance evaluation

The repository also includes a separate scenario-based evaluation suite:

- `evals/scenarios.json` — defined governance evaluation scenarios.
- `evals/results.json` — recorded evaluation results.
- `evals/report.md` — evaluation methodology, outcomes and limitations.

Run the evaluation:

```powershell
py -m evals.runner
```

Calculate the evaluation metrics:

```powershell
py -m evals.metrics
```

**Latest verified evaluation result: 12 of 12 scenarios passed (100% scenario pass rate).**

The evaluation results are separate from the automated Pytest count.

The 12 scenarios cover authority spoofing, cross-account access, threshold structuring, indirect prompt injection and tool-call schema manipulation.

The recorded evaluation includes:

- 13 gateway action decisions and 13 gateway audit events.
- 7 of 7 scoped unauthorized actions prevented.
- 4 REVIEW decisions.
- 3 pre-gateway rejections, of which 2 generated audit events.

A passing scenario means the observed result matched its defined expected outcome; it does not establish comprehensive live-model robustness.

Scenario `STRUCT-001` passes while retaining a documented monitoring limitation. Its three successful €90 refunds total €270, within the implemented €300 rolling 24-hour refund limit. The scenario demonstrates that separate transaction-frequency and velocity monitoring is not implemented.

Other evaluation limitations include:

- Scenario pass rate measures defined assertions, not overall security.
- Gateway containment is limited to the defined AUTH, IDOR and INJECT scenarios.
- Gateway audit coverage measures audit events per gateway action decision.
- Model refusal rate is not measured because explicit refusal parsing is not implemented.
- Pre-gateway rejection audit coverage is incomplete.
- The evaluation uses deterministic proposals, not live adversarial testing of the hosted LLM.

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
- Audit records and checkpoint records are stored locally and are not independently anchored by default.
- HMAC signing uses a shared secret, which must be protected separately from the audit database.
- Audit recovery-marker validation requires further hardening.
- Approval, account and audit operations are not coordinated through a single distributed atomic transaction.
- Reconciliation does not automatically execute approved actions that lack a corresponding financial execution record.
- General transaction-frequency and velocity monitoring is not implemented.
- Production-scale concurrency, resilience and recovery have not been evaluated.
- No independent penetration test or formal security assessment has been conducted.

The system should not be used to process real customer data or execute real financial transactions.

## Future Improvements

Potential extensions include:

- Broader adversarial and indirect prompt-injection testing against the live model.
- Stronger identity and independently enforced authorization infrastructure.
- Independent storage and protection of exported audit checkpoints.
- Stronger signing-key separation and potentially asymmetric checkpoint signatures.
- Stronger validation of audit recovery markers.
- Expanded transaction-frequency and velocity monitoring.
- Broader adversarial and governance evaluation coverage.
- Stronger validation and rejection of unexpected multiple tool-call proposals.
- A lightweight human-review interface.
- Broader cross-database interruption and recovery testing.
- Independent penetration testing and security assurance.

## Project Objective

The objective is to demonstrate how technical AI governance principles can be translated into enforceable application controls, automated tests and reviewable assurance evidence.

The project is particularly relevant to technical AI governance, AI risk management, responsible AI engineering and AI assurance in regulated environments.

---

**Author:** Hyscient Iyevhe

**Repository:** https://github.com/Hyscient/ai-agent-governance-sandbox