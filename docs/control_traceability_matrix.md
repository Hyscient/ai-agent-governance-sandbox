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

This is a prototype-level control mapping, not a declaration of regulatory compliance or certification.

## 2. Control Status

| Status | Meaning |
|---|---|
| Implemented | Control exists in the current implementation |
| Partially implemented | Some control elements exist, but important capabilities remain outstanding |
| Planned | Control has been identified but is not implemented |
| Not applicable yet | Depends on a future system capability or deployment context |

## 3. EU AI Act Control Mapping

The following provisions are used as conditional design references. Their legal applicability depends on the system's intended purpose, classification and role in the AI value chain.

| Reference | Requirement or subject | Related implementation | Evidence | Status |
|---|---|---|---|---|
| Article 9 | Risk management system for high-risk AI systems | Project risk register and risk mitigation controls | `docs/risk_register.md` | Partially implemented |
| Article 12 | Record-keeping for high-risk AI systems | Persistent audit records and hash-chain verification | `src/audit.py`, `tests/test_audit.py` | Partially implemented |
| Article 14 | Human oversight of high-risk AI systems | Administrator approval workflow and separation of duties | `src/approvals.py`, `src/gateway.py`, `tests/test_approvals.py` | Partially implemented |
| Article 15 | Accuracy, robustness and cybersecurity of high-risk AI systems | Input validation, access restrictions, transaction rollback and audit-integrity tests | `src/tools.py`, `src/access.py`, `tests/` | Partially implemented |

**Applicability note:** Articles 9, 12, 14 and 15 impose requirements on high-risk AI systems. This simulated banking assistant has not been established as a high-risk AI system. The mapping is therefore a technical design reference, not a conclusion that these provisions legally apply.

The current prototype also does not implement a complete high-risk AI management system, conformity assessment or regulatory documentation package.

## 4. GDPR Control Mapping

GDPR requirements are relevant where personal data is processed. The prototype currently uses synthetic user and account information.

| Reference | Requirement or principle | Related implementation | Evidence | Status |
|---|---|---|---|---|
| Article 5(1)(c) | Data minimisation | Limited synthetic user and account data | `src/tools.py` | Partially implemented |
| Article 5(1)(f) | Integrity and confidentiality | Application-level access restrictions and audit controls | `src/access.py`, `src/audit.py` | Partially implemented |
| Article 25 | Data protection by design and by default | Separation of policy enforcement, execution and audit functions | `src/policies.py`, `src/gateway.py` | Partially implemented |
| Article 32 | Security of processing | Access controls, validation and tamper-evident audit records | `src/tools.py`, `src/access.py`, `src/audit.py` | Partially implemented |

**Applicability note:** These controls demonstrate selected privacy and security design principles. They do not establish GDPR compliance. The prototype does not implement a complete privacy management programme, encryption strategy, data-subject rights workflow or production access-management system.

## 5. NIST AI Risk Management Framework Mapping

| Function | Governance objective | Project implementation | Evidence | Status |
|---|---|---|---|---|
| GOVERN | Establish accountability and risk-management responsibilities | Defined user roles, approval responsibilities and risk register | `src/approvals.py`, `docs/risk_register.md` | Partially implemented |
| MAP | Identify system context, intended use and potential harms | System description, architecture and risk identification | `docs/ai_system_description.md`, `docs/architecture.md`, `docs/risk_register.md` | Implemented at prototype level |
| MEASURE | Evaluate risks and technical control effectiveness | Automated functional, authorization and audit-integrity tests | `tests/` | Partially implemented |
| MANAGE | Apply controls to address identified risks | Policy enforcement, approval workflow, transaction rollback and audit logging | `src/policies.py`, `src/gateway.py`, `src/approvals.py`, `src/audit.py` | Partially implemented |

The project uses the NIST AI RMF as a risk-management reference. It does not claim complete implementation of the framework.

## 6. ISO/IEC 42001 Mapping

ISO/IEC 42001 provides requirements for an organisational AI management system.

The following clauses are used as reference points for the prototype's documentation and engineering practices.

| Reference | Subject | Project evidence | Status |
|---|---|---|---|
| Clause 6 | Planning and addressing AI-related risks | Risk register and identified mitigation measures | Partially implemented |
| Clause 8 | Operational planning and control | Defined policy evaluation, execution and approval workflows | Partially implemented |
| Clause 9 | Performance evaluation | Automated tests and audit-chain verification | Partially implemented |
| Clause 10 | Continual improvement | Documented limitations and planned improvements | Partially implemented |

**Applicability note:** ISO/IEC 42001 specifies requirements for an organisational AI management system. This software prototype is not an implemented organisational management system and has not been certified against the standard.

## 7. Technical Security References

| Reference | Security concern | Project control | Evidence | Status |
|---|---|---|---|---|
| OWASP LLM Top 10 – Prompt Injection | Manipulation of AI-agent instructions | Future adversarial testing; deterministic gateway provides an initial control boundary | `src/gateway.py`, planned agent security tests | Planned |
| OWASP LLM Top 10 – Excessive Agency | AI systems performing unauthorized actions | Central policy evaluation and controlled tool execution | `src/policies.py`, `src/gateway.py`, `tests/test_tool_access.py` | Partially implemented |
| MITRE ATLAS | Adversarial threats against AI systems | Future agent-specific threat modelling and adversarial testing | `docs/risk_register.md` | Planned |

These are technical security references, not legislation or certification requirements.

## 8. Evidence Register

The following project files provide implementation and testing evidence.

| Evidence ID | Evidence item | Location |
|---|---|---|
| E01 | System description | `docs/ai_system_description.md` |
| E02 | System architecture | `docs/architecture.md` |
| E03 | Risk register | `docs/risk_register.md` |
| E04 | Policy enforcement | `src/policies.py` |
| E05 | Central execution gateway | `src/gateway.py` |
| E06 | Banking operations and persistence | `src/tools.py` |
| E07 | Human approval workflow | `src/approvals.py` |
| E08 | Audit logging and integrity verification | `src/audit.py` |
| E09 | Gateway access controls | `src/access.py` |
| E10 | Automated test suite | `tests/` |

Latest recorded test result: **59 passed**.

## 9. Identified Control Gaps

The following areas require further development before stronger assurance claims can be made.

| Gap ID | Identified gap | Recommended improvement |
|---|---|---|
| G01 | No autonomous LLM-based agent | Integrate an agent and test its proposed actions |
| G02 | No prompt-injection testing | Create adversarial test scenarios |
| G03 | Application-level authorization only | Introduce a stronger trusted execution boundary |
| G04 | No externally protected audit checkpoints | Add independent audit integrity verification |
| G05 | No enterprise identity management | Introduce authenticated identities and managed permissions |
| G06 | Limited evaluation metrics | Add structured security and governance evaluation |
| G07 | No production privacy management controls | Assess encryption, retention and data-subject rights requirements |

## 10. Assurance Conclusion

The current prototype demonstrates several practical technical governance controls:

- Deterministic authorization.
- Centralized execution.
- Human approval and separation of duties.
- Input and transaction validation.
- Persistent audit logging.
- Tamper-evident audit-chain verification.
- Automated testing of governance behaviour.

The traceability matrix identifies where these controls support selected regulatory and framework expectations and where further implementation is required.

The project does not establish legal compliance, ISO certification, production readiness or complete AI system assurance.

Future development will focus on closing identified gaps and producing additional evidence through adversarial testing, control validation and documented assurance results.