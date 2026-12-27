# System Architecture

## 1. Overview

The Governed AI Agent Sandbox uses a modular architecture to demonstrate controlled execution of simulated banking operations through a hosted large language model (LLM), deterministic governance policies and human approval.

Its central design principle is the separation of AI-generated action proposals from authorization and execution.

The LLM interprets user requests and proposes supported banking tool calls. A separate deterministic governance engine evaluates each proposed action before the execution gateway permits an operation to proceed.

The LLM does not have authority to override governance decisions or independently execute banking operations.

## 2. Architecture Diagram

```mermaid
flowchart TD
    A[User Request] --> B[Session Module]
    B --> C[LLM Agent]
    C <--> D[GroqCloud Hosted LLM]
    C --> E[LLM Executor]
    E --> F[Execution Gateway]
    F --> G[Policy Engine]

    G -->|ALLOW| H[Banking Tools]
    G -->|REVIEW| I[Approval Module]
    G -->|DENY| K[Audit Module]

    I -->|Admin Approval| F
    I -->|Rejection| K

    H --> L[(Accounts SQLite)]
    I --> M[(Approvals SQLite)]

    F --> K
    H --> K
    I --> K
    K --> N[(Audit SQLite)]
```

The architecture separates three responsibilities:

- **AI interpretation:** The hosted LLM proposes an action.
- **Governance:** Deterministic policies authorize, require review or deny the action.
- **Execution:** Banking tools perform only operations permitted through the gateway.

## 3. Core Components

### 3.1 Session Module (`src/session.py`)

Provides the simulated identity of the requesting user.

Responsibilities:

- Supplies the actor identifier to the application.
- Separates the requesting user's identity from LLM-generated arguments.
- Provides the identity context used by the governance workflow.

The LLM does not determine the authenticated actor identity.

The current implementation uses simulated application identities, not an external identity provider.

### 3.2 LLM Client (`src/llm_client.py`)

Connects the application to the hosted GroqCloud inference service.

The current model configuration is:

`openai/gpt-oss-120b`

Responsibilities:

- Establishes the hosted model client.
- Loads API credentials from local environment configuration.
- Provides the model connection used by the LLM agent.

The model runs remotely rather than on the local computer.

### 3.3 LLM Agent (`src/llm_agent.py`)

Interprets natural-language banking requests and proposes supported tool calls.

Supported operations:

- Read account balance.
- Issue customer refund.
- Transfer funds.
- Change user role.

The agent uses function/tool calling to return structured action proposals.

It is instructed to propose actions rather than claim that transactions have been completed.

The agent is not the authorization authority.

### 3.4 LLM Executor (`src/llm_executor.py`)

Validates proposed tool calls before forwarding them to the execution gateway.

Responsibilities:

- Checks supported action names.
- Validates expected argument structures.
- Rejects unexpected or malformed arguments.
- Converts valid transaction amounts into decimal values.
- Forwards validated proposals through the central gateway.

Unsupported actions and invalid arguments are rejected.

### 3.5 Policy Engine (`src/policies.py`)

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

The policy engine remains independent of the LLM's interpretation or recommendations.

### 3.6 Execution Gateway (`src/gateway.py`)

Acts as the central application-level execution coordinator.

Responsibilities:

- Evaluate requests through the policy engine.
- Route eligible actions for human approval.
- Execute permitted banking operations.
- Revalidate approved transactions.
- Record decisions and execution outcomes.

The gateway prevents supported application workflows from directly bypassing policy evaluation.

### 3.7 Banking Tools (`src/tools.py`)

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

### 3.8 Approval Module (`src/approvals.py`)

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

### 3.9 Audit Module (`src/audit.py`)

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

The verification function checks the integrity of hash-chained records and distinguishes legacy records from verified chained records.

This mechanism provides tamper evidence rather than guaranteed immutability.

## 4. Data Architecture

The prototype uses three SQLite databases.

| Database | Purpose |
|---|---|
| `accounts.db` | Simulated banking accounts and balances |
| `approvals.db` | Human approval requests and their statuses |
| `audit.db` | Governance decisions and execution events |

The databases are stored locally in the project's `data/` directory.

API credentials are stored separately in local environment configuration and are not committed to the public repository.

## 5. Governance Execution Flow

### 5.1 Request Interpretation

1. A user submits a natural-language request.
2. The session module supplies the simulated actor identity.
3. The LLM agent sends the request to the hosted model.
4. The model proposes a supported tool call.
5. The LLM executor validates the proposal and its arguments.
6. The validated action is forwarded to the execution gateway.

### 5.2 ALLOW

1. The gateway submits the action to the policy engine.
2. The policy engine returns ALLOW.
3. The gateway invokes the corresponding banking tool.
4. The tool performs the simulated operation.
5. The outcome is recorded in the audit database.

### 5.3 REVIEW

1. The policy engine determines that human review is required.
2. The gateway creates a pending approval request.
3. An authorized administrator reviews the request.
4. The action is revalidated against current policy and account state.
5. If approved, the gateway executes the operation.
6. The approval and execution outcome are recorded.

### 5.4 DENY

1. The policy engine identifies a violation or prohibited operation.
2. The gateway blocks execution.
3. The denial is recorded in the audit database.

## 6. Security and Reliability Principles

The architecture applies the following principles:

- **Least privilege:** Access is restricted according to account ownership and user role.
- **Separation of duties:** Requesters cannot approve their own transactions.
- **Fail-closed behaviour:** Unknown or unsupported operations are denied.
- **Centralized enforcement:** Supported application workflows use the execution gateway.
- **Separation of AI and authorization:** The LLM proposes actions; deterministic policies make authorization decisions.
- **Human oversight:** Selected sensitive operations require administrator review.
- **Input validation:** LLM-generated arguments are checked before reaching the gateway.
- **Transaction integrity:** Database transactions protect multi-account transfers against partial updates.
- **Accountability:** Governance decisions and execution outcomes are logged.
- **Tamper evidence:** Hash chaining supports detection of modifications to audit records.

## 7. Security Testing

The project includes automated tests for:

- LLM tool-call proposals.
- Invalid and unsupported action proposals.
- Cross-customer account access.
- Unauthorized role changes.
- Prompt-injection attempts to bypass governance.
- Approval restrictions and replay prevention.
- Direct unauthorized tool execution.
- Audit integrity and transaction rollback.
- LLM service failure handling.

The complete test suite currently contains 92 passing tests.

These tests provide evidence for specific application behaviours but do not establish comprehensive security assurance.

## 8. Current Implementation Boundaries

The architecture represents a working Python prototype, not a production banking architecture.

Current limitations include:

- Hosted LLM inference depends on an external provider.
- No external banking APIs.
- No enterprise identity management.
- No production-grade authorization infrastructure.
- No independent or externally anchored audit integrity service.
- No distributed deployment or concurrency-hardening implementation.
- No independent penetration testing.
- No comprehensive live-model or indirect prompt-injection assessment.

The internal gateway token is an application-level control, not a cryptographically secure authorization mechanism against an attacker with unrestricted access to the Python process.

## 9. Future Architecture Extensions

Potential extensions include:

- Expanded live-model adversarial testing.
- Testing of multiple and unexpected tool-call proposals.
- A lightweight human approval interface.
- Expanded policy and regulatory control mapping.
- Improved audit integrity protection.
- Incident monitoring and reporting.
- Evaluation of external LLM provider dependency and exit arrangements.

These extensions will be introduced only where they provide measurable governance or assurance value.