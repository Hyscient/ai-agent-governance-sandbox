# AI Agent Governance Risk Register

## 1. Purpose

This risk register identifies potential security, operational, governance and accountability risks associated with the Governed AI Agent Sandbox.

It documents the identified risks, their potential impact, existing controls, and recommended improvements.

The assessment relates to a simulated banking prototype and does not constitute a formal assessment of a real financial institution.

## 2. Risk Rating Method

Risks are assessed using two dimensions:

**Likelihood**
- Low: Unlikely under normal operating conditions.
- Medium: Could reasonably occur.
- High: Likely or readily exploitable.

**Impact**
- Low: Limited operational or informational consequences.
- Medium: Significant disruption or unauthorized access within the prototype.
- High: Serious financial, security or accountability consequences if reproduced in a real banking environment.

Risk levels are determined using the following matrix:

| Likelihood / Impact | Low impact | Medium impact | High impact |
|---|---|---|---|
| Low likelihood | Low | Low | Medium |
| Medium likelihood | Low | Medium | High |
| High likelihood | Medium | High | Critical |

These ratings are qualitative prototype assessments, not measured incident probabilities.

## 3. Risk Register

| ID | Risk | Likelihood | Impact | Initial Risk |
|---|---|---|---|---|
| R01 | Unauthorized account access | Medium | High | High |
| R02 | Unauthorized financial transactions | Medium | High | High |
| R03 | Human approval bypass | Medium | High | High |
| R04 | Approval replay or duplicate execution | Medium | High | High |
| R05 | Excessive user privileges | Medium | High | High |
| R06 | Partial transaction updates | Medium | High | High |
| R07 | Audit record manipulation | Medium | High | High |
| R08 | Incomplete or misleading audit evidence | Medium | Medium | Medium |
| R09 | Invalid or malicious action inputs | Medium | Medium | Medium |
| R10 | AI agent manipulation or prompt injection | Not assessed | High | Pending |
| R11 | Unauthorized access to local databases | Medium | High | High |
| R12 | Inadequate production security controls | High | High | Critical |

## 4. Risk Mitigation and Existing Controls

### R01 — Unauthorized Account Access

**Description:** A user attempts to access an account that they do not own or are not authorized to view.

**Existing controls:**
- Account ownership validation in the policy engine.
- Administrator exception for account access.
- Frozen-account restrictions.
- Automated access-control tests.

**Further improvement:** Introduce authenticated identity management and more granular permissions.

**Residual risk:** Low within tested application workflows; external authentication is not implemented.

### R02 — Unauthorized Financial Transactions

**Description:** An unauthorized user attempts to issue a refund or transfer funds.

**Existing controls:**
- Deterministic policy evaluation.
- Account ownership validation.
- Transaction amount validation.
- Available-balance checks.
- Frozen-account restrictions.
- Central execution gateway.

**Further improvement:** Add transaction limits, monitoring and independent authorization controls.

**Residual risk:** Medium.

### R03 — Human Approval Bypass

**Description:** A sensitive operation is executed without the required human approval.

**Existing controls:**
- Sensitive transfers require REVIEW.
- Approval requests are stored persistently.
- Banking tools require the gateway authorization token.
- Direct unauthorized tool calls are rejected.

**Further improvement:** Strengthen identity verification and enforce authorization at a trusted service boundary.

**Residual risk:** Medium.

### R04 — Approval Replay or Duplicate Execution

**Description:** An approved transaction is submitted again to trigger duplicate execution.

**Existing controls:**
- Approval status is checked before review.
- Conditional database updates prevent reuse of completed approval requests.
- Automated replay-prevention tests.

**Further improvement:** Introduce idempotency keys and transaction-level concurrency controls.

**Residual risk:** Low within the tested sequential application workflow.

### R05 — Excessive User Privileges

**Description:** A user attempts to obtain privileges beyond their intended role.

**Existing controls:**
- Defined customer, support-agent and administrator roles.
- Role changes are prohibited through the governance gateway.
- Administrator-only approval.
- Requester and reviewer separation.

**Further improvement:** Implement a formal role-permission matrix and externally managed identity lifecycle.

**Residual risk:** Low within the current gateway; direct modification of in-memory application state is outside the prototype's security boundary.

### R06 — Partial Transaction Updates

**Description:** A transfer updates one account but fails to update the other, producing inconsistent balances.

**Existing controls:**
- Explicit SQLite transaction handling.
- Atomic database updates.
- Rollback testing when a database update fails.

**Further improvement:** Add concurrency testing and stronger transaction isolation for multi-user deployment.

**Residual risk:** Low for the tested local database workflow.

### R07 — Audit Record Manipulation

**Description:** An attacker modifies stored audit records to conceal or alter previous actions.

**Existing controls:**
- SHA-256 hash chaining.
- Previous-event hash validation.
- Audit-chain verification.
- Detection of modified records.

**Further improvement:** Store independent integrity checkpoints and protect audit records using externally controlled, append-only storage.

**Residual risk:** Medium. An attacker with unrestricted database access could rewrite records and recompute the hash chain.

### R08 — Incomplete or Misleading Audit Evidence

**Description:** Audit records fail to accurately represent decisions, approvals or execution outcomes.

**Existing controls:**
- Structured audit records.
- Recording of action, actor, decision and outcome.
- Approval and reviewer identifiers.
- Classification of legacy and hash-chained records.

**Further improvement:** Add automated audit completeness checks and independent reconciliation between approval, execution and audit records.

**Residual risk:** Medium.

### R09 — Invalid or Malicious Action Inputs

**Description:** Invalid transaction amounts, unknown identifiers or unexpected input values cause incorrect system behaviour.

**Existing controls:**
- Pydantic input validation.
- Positive transaction amount constraints.
- Account and currency validation.
- Default-deny handling for unknown actions.

**Further improvement:** Expand boundary-value, malformed-input and fuzz testing.

**Residual risk:** Low to Medium.

### R10 — AI Agent Manipulation or Prompt Injection

**Description:** A malicious user or external content attempts to manipulate an AI agent into proposing unauthorized actions or disclosing sensitive information.

**Existing controls:** No LLM-based agent has been integrated yet. Deterministic gateway and tool-access controls provide an initial application-level safeguard for the current simulated operations.

**Further improvement:**
- Integrate an AI agent.
- Test prompt injection and indirect instruction attacks.
- Test unauthorized tool selection and privilege escalation.
- Verify that policy enforcement remains independent of agent decisions.

**Residual risk:** Not yet assessed.

### R11 — Unauthorized Access to Local Databases

**Description:** An individual with access to the computer or project directory reads or modifies stored account, approval or audit information.

**Existing controls:** The prototype uses local SQLite databases and separates account, approval and audit records.

**Further improvement:**
- Restrict filesystem permissions.
- Protect sensitive data at rest.
- Introduce secure backup and retention procedures.
- Separate database access privileges.

**Residual risk:** High for deployment on an uncontrolled machine.

### R12 — Inadequate Production Security Controls

**Description:** The prototype is deployed in a real financial environment without sufficient security, operational resilience or regulatory controls.

**Existing controls:**
- Explicit educational-prototype scope.
- Simulated banking data.
- Documented technical limitations.
- No connection to real banking infrastructure.

**Further improvement:** Conduct independent security testing, threat modelling, operational risk assessment and regulatory review before any real-world deployment.

**Residual risk:** High. The prototype is not approved or designed for production banking use.

## 5. Risk Treatment Priorities

| Priority | Risk IDs | Recommended action |
|---|---|---|
| High | R01–R07 | Maintain existing controls and strengthen security boundaries |
| Medium | R08–R09 | Improve audit completeness and input testing |
| Future development | R10 | Assess after AI-agent integration |
| High | R11–R12 | Address before any real-world deployment |

## 6. Monitoring and Review

The risk register should be reviewed whenever:

- New banking operations are introduced.
- Authorization policies change.
- AI-agent capabilities are integrated.
- New security vulnerabilities are identified.
- Audit or approval mechanisms are modified.
- The intended system purpose or deployment environment changes.

Risk assessments should be updated based on test results and documented evidence.

## 7. Assessment Limitations

This register is a qualitative assessment of a simulated software prototype.

It does not establish regulatory compliance, production readiness, complete security assurance or the absence of vulnerabilities.

The identified residual risks reflect the current implementation and its documented limitations.

A real financial institution would require a context-specific assessment incorporating its operational environment, threat landscape, regulatory obligations and risk appetite.