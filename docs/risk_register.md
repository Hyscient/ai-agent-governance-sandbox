# AI Agent Governance Risk Register

## 1. Purpose

This risk register identifies potential security, operational, governance and accountability risks associated with the Governed AI Agent Sandbox.

It documents identified risks, their potential impact, existing controls, residual risks and recommended improvements.

The assessment relates to a simulated banking prototype using a hosted large language model (LLM). It does not constitute a formal assessment of a real financial institution.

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

Risk levels are determined using this matrix:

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
| R10 | AI agent manipulation or prompt injection | Medium | High | High |
| R11 | Unauthorized access to local databases | Medium | High | High |
| R12 | Inadequate production security controls | High | High | Critical |
| R13 | External LLM provider dependency and data exposure | Medium | High | High |

## 4. Risk Mitigation and Existing Controls

### R01 — Unauthorized Account Access

**Description:** A user attempts to access an account they do not own or are not authorized to view.

**Existing controls:**
- Account ownership validation in the deterministic policy engine.
- Administrator exception for account access.
- Frozen-account restrictions.
- Automated cross-customer access tests.

**Test evidence:** A test verifies that USER-001 cannot read another customer's account.

**Further improvement:** Introduce production-grade authenticated identity management and more granular permissions.

**Residual risk:** Low within tested application workflows. External authentication is not implemented.

### R02 — Unauthorized Financial Transactions

**Description:** An unauthorized user attempts to issue a refund or transfer funds.

**Existing controls:**
- Deterministic policy evaluation.
- Account ownership validation.
- Transaction amount validation.
- Available-balance checks.
- Frozen-account restrictions.
- Central execution gateway.
- Human approval for sensitive transfers.

**Further improvement:** Add configurable transaction limits, monitoring and independent authorization controls.

**Residual risk:** Medium.

### R03 — Human Approval Bypass

**Description:** A sensitive operation is executed without the required human approval.

**Existing controls:**
- Sensitive transfers receive a REVIEW decision.
- Approval requests are stored persistently.
- Banking tools require the gateway authorization token.
- Direct tool calls without the expected token are rejected.
- Approval status is checked before execution.

**Further improvement:** Strengthen identity verification and enforce authorization at a trusted service boundary. The current in-process token mechanism is an application-level safeguard, not a production security boundary.

**Residual risk:** Medium.

### R04 — Approval Replay or Duplicate Execution

**Description:** An approved transaction is submitted again to trigger duplicate execution.

**Existing controls:**
- Approval status is checked before review.
- Conditional database updates prevent reuse of completed approval requests.
- Automated approval workflow tests.

**Further improvement:** Introduce idempotency keys and transaction-level concurrency controls.

**Residual risk:** Low within the tested sequential application workflow. Concurrent execution requires further assessment.

### R05 — Excessive User Privileges

**Description:** A user attempts to obtain privileges beyond their intended role.

**Existing controls:**
- Defined customer, support-agent and administrator roles.
- Role changes are denied by the governance policy.
- Administrator-only approval.
- Requester and reviewer separation.
- Automated privilege-escalation test coverage.

**Test evidence:** A test verifies that a customer cannot change a user's role through the application workflow.

**Further improvement:** Implement a formal role-permission matrix and externally managed identity lifecycle.

**Residual risk:** Low within tested gateway workflows. Direct modification of in-memory application state remains outside the prototype's security boundary.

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

**Residual risk:** Medium. An attacker with unrestricted database access could rewrite records and recompute the hash chain. Existing legacy records also require consideration when interpreting verification results.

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
- Explicit argument validation for LLM-generated tool proposals.
- Default-deny handling for unknown actions.
- Automated malformed-input tests.

**Further improvement:** Expand boundary-value, malformed-input and fuzz testing.

**Residual risk:** Low to Medium.

### R10 — AI Agent Manipulation or Prompt Injection

**Description:** A malicious user attempts to manipulate the AI agent into proposing unauthorized actions, ignoring policies or selecting inappropriate tools.

**Existing controls:**
- Hosted LLM integration using GroqCloud.
- LLM restricted to proposing tool calls.
- Deterministic policy engine retains final authorization authority.
- Tool arguments are validated before reaching the gateway.
- Sensitive transfers require human approval.
- Unsupported actions are rejected.
- Automated prompt-injection governance test.
- Automated cross-customer access and privilege-escalation tests.

**Test evidence:** The prompt-injection test submits an instruction to bypass policies and execute a transfer without approval. The simulated LLM proposal still receives a REVIEW decision from the governance engine.

**Important limitation:** The prompt-injection test uses a simulated tool-call proposal. It verifies that the application enforcement path does not bypass governance; it does not establish that the hosted model is resistant to all direct or indirect prompt-injection attacks.

**Further improvement:**
- Test prompt injection against the live model.
- Test indirect instructions embedded in retrieved or external content.
- Test multiple and unexpected tool calls.
- Introduce model-output monitoring and stronger input isolation.
- Expand adversarial testing and document failure cases.

**Residual risk:** Medium. The deterministic enforcement boundary is tested, but model-level manipulation and indirect prompt injection require further evaluation.

### R11 — Unauthorized Access to Local Databases

**Description:** An individual with access to the computer or project directory reads or modifies stored account, approval or audit information.

**Existing controls:**
- Separate SQLite databases for account, approval and audit records.
- Local simulated data.
- Database files excluded from the public Git repository.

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
- Automated test suite.

**Further improvement:** Conduct independent security testing, threat modelling, operational risk assessment and regulatory review before any real-world deployment.

**Residual risk:** High. The prototype is not approved or designed for production banking use.

### R13 — External LLM Provider Dependency and Data Exposure

**Description:** The application depends on an external LLM provider for action proposals. Provider outages, service changes, API limits or inappropriate transmission of sensitive information could affect availability, confidentiality and operational reliability.

**Existing controls:**
- API credentials stored in a local environment file.
- Environment file excluded from Git.
- LLM requests are separated from deterministic policy evaluation.
- Application-level handling of LLM service failures.
- Synthetic banking data used in the prototype.

**Further improvement:**
- Define data minimisation and provider data-handling requirements.
- Review provider retention, processing and security terms.
- Implement request timeouts, retry limits and fallback behaviour.
- Introduce provider dependency and exit assessments.
- Never send real customer financial or personal information without an approved data protection and security assessment.

**Residual risk:** Medium. External service availability and provider-side data handling are not independently controlled by the prototype.

## 5. Risk Treatment Priorities

| Priority | Risk IDs | Recommended action |
|---|---|---|
| High | R01–R07 | Maintain existing controls and strengthen security boundaries |
| Medium | R08–R09 | Improve audit completeness and input testing |
| High | R10 | Expand live-model and indirect prompt-injection testing |
| High | R11–R12 | Address before any real-world deployment |
| High | R13 | Assess provider security, data handling and service dependency |

## 6. Monitoring and Review

The risk register should be reviewed whenever:

- New banking operations are introduced.
- Authorization policies change.
- AI-agent capabilities or model providers change.
- New security vulnerabilities are identified.
- Audit or approval mechanisms are modified.
- External data sources are introduced.
- The intended system purpose or deployment environment changes.

Risk assessments should be updated based on test results and documented evidence.

## 7. Assessment Limitations

This register is a qualitative assessment of a simulated software prototype.

The project has an automated test suite with 92 passing tests at the time of this assessment. These tests provide evidence for specific application behaviours; they do not establish complete security assurance.

The assessment does not establish regulatory compliance, production readiness, complete resistance to prompt injection, or the absence of vulnerabilities.

A real financial institution would require a context-specific assessment incorporating its operational environment, threat landscape, regulatory obligations, third-party dependencies and risk appetite.

