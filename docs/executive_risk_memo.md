
# Executive Risk Memo

**Subject:** Governance and Risk Assessment of the Governed AI Agent Sandbox

**Prepared for:** AI Risk Committee / Model Risk Committee

**Assessment type:** Prototype-level technical governance review

**System status:** Working LLM-integrated prototype

## 1. Executive Summary

The Governed AI Agent Sandbox is a simulated banking environment designed to demonstrate how AI-generated actions can be governed through deterministic authorization, human approval and auditable execution.

The prototype integrates a hosted large language model (LLM) to interpret user requests and propose supported banking tool calls. The LLM does not independently authorize or execute these operations. Proposed actions pass through an application-controlled validation and governance workflow before execution.

The governance architecture separates three responsibilities:

- **AI interpretation:** The LLM interprets requests and proposes tool calls.
- **Governance and authorization:** Deterministic application policies evaluate proposed actions and return ALLOW, REVIEW or DENY.
- **Execution and accountability:** The gateway controls execution, approval workflows and audit recording.

Sensitive actions require administrator approval, while prohibited or unauthorized actions are denied.

The current implementation has passed **198 automated tests**, covering core banking operations, authorization controls, approval workflows, LLM proposal handling, transaction integrity and audit verification.

The prototype demonstrates practical application-level governance controls. However, it remains a research and demonstration system and is not suitable for production banking deployment.

## 2. Key Risks Identified

| Risk | Potential consequence | Current treatment |
|---|---|---|
| Unauthorized account access | Exposure of account information | Account ownership validation and application-level access restrictions |
| Unauthorized transactions | Improper movement or creation of funds | Deterministic policy enforcement and human approval |
| Approval bypass | Sensitive actions executed without review | Central execution gateway and controlled tool-access workflow |
| Approval replay | Repeated execution of an approved action | Conditional approval-state transitions and controlled execution workflow |
| Transaction inconsistency | Incorrect account balances | SQLite transactions and rollback for multi-account transfers |
| Audit manipulation | Loss of reliable accountability evidence | SHA-256 hash-chain verification |
| AI-agent manipulation | Adversarial instructions influencing proposed actions | Governance enforcement and initial prompt-injection scenario testing |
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
- SQLite transactions and rollback for multi-account transfers.
- Persistent approval and audit records.
- Hash-chain verification for audit tamper detection.
- Automated tests for authorization, malformed proposals, privilege escalation and selected prompt-injection scenarios.

The governance engine remains responsible for authorization regardless of the action proposed by the LLM.

The current test suite contains **198 passing tests**. These provide evidence of tested application behaviour, not proof of complete security or regulatory compliance.

## 4. Outstanding Governance Gaps

The following limitations require attention before any real-world deployment:

1. **Limited adversarial evaluation:** Prompt-injection testing covers selected application-level scenarios but does not establish comprehensive resistance to direct or indirect prompt injection against the live model.
2. **Application-level authorization:** The prototype does not have a production-grade identity provider, independently enforced execution boundary or enterprise permission-management system.
3. **Audit assurance:** Hash-chain verification provides tamper evidence, but audit records are not independently anchored outside the local database.
4. **External LLM dependency:** The system depends on a hosted model provider. Provider availability, data handling, retention and exit arrangements require further assessment.
5. **Limited operational resilience:** The prototype has not undergone production-scale concurrency, availability or recovery testing. Cross-database execution is not guaranteed to be exactly once.
6. **No independent security assessment:** No formal penetration test or independent assurance review has been conducted.

The hash-chain implementation cannot prevent an attacker with unrestricted database access from rewriting records and recomputing the chain. Its integrity value is therefore limited without independently protected checkpoints.

SQLite transaction handling protects the database updates within a simulated transfer, but does not provide complete transaction coordination across approval, execution and audit databases.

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
| High | Strengthen identity and execution-boundary controls | Reduce authorization bypass risk |
| High | Assess hosted LLM provider data handling and dependency risks | Improve privacy and third-party risk management |
| Medium | Introduce independently protected audit checkpoints | Strengthen audit integrity assurance |
| Medium | Expand structured security and governance evaluation | Improve evidence quality |
| Medium | Test multiple and unexpected tool-call proposals | Improve agent execution reliability |
| Medium | Develop a lightweight human-review demonstration interface | Improve operational transparency |
| Medium | Introduce stronger idempotency and concurrency controls | Reduce duplicate-execution and stale-state risks |

Recommendations should be prioritized according to risk, intended deployment context and available resources.

## 7. Committee Decision

**Proposed decision: Approve continued development as a controlled research and demonstration prototype.**

The current implementation provides evidence of a working LLM-integrated governance architecture and justifies further development and testing within a simulated environment.

This proposed decision is limited to continued prototype development. It does not constitute institutional acceptance of the residual risks for production operations.

Approval for production use, connection to real financial infrastructure or processing of real customer data is not recommended.

Any future deployment proposal should be subject to additional security, operational, privacy, third-party and regulatory assessment.

## 8. Overall Assessment

The project demonstrates how selected AI governance and security principles can be translated into practical application-level controls and measurable testing evidence.

Its strongest capabilities are the separation of AI-generated proposals from deterministic authorization, centralized execution control, human approval, transaction integrity and tamper-evident audit logging.

The principal residual risks concern adversarial model behaviour, production-grade identity and execution security, external provider dependency, concurrency and independent audit assurance.

**Overall conclusion:** The prototype provides a credible technical demonstration of governed AI-agent execution, with clearly documented limitations and a defined path for further assurance work.
