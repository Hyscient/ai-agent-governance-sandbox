# AI System Description

## 1. System Identification

**System name:** Governed AI Agent Sandbox

**System type:** Simulated AI-agent governance and execution environment

**Domain:** Financial services (simulated banking operations)

**Development status:** Working prototype

**Primary purpose:** To demonstrate how AI-agent actions can be controlled through deterministic authorization policies, centralized execution, human approval, and auditable records.

## 2. Intended Purpose

The system is designed to demonstrate technical safeguards for AI agents interacting with sensitive financial operations.

It provides a simulated banking environment in which proposed actions are evaluated against predefined governance policies before execution.

The system aims to:

- Restrict access to banking operations according to user permissions.
- Prevent unauthorized financial transactions.
- Require human approval for sensitive operations.
- Maintain traceable records of decisions and executions.
- Support verification of audit-log integrity.

The current implementation uses application-level action requests and deterministic policy evaluation. Integration with an autonomous language-model agent is a planned extension, not an implemented capability.

## 3. Intended Users

The prototype defines the following simulated user roles:

| Role | Intended permissions |
|---|---|
| Customer | Access permitted operations on their own accounts |
| Support agent | Represents a restricted operational banking role |
| Administrator | Reviews and approves eligible sensitive actions |

The administrator is responsible for reviewing pending approval requests. A requester cannot approve their own request.

## 4. System Inputs

The system accepts structured action requests containing relevant information, including:

- Actor or requesting user ID.
- Requested banking operation.
- Account identifiers.
- Transaction amount, where applicable.
- Destination account identifier for transfers.
- Approval decision and reviewer identity, where applicable.

Pydantic models validate the structure and constraints of these inputs.

## 5. System Outputs

The system produces:

- Policy decisions: ALLOW, REVIEW, or DENY.
- Execution results for permitted operations.
- Approval request identifiers and approval statuses.
- Updated simulated account balances.
- Audit records containing decisions, outcomes and relevant transaction details.
- Audit-chain integrity verification results.

## 6. Core System Components

| Component | Responsibility |
|---|---|
| Agent layer | Intended to propose actions; autonomous LLM integration is not yet implemented |
| Policy engine | Evaluates requests against deterministic authorization rules |
| Execution gateway | Coordinates authorization, approval and tool execution |
| Banking tools | Perform simulated banking operations |
| Approval module | Stores and manages human approval decisions |
| Audit module | Records events and verifies hash-chain integrity |
| SQLite databases | Persist account, approval and audit information |

## 7. Operating Boundaries

The prototype operates within a controlled simulated environment.

Its boundaries include:

- Synthetic users and banking accounts.
- EUR-denominated simulated transactions.
- Four defined banking operations.
- Predefined authorization policies.
- Administrator-mediated approval for eligible sensitive actions.
- Local SQLite persistence.

The system does not connect to external banking infrastructure, payment networks, real customer accounts or production financial services.

## 8. Foreseeable Misuse

Potential misuse scenarios include:

- Attempting to access another customer's account.
- Attempting transactions against frozen accounts.
- Submitting invalid or excessive transaction amounts.
- Attempting to execute sensitive actions without approval.
- Attempting to approve one's own transaction.
- Reusing an approval request.
- Attempting direct execution of banking tools without gateway authorization.
- Modifying stored audit records.

These scenarios inform the project's security tests and governance risk assessment.

## 9. Human Oversight

Human oversight is implemented through an approval workflow for selected sensitive operations.

The current implementation requires administrator authorization for eligible approval requests.

The approval process includes:

1. Creation of a pending approval request.
2. Review by an authorized administrator.
3. Revalidation of the proposed action.
4. Approval or rejection.
5. Execution following successful approval.
6. Recording of the decision and execution outcome.

Role changes are currently prohibited through the governance gateway.

## 10. Data and Privacy Considerations

The prototype uses synthetic banking records and simulated user identifiers.

No real customer personal data or financial account information is required.

The system stores operational information in local SQLite databases, including account balances, approval records and audit events.

Production use would require a separate assessment of data protection, access control, retention, encryption and secure storage requirements.

## 11. Known Limitations

- No autonomous LLM-based agent is currently integrated.
- The banking environment is simulated.
- Authorization controls are application-level safeguards, not a production security boundary.
- The audit hash chain provides tamper evidence but does not guarantee immutability against an attacker able to rewrite the database and recompute the chain.
- No external identity provider or enterprise authentication system is integrated.
- The prototype has not undergone independent penetration testing.
- Regulatory applicability has not been formally determined for a real-world deployment.

## 12. Regulatory Context

The project considers relevant governance concepts from:

- EU Artificial Intelligence Act.
- NIST AI Risk Management Framework.
- ISO/IEC 42001.
- OWASP Top 10 for Large Language Model Applications.
- MITRE ATLAS.

The system is not automatically classified as high-risk under the EU AI Act simply because it simulates an AI agent operating in a banking environment. Classification depends on intended purpose and the applicable legal provisions.

## 13. Intended Future Development

Planned extensions include:

- Integration of an AI agent capable of proposing tool actions.
- Adversarial testing of agent behaviour and tool-use attempts.
- Expanded governance and regulatory control mapping.
- Improved human-review procedures.
- A lightweight demonstration interface.
- Additional audit and incident-reporting capabilities.