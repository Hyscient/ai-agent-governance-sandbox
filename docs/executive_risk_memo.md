# Executive Risk Memo

**Subject:** Governance and Risk Assessment of the Governed AI Agent Sandbox

**Prepared for:** AI Risk Committee / Model Risk Committee

**Assessment type:** Prototype-level technical governance review

**System status:** Working LLM-integrated prototype

## 1. Executive Summary

The Governed AI Agent Sandbox is a simulated banking environment designed to demonstrate how AI-generated actions can be governed through deterministic authorization, human approval and controlled, auditable execution.

The prototype integrates a hosted large language model (LLM) to interpret user requests and propose supported banking tool calls. The LLM does not independently authorize or execute these operations. Proposed actions pass through an application-controlled validation and governance workflow before execution.

The governance architecture separates three responsibilities:

- **AI interpretation:** The LLM interprets requests and proposes tool calls.
- **Governance and authorization:** Deterministic application policies evaluate proposed actions and return ALLOW, REVIEW or DENY.
- **Execution and accountability:** The gateway controls execution, approval workflows, durable execution records and audit recording.

Sensitive actions require administrator approval, while prohibited or unauthorized actions are denied.

The current implementation has passed **338 automated tests**. Separately, the deterministic evaluation suite reports **12 of 12 scenarios passing**, representing a 100% scenario pass rate. These are distinct forms of evidence: automated tests assess implemented application behaviour, while the evaluation suite assesses predefined scenarios. The passing evaluation results include a documented cumulative-monitoring limitation in scenario `STRUCT-001`.

Phase 4 extended the prototype's financial execution controls through a durable execution ledger, request-level idempotency, transactional refund-limit enforcement and audit reconciliation. These controls improve execution integrity and recovery evidence but do not establish distributed exactly-once processing across the separate databases.

The prototype demonstrates practical application-level governance controls. However, it remains a research and demonstration system and is not suitable for production banking deployment.

## 2. Key Risks Identified

| Risk | Potential consequence | Current treatment |
|---|---|---|
| Unauthorized account access | Exposure of account information | Account ownership validation and application-level access restrictions |
| Unauthorized transactions | Improper movement or creation of funds | Deterministic policy enforcement, transaction validation and human approval |
| Approval bypass | Sensitive actions executed without review | Central execution gateway and controlled approval workflow |
| Approval replay | Repeated execution of an approved action | Conditional approval-state transitions, durable execution records and request-level idempotency |
| Transaction inconsistency | Incorrect account balances or incomplete execution evidence | SQLite transactions, durable execution ledger and reconciliation |
| Refund-limit circumvention | Excessive or repeated refunds | Individual review threshold, cumulative rolling limit and transactional enforcement |
| Audit manipulation | Loss of reliable accountability evidence | SHA-256 hash-chain verification and reconciliation-generated recovery evidence |
| AI-agent manipulation | Adversarial instructions influencing proposed actions | Governance enforcement and selected prompt-injection scenario testing |
| Invalid LLM proposals | Unexpected or malformed tool execution | Proposal validation and argument checking |
| External provider dependency | Service disruption or data exposure | Hosted LLM integration with API credentials stored outside the repository |

The risk register provides further detail on these risks, existing safeguards and residual limitations.

## 3. Implemented Safeguards

The prototype currently demonstrates:

- LLM-generated tool-call proposals through a hosted model.
- Separation of LLM decision support from authorization and execution.
- Deterministic ALLOW, REVIEW and DENY policy decisions.
- Account ownership and transaction validation.
- Administrator-only approval.
- Separation between transaction requester and reviewer.
- Conditional approval-state transitions to restrict approval reuse.
- Centralized application-level execution control.
- Durable financial execution records stored in the accounts database.
- Request-level idempotency to prevent repeated execution of the same financial request.
- Detection of attempts to reuse a request ID with different transaction parameters.
- Transactional enforcement of cumulative refund limits.
- An individual refund review threshold of more than €100.
- A cumulative rolling refund limit of €300 over 24 hours, with only successfully executed refunds counted.
- SQLite transactions and rollback for multi-account transfers.
- Reconciliation across financial execution records, approval records and audit events.
- Recovery audit events for identified missing evidence, without blindly repeating financial transactions.
- Persistent approval and audit records.
- Hash-chain verification for audit tamper evidence.
- Automated tests covering authorization, malformed proposals, privilege escalation, transaction integrity, idempotency, reconciliation and selected prompt-injection scenarios.

The governance engine remains responsible for authorization regardless of the action proposed by the LLM.

The current automated test suite contains **338 passing tests**. The separate evaluation suite reports **12 of 12 scenarios passing**. These results provide evidence of tested behaviour within the defined prototype scope, not proof of complete security, production readiness or regulatory compliance.

## 4. Outstanding Governance Gaps

The following limitations require attention before any real-world deployment:

1. **Limited adversarial evaluation:** Prompt-injection testing covers selected application-level scenarios but does not establish comprehensive resistance to direct or indirect prompt injection against the live model.
2. **Application-level authorization:** The prototype does not have a production-grade identity provider, independently enforced execution boundary or enterprise permission-management system.
3. **Audit assurance:** Hash-chain verification provides tamper evidence, but audit records are not independently anchored outside the local database. Reconciliation improves evidence completeness but does not provide independent audit protection.
4. **External LLM dependency:** The system depends on a hosted model provider. Provider availability, data handling, retention and exit arrangements require further assessment.
5. **Cross-database consistency:** Durable execution records, approval records and audit events are maintained across separate SQLite databases. Reconciliation addresses selected inconsistencies, but the system does not provide a distributed atomic transaction or a universal exactly-once guarantee across these databases.
6. **Recovery-state ambiguity:** An approved action without a corresponding financial execution record remains unresolved and requires controlled assessment. Reconciliation does not automatically execute such an action.
7. **Audit recovery validation:** Recovery markers are checked against the audit chain, but validation that a marker references the intended recovery event and matching original execution parameters requires further hardening.
8. **Evaluation limitations:** The deterministic evaluation suite passes all defined scenarios, but `STRUCT-001` identifies a cumulative-monitoring gap. Scenario pass rates do not establish comprehensive live-model robustness.
9. **No independent security assessment:** No formal penetration test or independent assurance review has been conducted.

The hash-chain implementation cannot prevent an attacker with unrestricted database access from rewriting records and recomputing the chain. Its integrity value is therefore limited without independently protected checkpoints.

The execution ledger and idempotency controls provide stronger application-level financial execution safeguards. However, they should not be interpreted as distributed exactly-once processing across financial execution, approval and audit persistence.

## 5. Regulatory and Framework Considerations

The project uses selected concepts from:

- EU Artificial Intelligence Act.
- General Data Protection Regulation (GDPR).
- NIST AI Risk Management Framework.
- ISO/IEC 42001.
- OWASP Top 10 for Large Language Model Applications.
- MITRE ATLAS.

The regulatory and framework mapping is intended to guide technical control design, risk identification and evidence collection.

No conclusion has been made that the simulated banking assistant is automatically a high-risk AI system under the EU AI Act. Classification depends on intended purpose, system characteristics and the applicable legal provisions.

For example, certain AI systems used to evaluate the creditworthiness of natural persons or establish credit scores are identified as high-risk under the AI Act. This prototype does not perform those functions.

The project does not establish regulatory compliance, conformity assessment or ISO/IEC 42001 certification.

The use of a hosted LLM also introduces data-protection and third-party risk considerations that would require assessment before real personal or confidential financial information could be processed.

## 6. Recommendations

| Priority | Recommendation | Expected benefit |
|---|---|---|
| High | Expand direct and indirect prompt-injection testing against the live model | Improve understanding of adversarial exposure |
| High | Strengthen identity and independently enforced execution-boundary controls | Reduce authorization bypass risk |
| High | Assess hosted LLM provider data handling and dependency risks | Improve privacy and third-party risk management |
| High | Harden audit recovery-marker validation and investigate inconsistent records | Improve recovery evidence integrity |
| Medium | Introduce independently protected audit checkpoints | Strengthen audit integrity assurance |
| Medium | Expand evaluation coverage, including cumulative monitoring and unexpected tool-call proposals | Improve evidence quality and agent execution reliability |
| Medium | Develop a lightweight human-review demonstration interface | Improve operational transparency |
| Medium | Test cross-database interruption, recovery and reconciliation under broader failure conditions | Improve understanding of operational resilience |
| Medium | Conduct independent security assessment and penetration testing | Identify weaknesses beyond the current test scope |

Recommendations should be prioritized according to risk, intended deployment context and available resources.

## 7. Committee Decision

**Proposed decision: Approve continued development as a controlled research and demonstration prototype.**

The current implementation provides evidence of a working LLM-integrated governance architecture and justifies further development and testing within a simulated environment.

Phase 4 adds meaningful execution-integrity capabilities, including durable financial execution records, idempotency, transactional refund-limit enforcement and reconciliation. These controls improve the prototype's risk treatment but do not remove its cross-database, identity, audit-assurance or live-model limitations.

This proposed decision is limited to continued prototype development. It does not constitute institutional acceptance of the residual risks for production operations.

Approval for production use, connection to real financial infrastructure or processing of real customer data is not recommended.

Any future deployment proposal should be subject to additional security, operational, privacy, third-party and regulatory assessment.

## 8. Overall Assessment

The project demonstrates how selected AI governance and security principles can be translated into practical application-level controls and measurable testing evidence.

Its strongest capabilities are the separation of AI-generated proposals from deterministic authorization, centralized execution control, human approval, durable financial execution records, request-level idempotency, transactional refund controls, reconciliation and tamper-evident audit logging.

The principal residual risks concern adversarial model behaviour, production-grade identity and execution security, external provider dependency, cross-database consistency, recovery-state validation and independent audit assurance.

**Overall conclusion:** The prototype provides a credible technical demonstration of governed AI-agent execution, with expanded execution-integrity controls, measurable test evidence, clearly documented limitations and a defined path for further assurance work.