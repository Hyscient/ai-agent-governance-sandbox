# Executive Risk Memo

**Subject:** Governance and Risk Assessment of the Governed AI Agent Sandbox

**Prepared for:** AI Risk Committee / Model Risk Committee

**Assessment type:** Prototype-level technical governance review

**System status:** Working prototype

## 1. Executive Summary

The Governed AI Agent Sandbox is a simulated banking environment developed to demonstrate how AI-agent actions can be controlled through deterministic authorization, human approval and auditable execution.

The prototype addresses a key governance concern: AI systems should not independently execute sensitive operations without appropriate authorization and oversight.

A centralized execution gateway coordinates policy evaluation, approval workflows and banking operations. Sensitive transactions require administrator approval, while prohibited or unauthorized actions are denied.

The current implementation has passed **59 automated tests**, covering core banking operations, authorization controls, approval workflows, transaction integrity and audit verification.

The prototype demonstrates promising application-level governance controls but is not suitable for production banking deployment.

## 2. Key Risks Identified

| Risk | Potential consequence | Current treatment |
|---|---|---|
| Unauthorized account access | Exposure of account information | Ownership validation and access restrictions |
| Unauthorized transactions | Improper movement or creation of funds | Deterministic policy enforcement and human approval |
| Approval bypass | Sensitive actions executed without review | Central execution gateway and tool-access restrictions |
| Duplicate execution | Repeated financial operations | Single-use approval workflow |
| Transaction inconsistency | Incorrect account balances | Atomic SQLite transactions and rollback |
| Audit manipulation | Loss of reliable accountability evidence | SHA-256 hash-chain verification |
| AI-agent manipulation | Unauthorized actions proposed through adversarial instructions | Agent-specific adversarial testing remains outstanding |

## 3. Implemented Safeguards

The prototype currently demonstrates:

- Deterministic ALLOW, REVIEW and DENY decisions.
- Account ownership and transaction validation.
- Administrator-only approval.
- Separation between transaction requester and reviewer.
- Prevention of approval reuse.
- Centralized application-level execution control.
- Atomic database updates for fund transfers.
- Persistent approval and audit records.
- Hash-chain verification for audit tamper detection.

These safeguards are supported by automated functional and security tests.

## 4. Outstanding Governance Gaps

The following limitations require attention before any real-world deployment:

1. No autonomous LLM-based agent has been integrated.
2. Prompt-injection and adversarial agent behaviour have not yet been evaluated.
3. Authorization relies on application-level controls rather than a production-grade security boundary.
4. Audit integrity is not independently anchored outside the local database.
5. Enterprise identity management and production access controls are absent.
6. Independent security assessment has not been conducted.

The current hash-chain implementation provides tamper evidence but cannot prevent an attacker with unrestricted database access from rewriting and recomputing the chain.

## 5. Regulatory and Framework Considerations

The project uses selected concepts from:

- EU Artificial Intelligence Act.
- NIST AI Risk Management Framework.
- ISO/IEC 42001.
- OWASP Top 10 for Large Language Model Applications.
- MITRE ATLAS.

The regulatory mapping is intended to guide technical control design and evidence collection.

No conclusion has been made that the simulated banking assistant is automatically a high-risk AI system under the EU AI Act. Legal classification depends on intended purpose and applicable provisions.

The prototype does not establish regulatory compliance or ISO/IEC 42001 certification.

## 6. Recommendations

The following actions are recommended before expanding the system's capabilities:

| Priority | Recommendation | Expected benefit |
|---|---|---|
| High | Integrate an AI agent behind the existing governance gateway | Demonstrate governed agent tool use |
| High | Conduct prompt-injection and privilege-escalation testing | Evaluate resistance to adversarial behaviour |
| High | Strengthen authorization and identity controls | Improve security boundaries |
| Medium | Introduce independent audit integrity checkpoints | Strengthen audit assurance |
| Medium | Expand governance evaluation and reporting | Improve evidence quality |
| Medium | Develop a human-review demonstration interface | Improve operational transparency |

## 7. Committee Decision

**Proposed decision: Approve continued development as a controlled research and demonstration prototype.**

The current implementation provides sufficient evidence to justify further development and testing within a simulated environment.

Approval for production use, connection to real financial infrastructure or processing of real customer data is not recommended.

Any future deployment proposal should be subject to additional security, operational, privacy and regulatory assessment.

## 8. Overall Assessment

The project demonstrates how governance requirements can be translated into practical application-level controls and measurable testing evidence.

Its strongest current capabilities are deterministic authorization, human approval, transaction integrity and tamper-evident audit logging.

Further development should prioritize adversarial AI-agent testing, stronger security boundaries and independent assurance evidence.