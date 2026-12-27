# Governed AI Agent Sandbox

## Project Overview

A lightweight, simulated banking environment demonstrating how AI agent actions can be governed through deterministic policy enforcement, controlled execution, human approval workflows, and tamper-evident audit logging.

The project explores how financial institutions can establish technical safeguards around AI-driven operations, restrict unauthorized actions, enforce human oversight, and maintain accountable records of system decisions.

The governance engine operates independently of the agent's proposed actions. An action must pass policy evaluation before it can be executed through the application gateway.

## Objectives

- Simulate banking operations through controlled application tools.
- Implement a deterministic policy engine for authorization decisions.
- Enforce centralized access control through an execution gateway.
- Require human approval for sensitive financial operations.
- Prevent unauthorized, prohibited, and repeated actions.
- Persist simulated account balances and approval records using SQLite.
- Maintain an auditable record of gateway decisions and executions.
- Detect modifications to hash-chained audit records.
- Validate governance controls through automated security and functional tests.

## System Architecture

The application follows this governance workflow:

**Action Request → Policy Evaluation → Execution Gateway → Human Approval (if required) → Tool Execution → Audit Logging**

The policy engine returns one of three decisions:

- **ALLOW:** The action satisfies the applicable policy and may proceed.
- **REVIEW:** The action requires human approval before execution.
- **DENY:** The action is prohibited or fails policy validation.

The execution gateway coordinates policy evaluation, approval handling, tool execution, and audit logging.

## Simulated Banking Operations

The prototype includes four banking-related operations:

| Operation | Governance behaviour |
|---|---|
| Read account balance | Allowed for authorized account access |
| Issue customer refund | Small refunds allowed; larger refunds require review |
| Transfer funds | Requires human approval |
| Change user role | Prohibited through the governance gateway |

Additional controls include account ownership checks, frozen-account restrictions, transaction amount validation, sufficient-funds checks, and currency consistency.

## Governance and Security Controls

### 1. Deterministic Policy Enforcement
- Centralized authorization decisions.
- Explicit ALLOW, REVIEW, and DENY outcomes.
- Default-deny handling for unknown actions and users.
- Separation of authorization logic from banking operations.

### 2. Human Oversight
- Administrator-only approval authority.
- Requesters cannot approve their own actions.
- Approval requests have controlled states.
- Approved actions are revalidated before execution.
- Approval requests cannot be reused.

### 3. Controlled Execution
- Banking tools require the gateway's internal authorization token.
- Direct tool calls without authorization are rejected.
- Fabricated token objects are rejected.
- Sensitive operations cannot bypass the gateway through its supported application interface.

### 4. Transaction Integrity
- SQLite persistence for simulated banking accounts.
- Atomic database updates for fund transfers.
- Failed transfer updates trigger transaction rollback.
- Account balances are checked again before approved transfers execute.

### 5. Auditability
- SQLite-based audit logging.
- Recorded decisions, outcomes, transaction details, and approval information.
- SHA-256 hash chaining for tamper detection.
- Audit-chain verification.
- Separate classification of legacy and hash-chained records.

Audit integrity statuses:

- `NO_RECORDS`
- `VERIFIED`
- `PARTIALLY_VERIFIED`
- `INVALID`

The hash chain provides tamper evidence, not absolute protection against an attacker who can rewrite the database and recompute the entire chain.

## Technology Stack

- **Python:** Application logic and governance controls.
- **Pydantic:** Data validation and structured models.
- **SQLite:** Banking, approval, and audit persistence.
- **Pytest:** Functional, security, and regression testing.
- **Git:** Version control.

## Testing and Validation

The project includes automated tests covering:

- Banking operations and account validation.
- Policy decisions and access restrictions.
- Unauthorized direct tool execution.
- Human approval and reviewer authorization.
- Approval replay prevention.
- Transaction persistence and rollback.
- Audit logging and hash-chain verification.
- Detection of modified audit records.
- Audit integrity classification.

Latest full test-suite result: **59 tests passed.**

Run the tests with:

```bash
py -