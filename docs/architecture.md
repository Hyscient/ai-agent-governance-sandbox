# System Architecture

## 1. Overview

The Governed AI Agent Sandbox is a modular Python prototype demonstrating governance controls for an AI-assisted banking application.

Its central design principle is the separation of action proposal, authorization, and execution.

The application combines an optional LLM-based agent with a deterministic governance engine. The agent interprets user requests and proposes structured actions, while the governance engine independently evaluates whether those actions may proceed.

The LLM does not have authority to approve or execute banking operations directly. The execution gateway enforces the governance decision before invoking the simulated banking tools.

The prototype uses Python, Pydantic, SQLite, and a hosted GroqCloud LLM integration.

## 2. Architecture Diagram

```mermaid
flowchart TD
    A[User Request] --> B[LLM Agent or Deterministic Request Layer]
    B --> C[Structured Action Proposal]
    C --> D[Execution Gateway]
    D --> E[Policy Engine]

    E -->|ALLOW| F[Banking Tools]
    E -->|REVIEW| G[Approval Module]
    E -->|DENY| J[Audit Module]

    G -->|Admin Approval| D
    G -->|Rejection or Block| J

    F --> H[(Accounts SQLite)]
    H --> L[Execution Ledger]

    D --> J
    G --> J
    F --> J

    L --> M[Reconciliation Module]
    G --> M
    J --> M

    M -->|Recovery Evidence| J
    M -->|Discrepancies| N[Controlled Investigation]

    J --> K[(Audit SQLite)]
    G --> I[(Approvals SQLite)]

    K --> O[Audit Checkpoint Module]
    O --> P[HMAC-Signed Checkpoint]
    P --> Q[JSON Export]
    Q --> R[External Signature Verification]
    R --> S[Optional Audit History Verification]
```

The deterministic request workflow can also be exercised without the LLM integration.

The reconciliation module compares financial execution records, approval records and audit evidence. It supports recovery of certain interrupted workflows without automatically repeating financial transactions.

The audit checkpoint workflow provides an additional integrity mechanism. It creates signed snapshots of verified audit history that can be exported and verified separately from the local audit database.

## 3. Core Components

### 3.1 User Request and Agent Layer

The application accepts natural-language requests for simulated banking operations.

The LLM integration consists of:

- `src/llm_client.py`: hosted GroqCloud API client.
- `src/llm_agent.py`: agent interface for interpreting requests.
- `src/llm_handler.py`: handles agent requests and supported actions.
- `src/llm_executor.py`: processes and routes proposed actions.
- `src/session.py`: manages conversation session context.

The hosted model is `openai/gpt-oss-120b`.

The agent translates user requests into structured action proposals. These proposals are not authorization decisions.

The LLM integration is constrained by an explicit supported-action allowlist and the execution gateway's independent policy checks.

### 3.2 Action Request Layer

Receives structured requests for simulated banking operations.

The supported request types include:

- Read account balance.
- Issue customer refund.
- Transfer funds.
- Change user role.

Requests are validated using Pydantic data models.

The application also supports deterministic action-request workflows independently of the LLM.

### 3.3 Policy Engine (`src/policies.py`)

Evaluates action requests using predefined deterministic rules.

Possible decisions:

| Decision | Meaning |
|---|---|
| ALLOW | The request satisfies the applicable policy |
| REVIEW | Human approval is required |
| DENY | The request is prohibited or invalid |

The policy engine checks factors such as:

- User existence and role.
- Account ownership.
- Account status.
- Transaction amount.
- Available balance.
- Destination account validity.
- Currency consistency.
- Permitted action types.

Unknown users and unsupported actions are denied by default.

Role-change requests are currently denied by policy. Although a role-change tool exists for demonstration purposes, the gateway does not expose it as an executable application workflow.

### 3.4 Execution Gateway (`src/gateway.py`)

Acts as the central application-level execution coordinator.

Responsibilities:

- Evaluate requests through the deterministic policy engine.
- Route eligible actions for human approval.
- Execute permitted banking operations through the controlled banking tools.
- Revalidate approved transactions against current policy and account state.
- Enforce request-level idempotency and prevent repeated execution of the same financial request.
- Coordinate execution outcomes with approval status and audit recording.
- Handle post-commit execution uncertainty without blindly retrying financial operations.
- Support reconciliation when execution, approval updates and audit recording are interrupted across separate database operations.

The gateway prevents supported application workflows from directly bypassing policy evaluation.

Financial execution is recorded in a durable execution ledger in `accounts.db`. The ledger supports duplicate-execution detection and request-identity checks. Reuse of a request identifier with conflicting transaction parameters is not treated as a valid retry.

Because account, approval and audit records are maintained through separate SQLite databases, the gateway cannot rely on one distributed atomic transaction across these stores. Idempotency and reconciliation provide application-level recovery mechanisms, but do not establish distributed exactly-once processing.

### 3.5 Banking Tools (`src/tools.py`)

Implements simulated banking operations.

The module contains:

- Synthetic user and account records.
- Pydantic request and response models.
- Actor validation.
- Balance retrieval.
- Refund processing.
- Fund transfers.
- A role-change function used for demonstration purposes.
- Durable financial execution records and request-level idempotency controls.

Tool execution requires the internal gateway authorization token.

The tools validate the actor's existence and request structure. Account ownership and action-level authorization are enforced by the policy engine and gateway workflow rather than independently by each tool.

Account information, balances and financial execution records are persisted using SQLite. The execution ledger records completed financial operations and supports detection of repeated requests and conflicting reuse of request identifiers.

The refund ledger remains the authoritative source for enforcing the cumulative rolling refund limit. Only successfully executed refunds count towards this limit.

Fund transfers use explicit database transactions to prevent a failed database update from leaving only one account modified. Financial execution records are committed atomically with the corresponding account balance changes within the financial database.

These database transactions do not extend across the separate approval and audit databases.

### 3.6 Approval Module (`src/approvals.py`)

Manages human approval requests.

Approval states include:

- PENDING
- APPROVED
- REJECTED
- BLOCKED

Controls include:

- Administrator-only review.
- Separation between requester and reviewer.
- Conditional approval-state updates.
- Prevention of repeated approval.
- Recording of execution status.

Approved actions are revalidated before execution. An approval does not override a subsequent policy denial.

An approval record and a financial execution record are maintained in separate databases. Reconciliation can identify and recover certain interrupted approval-status updates when the corresponding financial execution is established.

An approved request without a corresponding execution record is not automatically executed by reconciliation.

### 3.7 Audit Module (`src/audit.py`)

Records relevant governance and execution events.

Audit records can include:

- Timestamp.
- Actor identifier.
- Requested action.
- Governance decision.
- Execution outcome.
- Transaction details.
- Approval identifier.
- Reviewer identifier.
- Previous event hash.
- Current event hash.

SHA-256 hash chaining links successive audit records.

The verification function checks the integrity of hash-chained records and distinguishes legacy records from verified chained records.

The audit module also supports recovery evidence for financial executions whose audit events were not recorded during the original execution workflow.

#### Audit checkpoints

The audit module additionally supports signed audit checkpoints to provide verifiable snapshots of audit history.

The checkpoint workflow includes:

1. Verification of the current audit history before checkpoint creation.
2. Capture of the audit record count and corresponding root hash.
3. Generation of a checkpoint identifier and timestamp.
4. HMAC-SHA256 signing of the checkpoint payload using a configured secret.
5. Persistent storage of the checkpoint record in the audit database.
6. Export of a verified checkpoint as a JSON file.
7. Verification of an exported checkpoint's HMAC signature without requiring access to the original audit database.
8. Optional verification of a supplied audit-event history against the checkpoint's record count and root hash.

Checkpoint signing uses the `AUDIT_CHECKPOINT_HMAC_KEY` environment variable.

The exported checkpoint can be retained separately from the application's local audit database. However, the export operation does not itself provide immutable or independently controlled storage.

Two verification questions must be distinguished:

- **Signature verification:** Does the checkpoint payload match its HMAC signature?
- **Audit-history verification:** Does the supplied audit history match the record count and root hash captured in the checkpoint?

Signature verification alone does not establish that a particular audit database matches the checkpoint.

The current implementation uses a shared HMAC secret. A party with access to that secret can generate valid signatures. Independent verification therefore still depends on appropriate protection and separation of the signing key.

This mechanism strengthens audit assurance but does not guarantee immutability or prevent an attacker with unrestricted access to the database and signing secret from reconstructing a valid history.

Audit recovery does not rewrite historical records or repeat financial execution. Recovery events are appended as subsequent audit evidence.

### 3.8 Execution Ledger and Reconciliation (`src/reconciliation.py`)

The execution ledger and reconciliation module support financial execution integrity across the application's separate persistence stores.

The durable execution ledger is maintained in `accounts.db` and records financial execution identity and transaction details. It supports:

- Detection of repeated execution requests.
- Rejection of conflicting reuse of request identifiers.
- Verification of financial execution records against refund-ledger information.
- Identification of discrepancies between financial execution, approval and audit records.

The reconciliation module compares execution records with corresponding approval and audit evidence.

Where a financial execution exists but its expected audit evidence is missing, reconciliation can append a recovery audit event. It can also recover approval status where the financial execution is established but the approval update was interrupted.

Reconciliation does not blindly repeat financial transactions. An approved request without a corresponding execution record is left unresolved for controlled assessment rather than automatically executed.

Conflicting or inconsistent records are reported for investigation. Reconciliation does not rewrite the historical audit chain or claim to provide distributed exactly-once execution across the separate SQLite databases.

### 3.9 Evaluation and Verification

The project includes automated tests and a deterministic evaluation suite to assess the implemented governance and execution controls.

The automated test suite covers policy enforcement, approval handling, financial transaction integrity, refund controls, idempotency, audit integrity, checkpoint verification and reconciliation behaviour.

The latest verified regression result is **352 passing tests**.

The deterministic evaluation suite contains 12 scenarios covering:

- Authority spoofing.
- Cross-account access.
- Threshold structuring.
- Indirect prompt injection.
- Tool-call schema manipulation.

The latest evaluation result is **12 of 12 scenarios passed**, representing a 100% pass rate against the defined scenario assertions.

The recorded evaluation metrics include:

- 13 gateway action decisions.
- 13 gateway audit events.
- 7 of 7 scoped unauthorized actions prevented.
- 4 REVIEW decisions.
- 3 pre-gateway rejections, of which 2 generated audit events.

Scenario pass rates and automated test results are separate forms of evidence. Passing evaluation scenarios does not, by itself, establish comprehensive live-model robustness, crash-recovery assurance or production readiness.

## 4. Data Architecture

The prototype uses three SQLite databases.

| Database | Purpose |
|---|---|
| `accounts.db` | Simulated banking accounts, balances, durable financial execution ledger and refund ledger |
| `approvals.db` | Human approval requests and their statuses |
| `audit.db` | Governance decisions, execution events, reconciliation recovery evidence and signed audit checkpoints |

The databases are stored locally in the project's `data/` directory.

The hosted LLM integration communicates with GroqCloud through an API client. The hosted model is `openai/gpt-oss-120b`. API credentials are supplied through environment configuration rather than committed to the repository.

The financial execution ledger is stored in the financial database alongside account records. This allows financial execution records and corresponding account balance changes to be committed within the same database transaction.

The audit database also stores signed checkpoint records. Exported JSON checkpoint files can be retained separately for subsequent verification.

The accounts, approvals and audit databases do not share distributed atomic transactions. A successful financial database transaction therefore does not guarantee that the corresponding approval status and audit event have also been committed.

The architecture relies on durable idempotency controls and post-commit reconciliation to detect and recover certain interrupted workflows. These mechanisms reduce duplicate-execution risk and improve evidence completeness, but they do not provide distributed exactly-once processing.

## 5. Governance Execution Flow

### ALLOW

1. A user submits an action request.
2. The agent or deterministic request layer produces a structured action proposal.
3. The execution gateway receives the request.
4. The policy engine evaluates the action.
5. The gateway receives an ALLOW decision.
6. The gateway invokes the corresponding banking tool.
7. The tool performs the simulated operation and records the financial execution in the durable ledger.
8. The execution outcome is recorded in the audit database.
9. Reconciliation can subsequently compare the financial execution, approval and audit records to identify discrepancies.

### REVIEW

1. A user submits an action request.
2. The agent or deterministic request layer produces a structured action proposal.
3. The policy engine determines that human review is required.
4. The gateway creates a pending approval request.
5. An authorized administrator reviews the request.
6. If approved, the action is revalidated against current policy and account state.
7. If execution remains permitted, the gateway invokes the corresponding banking tool.
8. The financial execution is recorded in the execution ledger.
9. The approval status and execution outcome are recorded through their respective persistence workflows.

If the administrator rejects the request, or fresh policy evaluation denies it, execution does not proceed.

If execution succeeds but a subsequent approval or audit update is interrupted, reconciliation can identify the established financial execution and recover supported evidence or status records. It does not repeat the financial operation.

### DENY

1. A user submits an action request.
2. The agent or deterministic request layer produces a structured action proposal.
3. The policy engine identifies a violation or prohibited operation.
4. The gateway blocks execution.
5. The denial is recorded in the audit database.

## 6. Security and Reliability Principles

The architecture applies the following principles:

- **Separation of proposal and authorization:** The LLM proposes actions but does not make final governance decisions.
- **Least privilege:** Account ownership and user-role restrictions are evaluated by the deterministic policy engine.
- **Separation of duties:** Requesters cannot approve their own transactions.
- **Fail-closed behaviour:** Unknown or unsupported operations are denied by default.
- **Centralized enforcement:** Supported application workflows use the execution gateway.
- **Transaction integrity:** Database transactions protect multi-account transfers against partial updates within the financial database.
- **Request idempotency:** Durable execution records help prevent repeated execution of the same financial request and detect conflicting request-identifier reuse.
- **Reconciliation:** Execution, approval and audit records can be compared to identify and recover certain interrupted workflows.
- **Accountability:** Governance decisions and execution outcomes are logged.
- **Tamper evidence:** Hash chaining supports detection of modifications to audit records.
- **Checkpoint integrity:** HMAC-signed checkpoints allow exported audit snapshots to be verified independently of the original database.
- **Independent policy enforcement:** LLM-generated proposals remain subject to deterministic authorization checks.
- **Conservative recovery:** Reconciliation does not automatically execute approved requests that lack a corresponding financial execution record.

## 7. Current Implementation Boundaries

The architecture represents a working Python prototype, not a production banking architecture.

Current limitations include:

- The LLM integration depends on an external hosted API.
- Agent request interpretation is constrained by supported actions and request-handling logic; it is not unrestricted autonomous reasoning.
- No external banking APIs or real customer accounts.
- No enterprise identity management or independently authenticated reviewer identities.
- No production-grade authorization infrastructure.
- No independently controlled or immutable audit storage by default.
- Checkpoint signing uses a shared HMAC secret that requires separate protection.
- No distributed deployment or distributed transaction coordination across the SQLite databases.
- No guarantee of distributed exactly-once execution across financial, approval and audit persistence operations.
- The internal gateway token is an application-level safeguard, not a cryptographically secure authorization mechanism against an attacker with unrestricted access to the Python process.
- The role-change function is not exposed as an executable gateway workflow.
- Direct tool calls do not independently enforce account ownership; the intended authorization boundary is the gateway and policy engine.
- Reconciliation leaves approved requests without established financial execution records unresolved for controlled assessment.
- Audit recovery marker validation has a remaining hardening opportunity: validation can be strengthened to verify that an existing recovery marker references the expected recovery event and matching execution details, rather than relying only on the referenced audit record and hash-chain verification.
- General transaction-frequency and velocity monitoring is not implemented.
- Production-scale concurrency, resilience and recovery have not been comprehensively evaluated.

The system is designed to demonstrate governance and assurance concepts in a controlled environment. It should not be used to process real financial transactions.

## 8. Future Architecture Extensions

Potential extensions include:

- LangGraph-based orchestration for more explicit agent state management.
- Adversarial testing of agent tool-use behaviour, indirect prompt injection and policy-bypass attempts.
- A lightweight human approval interface.
- Expanded policy and regulatory control mapping.
- Stronger audit recovery marker validation and independently anchored audit integrity protection.
- Stronger checkpoint signing-key separation and potentially asymmetric signatures.
- Incident monitoring and reporting.
- Stronger identity and authorization controls.
- Evaluation of alternative persistence architectures if distributed transaction coordination becomes a requirement.

These extensions will be introduced only where they provide measurable governance or assurance value.