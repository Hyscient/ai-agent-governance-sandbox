# Security Policy

## Project Status

The Governed AI Agent Sandbox is a working research and demonstration prototype operating in a synthetic banking environment.

It is not designed or approved for production banking, payment processing, or handling real customer information.

## Supported Versions

Security fixes and updates are applied to the current development version.

Older versions may not receive security updates.

## Security Boundaries

The project implements application-level governance and security controls, including:

- Deterministic authorization policies.
- Gateway-controlled banking tool execution.
- Human approval for eligible sensitive actions.
- Input and tool-argument validation.
- Request-level financial execution idempotency.
- Transactional cumulative refund amount limits.
- Audit hash-chain integrity verification.
- HMAC-signed audit checkpoints.
- Reconciliation of execution, approval and audit evidence.

These controls are intended for demonstration and evaluation. They do not establish production-grade security.

Known limitations include:

- Simulated user identities and application-level authorization.
- No independent enterprise identity provider.
- No production-grade service-to-service authentication.
- Audit records are not automatically anchored in immutable external storage.
- HMAC signing uses a shared secret.
- Separate SQLite databases do not provide distributed atomic transactions.
- General transaction-frequency and velocity monitoring is not implemented.
- The system has not undergone independent penetration testing.

Further details are documented in the project's AI System Description, architecture documentation and risk register.

## Reporting a Vulnerability

If you identify a potential security vulnerability, please avoid publishing sensitive exploit details or credentials in a public issue.

Report the finding privately to the project maintainer through an appropriate private contact channel.

A useful report should include:

- A concise description of the suspected vulnerability.
- The affected component or file.
- Steps to reproduce the issue, where safe.
- Expected and observed behaviour.
- Potential security impact.
- Any suggested remediation.

Please allow reasonable time for investigation and remediation before publicly disclosing an unresolved vulnerability.

## Responsible Use

This project is intended for educational, research and security evaluation purposes.

Do not use it to:

- Access systems or accounts without authorization.
- Test against real banking infrastructure.
- Submit real customer credentials or financial information.
- Attempt to exploit third-party services.
- Present the prototype as a certified or production-ready banking security solution.

## Secret Management

- Never commit API keys, passwords, signing keys or other secrets.
- Store local credentials in environment configuration.
- Keep `.env` excluded from version control.
- Use separate, strong secrets for audit checkpoint signing.
- Do not publish audit signing keys or private operational data.
- Rotate credentials if they are accidentally exposed.