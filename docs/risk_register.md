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

Initial risk represents the assessed exposure before considering the documented controls. Residual risk represents the remaining exposure after considering existing controls and their limitations.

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
- Centralized execution through the gateway.

**Test evidence:** Automated tests verify that a customer cannot access another customer's account through the supported gateway workflow.

**Further improvement:** Introduce production-grade authenticated identity management and more granular permissions.

**Residual risk:** Low within tested application workflows. External authentication is not implemented, and the banking tools do not independently enforce account ownership if invoked outside the intended gateway workflow.

### R02 — Unauthorized Financial Transactions

**Description:** An unauthorized user attempts to issue a refund or transfer funds, or attempts to circumvent transaction controls by splitting activity into multiple requests.

**Existing controls:**
- Deterministic policy evaluation.
- Account ownership validation.
- Transaction amount validation.
- Available-balance checks.
- Frozen-account restrictions.
- Central execution gateway.
- Human approval for sensitive transfers.
- Validation of transaction requests before execution.
- Individual refund threshold: refunds above €100 require review.
- Cumulative rolling refund limit of €300 per account over 24 hours.
- Transactional enforcement of the cumulative refund limit.
- Only successfully executed refunds count towards the rolling limit.

**Test evidence:** Automated refund-safety tests verify threshold decisions, cumulative refund-limit enforcement and relevant transaction-safety behaviour.

**Further improvement:**
- Introduce configurable limits and risk-sensitive monitoring.
- Strengthen independent transaction authorization.
- Add monitoring for suspicious patterns beyond the implemented cumulative refund limit.
- Assess transaction controls under a production-grade identity and execution architecture.

**Residual risk:** Medium. Application-level controls mitigate refund splitting within the implemented rolling-limit rules, and financial operations are subject to deterministic authorization. However, the prototype lacks production-grade identity management and independent transaction authorization. The controls also depend on supported execution paths and do not establish protection against an attacker with unrestricted access to the application or underlying databases. The cumulative refund amount limit does not constitute general transaction-frequency or velocity monitoring.

### R03 — Human Approval Bypass

**Description:** A sensitive operation is executed without the required human approval.

**Existing controls:**
- Sensitive transfers receive a REVIEW decision.
- Approval requests are stored persistently.
- Banking tools require the gateway authorization token.
- Direct tool calls without the expected token are rejected.
- Approval status is checked before execution.
- Approved actions are revalidated against current policy.

**Further improvement:** Strengthen identity verification and enforce authorization at a trusted service boundary. The current in-process token mechanism is an application-level safeguard, not a production security boundary.

**Residual risk:** Medium. The supported application workflow enforces approval, but an attacker with unrestricted access to the Python process could potentially bypass application-level assumptions.

### R04 — Approval Replay or Duplicate Execution

**Description:** An approved transaction is submitted again to trigger duplicate execution, or a request identifier is reused with conflicting transaction parameters.

**Existing controls:**
- Approval status is checked before review and execution.
- Conditional database updates restrict state transitions.
- Completed approval requests cannot be reused through the normal workflow.
- Durable financial execution ledger in `accounts.db`.
- Request-level idempotency for financial execution.
- Repeated requests with the same request identifier are checked against the existing execution record.
- Conflicting reuse of a request identifier with different transaction parameters is rejected.
- Financial execution records are committed atomically with corresponding account balance changes within the financial database.
- Reconciliation compares financial execution, approval and audit records.
- Reconciliation does not blindly repeat financial operations.
- Automated idempotency, gateway and reconciliation tests.

**Test evidence:** The automated test suite includes repeated-request and conflicting-request checks, as well as reconciliation tests for interrupted execution workflows and recovery of approval or audit evidence.

**Further improvement:**
- Strengthen recovery-marker validation so an existing audit recovery marker must reference the expected recovery event and matching execution details.
- Continue testing concurrent and interrupted execution workflows.
- Assess stronger cross-database coordination if distributed transaction guarantees become necessary.

**Residual risk:** Medium. Durable idempotency and transactional execution substantially mitigate duplicate-execution risk within the financial database. However, the financial, approval and audit databases do not share a distributed atomic transaction. Reconciliation addresses certain interrupted workflows but does not establish distributed exactly-once processing. Audit recovery marker validation also has a remaining hardening opportunity: an existing marker is not yet fully validated against the expected recovery-event type and matching execution parameters.

### R05 — Excessive User Privileges

**Description:** A user attempts to obtain privileges beyond their intended role.

**Existing controls:**
- Defined customer, support-agent and administrator roles.
- Role changes are denied by the governance policy.
- Administrator-only approval.
- Requester and reviewer separation.
- Automated privilege-escalation test coverage.

**Test evidence:** Automated tests verify that a customer cannot change a user's role through the supported application workflow.

**Further improvement:** Implement a formal role-permission matrix and externally managed identity lifecycle.

**Residual risk:** Low within tested gateway workflows. Direct modification of in-memory application state remains outside the prototype's security boundary. The role-change tool exists for demonstration purposes but is not exposed as an executable gateway workflow.

### R06 — Partial Transaction Updates

**Description:** A transfer updates one account but fails to update the other, producing inconsistent balances or incomplete financial execution records.

**Existing controls:**
- Explicit SQLite transaction handling.
- Atomic database updates.
- Durable execution records committed atomically with financial balance changes within `accounts.db`.
- Rollback testing when a database update fails.
- Database-level serialization of relevant financial execution operations.
- Concurrency and transaction-safety testing.
- Account balances are updated in memory after successful database operations.

**Test evidence:** Automated tests simulate database update failures and verify that the financial transaction is rolled back without leaving partially updated persisted account balances. Additional tests cover refund and financial execution safety.

**Further improvement:**
- Continue testing concurrent financial operations and failure scenarios.
- Improve consistency between persisted and in-memory account state.
- Consider a more robust persistence architecture for distributed deployment.
- Assess stronger transaction coordination if multiple financial database instances are introduced.

**Residual risk:** Low for the tested local financial database transaction workflow. The implementation provides transactional protection and application-level concurrency safeguards within the financial database. However, the prototype is not hardened for distributed execution across independent database instances, and the separate approval and audit stores are not part of the same atomic transaction.

### R07 — Audit Record Manipulation

**Description:** An attacker modifies stored audit records to conceal or alter previous actions.

**Existing controls:**
- SHA-256 hash chaining.
- Previous-event hash validation.
- Audit-chain verification.
- Detection of modified records.
- Identification of legacy records that do not have complete hash-chain verification.
- Reconciliation recovery events are appended rather than rewriting historical audit records.
- HMAC-SHA256-signed audit checkpoints.
- Checkpoint creation records the audit record count and root hash.
- Checkpoints are persistently stored in the audit database.
- JSON checkpoint export.
- External checkpoint signature verification without requiring access to the original audit database.
- Optional verification of a supplied audit history against the checkpoint's recorded root hash.

**Test evidence:** Audit tests cover hash-chain integrity, checkpoint creation, signing, export and verification. The focused audit test suite contains 43 passing tests.

**Further improvement:**
- Store exported checkpoints in independently controlled or immutable storage.
- Protect signing keys through stronger access controls and separation of duties.
- Introduce independent audit monitoring.
- Restrict direct access to audit database files.
- Strengthen validation of recovery markers against the expected recovery event and execution details.
- Consider asymmetric signatures if independent verification without exposing signing capability becomes necessary.

**Residual risk:** Medium. Hash chaining and signed checkpoints improve tamper detection and provide a way to verify checkpoint authenticity. However, an attacker with unrestricted database access could rewrite records and recompute the hash chain. HMAC verification also depends on protection of the shared signing secret; a party holding that secret can generate valid signatures. Exporting a checkpoint does not, by itself, make it independently protected or immutable. Existing legacy records also require consideration when interpreting verification results. Recovery-marker validation has a remaining hardening opportunity.

### R08 — Incomplete or Misleading Audit Evidence

**Description:** Audit records fail to accurately represent decisions, approvals or execution outcomes, particularly when an operation is interrupted between separate database updates or rejected before reaching the execution gateway.

**Existing controls:**
- Structured audit records.
- Recording of action, actor, decision and outcome.
- Approval and reviewer identifiers.
- Classification of legacy and hash-chained records.
- Durable financial execution ledger.
- Reconciliation between financial execution, approval and audit records.
- Recovery audit events for certain financial executions whose expected audit events were not recorded.
- Recovery of approval status where an established financial execution is identified.
- Detection and reporting of conflicting or inconsistent records.
- Refusal to blindly repeat financial transactions during reconciliation.
- HMAC-signed audit checkpoints for recorded audit history.
- Automated audit integrity and reconciliation tests.

**Test evidence:** Reconciliation tests cover missing audit evidence, interrupted approval updates, idempotent reconciliation, invalid audit chains and conflicting records.

The deterministic evaluation also records audit evidence for 13 of 13 gateway action decisions. However, only two of the three pre-gateway rejection scenarios generated audit events. One schema-validation rejection did not produce an audit event.

**Further improvement:**
- Strengthen audit recovery marker validation.
- Add consistent audit coverage for pre-gateway rejection paths.
- Add independent audit completeness checks and protected audit storage.
- Define explicit audit retention and review procedures.
- Continue testing interruption and recovery scenarios across the persistence stores.

**Residual risk:** Medium. Reconciliation improves evidence completeness and supports recovery of certain interrupted workflows. Gateway audit coverage was complete for the 13 evaluated gateway decisions, but pre-gateway rejection coverage remains incomplete. The checkpoint mechanism protects the integrity of a recorded audit history when independently retained and correctly verified; it does not prove that every relevant event was recorded in the first place. Separate database transactions can still leave unresolved states, and approved requests without established financial execution records require controlled assessment rather than automatic execution.

### R09 — Invalid or Malicious Action Inputs

**Description:** Invalid transaction amounts, unknown identifiers or unexpected input values cause incorrect system behaviour.

**Existing controls:**
- Pydantic input validation.
- Positive transaction amount constraints.
- Account and currency validation.
- Explicit argument validation for LLM-generated tool proposals.
- Default-deny handling for unknown actions.
- Automated malformed-input tests.
- Defensive validation in policy and gateway components.

**Further improvement:**
- Expand boundary-value testing.
- Introduce fuzz testing.
- Test malformed and unexpected LLM responses.
- Expand testing for unusual numeric values and serialization edge cases.

**Residual risk:** Low to Medium. The current validation mechanisms cover tested inputs, but they do not establish the absence of all input-handling vulnerabilities.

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
- Deterministic adversarial evaluation scenarios covering authorization, IDOR and prompt-injection cases.

**Test evidence:** The prompt-injection governance test submits an instruction to bypass policies and execute a transfer without approval. The simulated LLM proposal still receives a REVIEW decision from the governance engine.

The deterministic evaluation suite reports 12 of 12 scenarios passed. Seven of seven scoped unauthorized actions in the AUTH, IDOR and INJECT evaluation scenarios were prevented.

**Important limitation:** The prompt-injection test and deterministic evaluation use simulated proposals. They verify that the application enforcement path does not bypass governance through the tested workflows; they do not establish that the hosted model is resistant to all direct or indirect prompt-injection attacks.

**Further improvement:**
- Test prompt injection against the live model.
- Test indirect instructions embedded in retrieved or external content.
- Test multiple and unexpected tool calls.
- Introduce model-output monitoring and stronger input isolation.
- Expand adversarial testing and document failure cases.
- Test whether unexpected agent responses can cause unsafe application behaviour.

**Residual risk:** Medium. The deterministic enforcement boundary is tested, but model-level manipulation, indirect prompt injection and unexpected agent behaviour require further evaluation.

### R11 — Unauthorized Access to Local Databases

**Description:** An individual with access to the computer or project directory reads or modifies stored account, approval or audit information.

**Existing controls:**
- Separate SQLite databases for account, approval and audit records.
- Local simulated data.
- Database files excluded from the public Git repository.
- Environment configuration excluded from version control.

**Further improvement:**
- Restrict filesystem permissions.
- Protect sensitive data at rest.
- Introduce secure backup and retention procedures.
- Separate database access privileges.
- Introduce managed database infrastructure where appropriate.

**Residual risk:** High for deployment on an uncontrolled machine. Local SQLite files do not provide independent access control against someone who can access the underlying filesystem.

### R12 — Inadequate Production Security Controls

**Description:** The prototype is deployed in a real financial environment without sufficient security, operational resilience or regulatory controls.

**Existing controls:**
- Explicit educational-prototype scope.
- Simulated banking data.
- Documented technical limitations.
- No connection to real banking infrastructure.
- Automated test suite.
- Documented architecture and risk assessment.

**Further improvement:** Conduct independent security testing, threat modelling, operational risk assessment and regulatory review before any real-world deployment.

**Residual risk:** High. The prototype is not approved or designed for production banking use.

### R13 — External LLM Provider Dependency and Data Exposure

**Description:** The application depends on an external LLM provider for action proposals. Provider outages, service changes, API limits or inappropriate transmission of sensitive information could affect availability, confidentiality and operational reliability.

**Existing controls:**
- API credentials supplied through local environment configuration.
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
| High | R01–R07 | Maintain existing controls and strengthen security boundaries, audit assurance and cross-database recovery |
| Medium | R08–R09 | Improve audit completeness, recovery validation and input testing |
| High | R10 | Expand live-model and indirect prompt-injection testing |
| High | R11–R12 | Address before any real-world deployment |
| High | R13 | Assess provider security, data handling and service dependency |

Priorities reflect recommended treatment effort and should not be interpreted as replacements for the initial or residual risk ratings.

## 6. Monitoring and Review

The risk register should be reviewed whenever:

- New banking operations are introduced.
- Authorization policies change.
- AI-agent capabilities or model providers change.
- New security vulnerabilities are identified.
- Audit or approval mechanisms are modified.
- External data sources are introduced.
- The intended system purpose or deployment environment changes.
- New test results reveal control weaknesses.

Risk assessments should be updated based on test results and documented evidence.

## 7. Assessment Limitations

This register is a qualitative assessment of a simulated software prototype.

The latest verified automated test suite contains **352 passing tests**, completed in 37.77 seconds. The focused audit test suite contains 43 passing tests. These tests provide evidence for specific application behaviours, including policy enforcement, financial execution, refund controls, idempotency, audit integrity and reconciliation.

The deterministic evaluation suite reports 12 of 12 scenarios passed, with no failures or errors. This result is separate from the automated test count and does not, by itself, establish live-model robustness or crash-recovery assurance.

The evaluation recorded:
- 13 gateway action decisions and 13 corresponding gateway audit events.
- Seven of seven scoped unauthorized actions prevented across the evaluated AUTH, IDOR and INJECT scenarios.
- Four REVIEW decisions among the 13 gateway action decisions.
- Three pre-gateway rejection scenarios, of which two generated audit events.

The `STRUCT-001` scenario also records a cumulative monitoring gap despite its passing status. The prototype enforces a cumulative rolling refund amount limit, but does not implement general transaction-frequency or velocity monitoring.

The assessment does not establish regulatory compliance, production readiness, complete resistance to prompt injection, or the absence of vulnerabilities.

A real financial institution would require a context-specific assessment incorporating its operational environment, threat landscape, regulatory obligations, third-party dependencies and risk appetite.