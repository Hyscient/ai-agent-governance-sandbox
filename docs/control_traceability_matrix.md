
# AI Governance Control Traceability Matrix

## 1. Purpose

This matrix connects governance and security requirements to the technical controls implemented in the Governed AI Agent Sandbox.

It provides traceability between:

- Regulatory and industry framework references.
- Identified system risks.
- Implemented technical controls.
- Relevant source-code modules.
- Automated testing evidence.
- Outstanding control gaps.

This is a prototype-level control mapping, not a declaration of regulatory compliance, conformity or certification.

## 2. Control Status

| Status | Meaning |
|---|---|
| Implemented | The described technical control exists in the current implementation |
| Partially implemented | Some control elements exist, but important capabilities or assurance evidence remain outstanding |
| Planned | The control has been identified but is not implemented |
| Not applicable yet | The control depends on a future system capability or deployment context |

A passing automated test demonstrates a particular tested behaviour. It does not establish that a complete regulatory or framework requirement has been satisfied.

Control status describes the project's implementation maturity, not its legal compliance status.

## 3. EU AI Act Control Mapping

The following provisions are used as conditional design references. Their legal applicability depends on the system's intended purpose, classification and role in the AI value chain.

| Reference | Requirement or subject | Related implementation | Evidence | Status |
|---|---|---|---|---|
| Article 9 | Risk management system for high-risk AI systems | Project risk register, risk identification and mitigation controls | `docs/risk_register.md` | Partially implemented |
| Article 12 | Record-keeping for high-risk AI systems | Persistent audit records and hash-chain verification | `src/audit.py`, `tests/test_audit.py`, `tests/test_gateway_audit.py` | Partially implemented |
| Article 14 | Human oversight of high-risk AI systems | Administrator approval workflow and separation of duties | `src/approvals.py`, `src/gateway.py`, `tests/test_approvals.py` | Partially implemented |
| Article 15 | Accuracy, robustness and cybersecurity of high-risk AI systems | Input validation, access restrictions, transaction rollback and security testing | `src/llm_executor.py`, `src/tools.py`, `src/access.py`, `tests/` | Partially implemented |

**Applicability note:** Articles 9, 12, 14 and 15 impose requirements on high-risk AI systems. This simulated banking assistant has not been established as a high-risk AI system. The mapping is therefore a technical design reference, not a conclusion that these provisions legally apply.

The project does not implement a complete high-risk AI risk-management system, conformity assessment or regulatory documentation package.

The presence of an approval workflow does not, by itself, demonstrate compliance with Article 14. Similarly, application audit records do not establish that all applicable Article 12 logging and record-keeping requirements have been met.

## 4. GDPR Control Mapping

GDPR requirements are relevant where personal data is processed. The prototype primarily uses synthetic user and account information. However, natural-language requests are sent to a hosted LLM provider, so data minimisation and provider data handling remain relevant design considerations if personal data is included in those requests.

| Reference | Requirement or principle | Related implementation | Evidence | Status |
|---|---|---|---|---|
| Article 5(1)(c) | Data minimisation | Limited synthetic user and account data | `src/tools.py`, `src/llm_agent.py` | Partially implemented |
| Article 5(1)(f) | Integrity and confidentiality | Application-level access restrictions and audit controls | `src/access.py`, `src/audit.py` | Partially implemented |
| Article 25 | Data protection by design and by default | Separation of policy enforcement, execution and audit functions | `src/policies.py`, `src/gateway.py` | Partially implemented |
| Article 32 | Security of processing | Access controls, validation and tamper-evident audit records | `src/tools.py`, `src/access.py`, `src/audit.py` | Partially implemented |

**Applicability note:** These controls demonstrate selected privacy and security design principles. They do not establish GDPR compliance.

The prototype does not implement a complete privacy management programme, encryption strategy, data-subject rights workflow or production access-management system.

The use of a hosted LLM also requires consideration of provider processing terms, data retention, controller and processor responsibilities, and international data transfers where applicable before any real personal data is introduced.

## 5. NIST AI Risk Management Framework Mapping

| Function | Governance objective | Project implementation | Evidence | Status |
|---|---|---|---|---|
| GOVERN | Establish accountability and risk-management responsibilities | Defined user roles, approval responsibilities and risk register | `src/session.py`, `src/approvals.py`, `docs/risk_register.md` | Partially implemented |
| MAP | Identify system context, intended use and potential harms | System description, architecture and risk identification | `docs/ai_system_description.md`, `docs/architecture.md`, `docs/risk_register.md` | Partially implemented |
| MEASURE | Evaluate risks and technical control effectiveness | Automated functional, authorization, input-validation and audit-integrity tests | `tests/` | Partially implemented |
| MANAGE | Apply controls to address identified risks | Policy enforcement, approval workflow, transaction rollback and audit logging | `src/policies.py`, `src/gateway.py`, `src/approvals.py`, `src/audit.py` | Partially implemented |

The project uses the NIST AI RMF as a risk-management reference.

The system description, architecture and risk register provide initial MAP-related documentation. Automated tests provide selected MEASURE evidence, while the governance engine and approval workflow demonstrate technical MANAGE controls.

The project does not claim complete implementation of the NIST AI RMF or an independently validated AI risk-management programme.

## 6. ISO/IEC 42001 Mapping

ISO/IEC 42001 provides requirements for an organisational AI management system.

The following clauses are used as reference points for the prototype's documentation and engineering practices.

| Reference | Subject | Project evidence | Status |
|---|---|---|---|
| Clause 6 | Planning and addressing AI-related risks | Risk register and identified mitigation measures | Partially implemented |
| Clause 8 | Operational planning and control | Defined AI proposal, policy evaluation, execution and approval workflows | Partially implemented |
| Clause 9 | Performance evaluation | Automated tests and audit-chain verification | Partially implemented |
| Clause 10 | Continual improvement | Documented limitations, test results and planned improvements | Partially implemented |

**Applicability note:** ISO/IEC 42001 specifies requirements for an organisational AI management system. This software prototype is not an implemented organisational management system and has not been certified against the standard.

The project demonstrates selected engineering and documentation practices inspired by the standard. It does not establish organisational conformity with its requirements.

## 7. Technical Security References

| Reference | Security concern | Project control | Evidence | Status |
|---|---|---|---|---|
| OWASP Top 10 for LLM Applications – Prompt Injection | Manipulation of AI-agent instructions | LLM proposals are subject to deterministic governance; prompt-injection bypass scenario tested | `src/llm_agent.py`, `src/llm_executor.py`, `src/gateway.py`, `tests/test_llm_handler.py` | Partially implemented |
| OWASP Top 10 for LLM Applications – Excessive Agency | AI systems performing unauthorized actions | Central policy evaluation, argument validation and controlled tool execution | `src/llm_executor.py`, `src/policies.py`, `src/gateway.py`, `tests/test_tool_access.py` | Partially implemented |
| MITRE ATLAS | Adversarial threats against AI systems | Initial adversarial scenarios covering prompt injection and privilege escalation | `tests/test_llm_handler.py`, `docs/risk_register.md` | Partially implemented |

**Testing limitation:** The prompt-injection test uses a simulated LLM proposal to verify that the application governance boundary cannot be bypassed through that tested workflow.

It does not establish comprehensive resistance to direct or indirect prompt injection against the live model.

The project has not completed a comprehensive threat-mapping exercise against OWASP or MITRE ATLAS. These references identify relevant security concerns and guide further testing.

These are technical security references, not legislation or certification requirements.

## 8. Evidence Register

The following project files provide implementation and testing evidence.

| Evidence ID | Evidence item | Location |
|---|---|---|
| E01 | System description | `docs/ai_system_description.md` |
| E02 | System architecture | `docs/architecture.md` |
| E03 | Risk register | `docs/risk_register.md` |
| E04 | Deterministic policy enforcement | `src/policies.py`, `tests/test_policies.py` |
| E05 | Central execution gateway | `src/gateway.py`, `tests/test_gateway.py` |
| E06 | Banking operations and persistence | `src/tools.py`, `tests/test_tools.py` |
| E07 | Human approval workflow | `src/approvals.py`, `tests/test_approvals.py` |
| E08 | Audit logging and integrity verification | `src/audit.py`, `tests/test_audit.py`, `tests/test_gateway_audit.py` |
| E09 | Gateway access controls | `src/access.py`, `tests/test_tool_access.py` |
| E10 | Hosted LLM client and agent | `src/llm_client.py`, `src/llm_agent.py`, `tests/test_llm_agent.py` |
| E11 | LLM proposal validation and handling | `src/llm_executor.py`, `src/llm_handler.py`, `tests/test_llm_executor.py`, `tests/test_llm_handler.py` |
| E12 | Simulated user session | `src/session.py`, `tests/test_session.py` |
| E13 | Automated test suite | `tests/` |

**Latest recorded test result: 198 passed.**

This result reflects the complete test suite at the time of this document update. It should be refreshed whenever the implementation or tests change.

The test result is evidence of successful execution of the current automated tests, not proof of complete control effectiveness or regulatory compliance.

## 9. Identified Control Gaps

The following areas require further development before stronger assurance claims can be made.

| Gap ID | Identified gap | Recommended improvement |
|---|---|---|
| G01 | Limited supported agent operations and tool-call handling | Expand tool-call validation and test unexpected, repeated or multiple tool proposals |
| G02 | Limited live-model and indirect prompt-injection testing | Conduct adversarial testing against the hosted model and external content |
| G03 | Application-level authorization only | Introduce a stronger trusted execution boundary and production-grade identity controls |
| G04 | No externally protected audit checkpoints | Add independent audit integrity verification and protected storage |
| G05 | No enterprise identity management | Introduce authenticated identities and managed permissions |
| G06 | Limited evaluation metrics | Add structured model, security and governance evaluation metrics |
| G07 | No production privacy management controls | Assess encryption, retention, provider processing and data-subject rights requirements |
| G08 | External LLM provider dependency | Assess service availability, data handling, provider risk and exit arrangements |
| G09 | Limited concurrency and cross-database consistency assurance | Add concurrency testing, idempotency controls and stronger transaction recovery mechanisms |
| G10 | Limited independent control validation | Introduce independent security review and documented assurance testing |

These gaps are development priorities. Their presence does not necessarily mean that the corresponding technical controls are entirely absent; it identifies areas where the current implementation or supporting evidence is insufficient for stronger assurance claims.

## 10. Assurance Conclusion

The current prototype demonstrates several practical technical governance controls:

- LLM-generated tool-call proposals.
- Deterministic authorization independent of the LLM.
- Centralized execution.
- Human approval and separation of duties.
- Input and transaction validation.
- Persistent audit logging.
- Tamper-evident audit-chain verification.
- Automated testing of governance behaviour.
- Initial adversarial testing of prompt-injection and privilege-escalation scenarios.

The traceability matrix identifies where these controls support selected regulatory and framework expectations and where further implementation is required.

The project does not establish legal compliance, ISO certification, production readiness or complete AI system assurance.

Future development will focus on closing identified gaps and producing additional evidence through adversarial testing, control validation, independent review and documented assurance results.
