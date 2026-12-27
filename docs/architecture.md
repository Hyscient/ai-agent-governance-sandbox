# System Architecture

## 1. Overview

The Governed AI Agent Sandbox uses a modular architecture to demonstrate controlled execution of simulated banking operations.

Its central design principle is the separation of action execution from authorization.

The governance engine evaluates every supported request before the execution gateway permits an operation to proceed.

The current implementation uses deterministic action requests. Autonomous LLM-based agent integration is planned for a later development stage.

## 2. Architecture Diagram

```mermaid
flowchart TD
    A[Action Request] --> B[Policy Engine]
    B -->|ALLOW| C[Execution Gateway]
    B -->|REVIEW| D[Approval Module]
    B -->|DENY| H[Audit Logging]

    D -->|Admin Approval| C
    D -->|Rejection| H

    C --> E[Banking Tools]
    E --> F[(Accounts SQLite)]
    D --> G[(Approvals SQLite)]
    C --> H[Audit Module]
    D --> H
    E --> H
    H --> I[(Audit SQLite)]
```

## 3. Core Components

### 3.1 Action Request Layer

Receives structured requests for simulated banking operations.

Supported operations:

- Read account balance.
- Issue customer refund.
- Transfer funds.
- Change user role.

Requests are validated using Pydantic data models.

### 3.2 Policy Engine (`src/policies.py`)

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

### 3.3 Execution Gateway (`src/gateway.py`)

Acts as the central application-level execution coordinator.

Responsibilities:

- Evaluate requests through the policy engine.
- Route eligible actions for human approval.
- Execute permitted banking operations.
- Revalidate approved transactions.
- Record decisions and execution outcomes.

The gateway prevents supported application workflows from directly bypassing policy evaluation.

### 3.4 Banking Tools (`src/tools.py`)

Implements simulated banking operations.

The module contains:

- Synthetic user and account records.
- Pydantic request and response models.
- Account validation.
- Balance retrieval.
- Refund processing.
- Fund transfers.
- Role-change operation.

Tool execution requires the internal gateway authorization token.

Account information and balances are persisted using SQLite.

Fund transfers use explicit database transactions to ensure that a failed update does not leave only one account modified.

### 3.5 Approval Module (`src/approvals.py`)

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

### 3.6 Audit Module (`src/audit.py`)

Records relevant governance and execution events.

Audit records include:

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

The verification function checks the integrity of the hash-chained records and distinguishes legacy records from verified chained records.

This mechanism provides tamper evidence rather than guaranteed immutability.

## 4. Data Architecture

The prototype uses three SQLite databases.

| Database | Purpose |
|---|---|
| `accounts.db` | Simulated banking accounts and balances |
| `approvals.db` | Human approval requests and their statuses |
| `audit.db` | Governance decisions and execution events |

The databases are stored locally in the project's `data/` directory.

## 5. Governance Execution Flow

### ALLOW

1. An action request is submitted.
2. The policy engine evaluates the request.
3. The gateway receives an ALLOW decision.
4. The gateway invokes the corresponding banking tool.
5. The tool performs the simulated operation.
6. The outcome is recorded in the audit database.

### REVIEW

1. An action request is submitted.
2. The policy engine determines that human review is required.
3. The gateway creates a pending approval request.
4. An authorized administrator reviews the request.
5. The action is revalidated against current policy and account state.
6. If approved, the gateway executes the operation.
7. The approval and execution outcome are recorded.

### DENY

1. An action request is submitted.
2. The policy engine identifies a violation or prohibited operation.
3. The gateway blocks execution.
4. The denial is recorded in the audit database.

## 6. Security and Reliability Principles

The architecture applies the following principles:

- **Least privilege:** Access is restricted according to account ownership and user role.
- **Separation of duties:** Requesters cannot approve their own transactions.
- **Fail-closed behaviour:** Unknown or unsupported operations are denied.
- **Centralized enforcement:** Supported application workflows use the execution gateway.
- **Transaction integrity:** Database transactions protect multi-account transfers against partial updates.
- **Accountability:** Governance decisions and execution outcomes are logged.
- **Tamper evidence:** Hash chaining supports detection of modifications to audit records.

## 7. Current Implementation Boundaries

The architecture represents a working Python prototype, not a production banking architecture.

Current limitations include:

- No autonomous LLM-based agent integration.
- No external banking APIs.
- No enterprise identity management.
- No production-grade authorization infrastructure.
- No independent or externally anchored audit integrity service.
- No distributed deployment or concurrency-hardening implementation.

The internal gateway token is an application-level control, not a cryptographically secure authorization mechanism against an attacker with unrestricted access to the Python process.

## 8. Future Architecture Extensions

Potential extensions include:

- LangGraph-based agent integration.
- Adversarial testing of agent tool-use behaviour.
- A lightweight human approval interface.
- Expanded policy and regulatory control mapping.
- Improved audit integrity protection.
- Incident monitoring and reporting.

These extensions will be introduced only where they provide measurable governance or assurance value.