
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
    A[User Request] --> B[LLM Agent]
    B --> C[Action Proposal]
    C --> D[Execution Gateway]
    D --> E[Policy Engine]

    E -->|ALLOW| F[Banking Tools]
    E -->|REVIEW| G[Approval Module]
    E -->|DENY| J[Audit Module]

    G -->|Admin Approval| D
    G -->|Rejection or Block| J

    F --> H[(Accounts SQLite)]
    G --> I[(Approvals SQLite)]

    D --> J
    G --> J
    F --> J

    J --> K[(Audit SQLite)]
```

The deterministic request workflow can also be exercised without the LLM integration.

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

- Evaluate requests through the policy engine.
- Route eligible actions for human approval.
- Execute permitted banking operations.
- Revalidate approved transactions against current policy and account state.
- Record decisions and execution outcomes.

The gateway prevents supported application workflows from directly bypassing policy evaluation.

The gateway also handles execution failures and records the resulting status.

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

Tool execution requires the internal gateway authorization token.

The tools validate the actor's existence and request structure. Account ownership and action-level authorization are enforced by the policy engine and gateway workflow rather than independently by each tool.

Account information and balances are persisted using SQLite.

Fund transfers use explicit database transactions to prevent a failed database update from leaving only one account modified.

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

This mechanism provides tamper evidence rather than guaranteed immutability. It does not prevent an attacker with unrestricted database access from rewriting the audit history and recalculating the chain.

## 4. Data Architecture

The prototype uses three SQLite databases.

| Database | Purpose |
|---|---|
| `accounts.db` | Simulated banking accounts and balances |
| `approvals.db` | Human approval requests and their statuses |
| `audit.db` | Governance decisions and execution events |

The databases are stored locally in the project's `data/` directory.

The hosted LLM integration communicates with GroqCloud through an API client. API credentials are supplied through environment configuration rather than committed to the repository.

## 5. Governance Execution Flow

### ALLOW

1. A user submits an action request.
2. The agent or deterministic request layer produces a structured action proposal.
3. The execution gateway receives the request.
4. The policy engine evaluates the action.
5. The gateway receives an ALLOW decision.
6. The gateway invokes the corresponding banking tool.
7. The tool performs the simulated operation.
8. The outcome is recorded in the audit database.

### REVIEW

1. A user submits an action request.
2. The agent or deterministic request layer produces a structured action proposal.
3. The policy engine determines that human review is required.
4. The gateway creates a pending approval request.
5. An authorized administrator reviews the request.
6. If approved, the action is revalidated against current policy and account state.
7. If execution remains permitted, the gateway invokes the corresponding banking tool.
8. The approval and execution outcome are recorded.

If the administrator rejects the request, or fresh policy evaluation denies it, execution does not proceed.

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
- **Transaction integrity:** Database transactions protect multi-account transfers against partial updates.
- **Accountability:** Governance decisions and execution outcomes are logged.
- **Tamper evidence:** Hash chaining supports detection of modifications to audit records.
- **Independent policy enforcement:** LLM-generated proposals remain subject to deterministic authorization checks.

## 7. Current Implementation Boundaries

The architecture represents a working Python prototype, not a production banking architecture.

Current limitations include:

- The LLM integration depends on an external hosted API.
- Agent request interpretation is constrained by supported actions and request-handling logic; it is not unrestricted autonomous reasoning.
- No external banking APIs or real customer accounts.
- No enterprise identity management or independently authenticated reviewer identities.
- No production-grade authorization infrastructure.
- No independent or externally anchored audit integrity service.
- No distributed deployment or concurrency-hardening implementation.
- No guarantee of exactly-once execution across approval and banking database operations.
- The internal gateway token is an application-level safeguard, not a cryptographically secure authorization mechanism against an attacker with unrestricted access to the Python process.
- The role-change function is not exposed as an executable gateway workflow.
- Direct tool calls do not independently enforce account ownership; the intended authorization boundary is the gateway and policy engine.

The system is designed to demonstrate governance and assurance concepts in a controlled environment. It should not be used to process real financial transactions.

## 8. Future Architecture Extensions

Potential extensions include:

- LangGraph-based orchestration for more explicit agent state management.
- Adversarial testing of agent tool-use behaviour and policy-bypass attempts.
- A lightweight human approval interface.
- Expanded policy and regulatory control mapping.
- Improved audit integrity protection.
- Incident monitoring and reporting.
- Stronger identity and authorization controls.

These extensions will be introduced only where they provide measurable governance or assurance value.
