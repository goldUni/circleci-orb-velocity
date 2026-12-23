# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in this project, please report it responsibly.

**Do not open a public issue for security vulnerabilities.**

Instead, please send a description of the vulnerability to the maintainers via a [private security advisory](https://github.com/<your-org>/circleci-orb-velocity/security/advisories/new).

Include:

- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

## Response Timeline

- **Acknowledgment**: within 48 hours
- **Initial assessment**: within 1 week
- **Fix and release**: as soon as practical, depending on severity

## Scope

This policy covers the orb source code, shell scripts, and Python utilities in this repository. It does not cover:

- CircleCI platform vulnerabilities (report to [CircleCI](https://circleci.com/security/))
- Third-party Docker images referenced by executors
- Dependencies installed at runtime by orb commands

## Best Practices for Users

- Always pin orb versions (`your-org/velocity@1.0.0`) rather than using `dev:latest` in production
- Review orb source code before publishing to your own namespace
- Use CircleCI contexts for secrets rather than hardcoding them in configs
- Enable OIDC authentication for cloud deployments when possible
