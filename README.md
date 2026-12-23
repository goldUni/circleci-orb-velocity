# Velocity CircleCI Orb

> Self-hosted CircleCI Orb for standardized CI/CD workflows with multi-cloud deployment

[![CircleCI](https://img.shields.io/badge/CircleCI-Orb-blue?logo=circleci)](https://circleci.com/developer/orbs)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

A production-ready, customizable CircleCI Orb that provides **standardized CI/CD workflows** for building, testing, securing, and deploying applications across multiple cloud providers. Rather than relying on a third-party public orb, this repository is structured using the **CircleCI Orb Development Kit** so you can fork it, audit the scripts, and publish it directly into your own private CircleCI organization namespace.

---

## What is this project?

This orb provides a **complete CI/CD toolkit** that you can use as a starting point for your own organization's deployment pipelines. It's based on real-world production experience and implements industry best practices for:

- **Speed** -- Parallel testing, intelligent caching, optimized builds
- **Security** -- SAST scanning, dependency audits, secrets detection, OIDC authentication
- **Multi-Cloud** -- Deploy to AWS, GCP, Azure, and Kubernetes from a single orb
- **Automation** -- Framework auto-detection, semantic versioning, automated releases
- **Flexibility** -- Fork it, customize it, publish it to your own namespace

---

## Why Self-Host This Orb?

**Traditional approach:**

- Depend on third-party public orbs you don't control
- Updates can break your pipelines without warning
- Limited customization options
- Security review of external code is difficult

**Self-hosted approach (this project):**

- Full control over source code and versioning
- Customize shell scripts, executors, and parameters to match your infrastructure
- Security and compliance teams can audit every line
- Zero external dependencies -- you own the update schedule

---

## Key Features

### Build and Test

- **Framework Auto-Detection** -- Automatically detects Node.js, Python, Go, Java, .NET
- **Parallel Testing** -- Intelligent test splitting with historical timing data
- **Dependency Caching** -- Smart caching across builds for faster pipelines
- **Matrix Testing** -- Test across multiple framework versions simultaneously

### Security

- **SAST Scanning** -- Static application security testing
- **Dependency Audit** -- Vulnerability scanning for all dependencies
- **Secrets Detection** -- Scan for leaked credentials and API keys
- **Compliance Scanning** -- Policy and compliance checks
- **OIDC Authentication** -- Keyless AWS authentication (no long-lived credentials)

### Deployment

- **AWS** -- ECS, Lambda, EKS, S3, Elastic Beanstalk
- **Google Cloud Platform** -- GKE, Cloud Run, App Engine
- **Microsoft Azure** -- AKS, App Service, Container Instances
- **Kubernetes** -- Any Kubernetes cluster
- **Docker/ECR** -- Build, push, and manage images with ECR lifecycle policies
- **Rollback** -- Automatic rollback on deployment failure

### Monitoring and Notifications

- **Health Checks** -- Post-deployment health monitoring
- **Performance Benchmarks** -- Automated performance testing
- **Slack / Teams / Email / Webhooks** -- Multi-channel notifications

---

## Architecture Overview

The orb is organized into four component types, each serving a specific role:

```
JOBS                              COMMANDS
(Complete workflow steps)         (Reusable building blocks)
- application_build               - build_application
- parallel_testing                 - run_parallel_tests
- security_comprehensive           - security_scanning
- docker_image                     - docker_operations
- aws_deployment                   - deploy_to_cloud
  ...20 jobs total                   ...22 commands total
        |                                 |
        v                                 v
EXECUTORS                         SCRIPTS
(Runtime environments)            (Shell + Python logic)
- default                         - src/scripts/commands/
- aws_executor                    - src/scripts/jobs/
- gcp_executor                    - src/python-scripts/
  ...24 executors total
```

**Jobs** orchestrate full workflows. **Commands** are reusable steps you can compose into custom jobs. **Executors** define the runtime environment. **Scripts** contain the underlying logic.

---

## Project Structure

```
circleci-orb-velocity/
├── src/
│   ├── @orb.yml                # Orb metadata and description
│   ├── commands/               # 22 reusable command definitions
│   ├── jobs/                   # 20+ job definitions
│   ├── executors/              # 24 pre-configured environments
│   ├── scripts/
│   │   ├── commands/           # Shell scripts for commands
│   │   └── jobs/               # Shell scripts for jobs
│   ├── python-scripts/         # Python utilities (deployers, scanners, etc.)
│   └── examples/               # Usage examples for orb registry
│
├── examples/                   # Complete workflow example configs
│   ├── complete-workflow-with-enhanced-ecr.yml
│   ├── launch-ready-workflow.yml
│   ├── docker-image-job-only-workflow.yml
│   └── oidc-authentication-example.yml
│
├── .circleci/
│   ├── config.yml              # CI pipeline for the orb itself
│   └── scripts/                # Versioning and GitHub App token scripts
│
├── tools/                      # Doc generation and validation scripts
├── Makefile                    # Build, validate, and publish shortcuts
├── VERSION                     # Current semantic version
├── CONTRIBUTING.md             # Contribution guidelines
├── CHANGELOG.md                # Release history
├── SECURITY.md                 # Security policy
├── CODE_OF_CONDUCT.md          # Community standards
├── LICENSE                     # MIT License
└── README.md                   # This file
```

---

## Quick Start

### Prerequisites

- [CircleCI CLI](https://circleci.com/docs/local-cli/) >= 0.1.0 ([Install](https://circleci.com/docs/local-cli/#installation))
- A [CircleCI Personal API Token](https://app.circleci.com/settings/user/tokens)
- Admin permissions in your CircleCI organization (first-time setup only)

### Step 1: Fork and Clone

```bash
git clone https://github.com/<your-org>/circleci-orb-velocity.git
cd circleci-orb-velocity
```

### Step 2: Create Your Namespace and Orb (First Time Only)

```bash
# Create your namespace
circleci namespace create <your-namespace> github <your-org>

# Create the private orb
circleci orb create <your-namespace>/velocity --private
```

### Step 3: Build and Publish

```bash
# Pack and validate
make build

# Publish dev version for testing
export CIRCLE_API_TOKEN=your_token
make publish-dev

# Or publish production version
make publish-prod
```

### Step 4: Use in Your Projects

```yaml
version: 2.1

orbs:
  velocity: <your-namespace>/velocity@1.0.0

workflows:
  build-and-deploy:
    jobs:
      - velocity/setup_orb_environment:
          name: setup
      - velocity/dependency_install:
          framework: node
          requires: [setup]
      - velocity/application_build:
          framework: node
          requires: [dependency-install]
      - velocity/parallel_testing:
          test_parallelism: 4
          requires: [application-build]
      - velocity/security_comprehensive:
          enable_sast: true
          requires: [application-build]
      - velocity/docker_image:
          image_name: my-app
          enable_ecr: true
          requires: [parallel-testing, security-scan]
      - velocity/aws_deployment:
          service_type: ecs
          requires: [docker-build]
```

For more examples, see the [`examples/`](examples/) directory.

---

## Use as an Inline Orb (No Publishing Required)

If you prefer not to publish to the CircleCI registry, you can embed the orb directly:

1. Pack the orb: `circleci orb pack src > orb.yml`
2. Paste the contents into your `.circleci/config.yml` under an `orbs:` key

```yaml
version: 2.1

orbs:
  velocity:
    # Paste the contents of orb.yml here

workflows:
  main:
    jobs:
      - velocity/application_build
```

---

## What's Included

### Jobs (20+)

| Job | Description |
|-----|-------------|
| `setup_orb_environment` | Install Velocore CLI and configure the environment |
| `dependency_install` | Install and cache project dependencies |
| `application_build` | Build application with framework auto-detection |
| `parallel_testing` | Run tests in parallel with intelligent splitting |
| `security_comprehensive` | SAST, dependency scanning, and secrets detection |
| `docker_image` | Build, push, and manage Docker images (ECR supported) |
| `aws_deployment` | Deploy to AWS (ECS, Lambda, EKS, S3, Elastic Beanstalk) |
| `gcp_deployment` | Deploy to Google Cloud Platform |
| `azure_deployment` | Deploy to Microsoft Azure |
| `kubernetes_deployment` | Deploy to Kubernetes clusters |
| `multi_cloud_deployment` | Deploy across multiple cloud providers |
| `dependency_audit` | Audit dependencies for vulnerabilities |
| `compliance_scan` | Run compliance and policy checks |
| `secrets_detection` | Scan for leaked secrets and credentials |
| `benchmark_performance` | Run performance benchmarks |
| `load_testing` | Execute load and stress tests |
| `integration_testing` | Run integration test suites |
| `matrix_testing` | Test across multiple framework versions |
| `health_monitoring` | Monitor application health post-deploy |
| `deploy_only` | Deploy pre-built artifacts |

### Commands (22)

| Command | Description |
|---------|-------------|
| `setup_orb_environment` | Install Velocore CLI and Python dependencies |
| `install_dependencies` | Install project dependencies with caching |
| `build_application` | Build the application |
| `run_tests` | Run test suite |
| `run_parallel_tests` | Run tests in parallel |
| `split_tests` | Split tests for parallel execution |
| `security_scanning` | Run security scans |
| `docker_operations` | Build, push, tag Docker images |
| `deploy_to_cloud` | Deploy to cloud providers |
| `framework_detection` | Auto-detect project framework |
| `health_check` | Run health checks on deployed services |
| `assume_role_with_oidc` | AWS OIDC authentication |
| `send_slack_notification` | Send Slack notifications |
| `send_teams_notification` | Send Microsoft Teams notifications |
| `send_email_notification` | Send email notifications |
| `send_webhook_notification` | Send generic webhook notifications |
| `performance_monitoring` | Collect performance metrics |
| `setup_monitoring` | Configure application monitoring |
| `rollback_deployment` | Rollback a failed deployment |
| `validate_cloud_deployment` | Validate a deployment is healthy |
| `validate_dependencies` | Validate dependency integrity |

### Executors (24)

Pre-configured environments for every use case:

| Executor | Use Case |
|----------|----------|
| `default` | General-purpose CI tasks |
| `aws_executor` | AWS deployments and ECR |
| `gcp_executor` | Google Cloud deployments |
| `azure_executor` | Azure deployments |
| `kubernetes_executor` | Kubernetes deployments |
| `deploy_executor` | General deployment tasks |
| `database_executor` | Database operations and testing |
| `load_test_executor` | Load and performance testing |
| `multi_cloud_executor` | Multi-cloud workflows |
| `node_executor` | Node.js applications |
| `python_executor` | Python applications |
| `go_executor` | Go applications |
| `java_executor` | Java applications |
| `dotnet_executor` | .NET applications |
| `machine_executor` | Full VM with Docker support |
| And 9 more specialized executors... | |

### Supported Frameworks

The orb auto-detects and supports:

- **Node.js** -- npm, yarn, pnpm
- **Python** -- pip, poetry, pipenv
- **Go** -- go modules
- **Java** -- Maven, Gradle
- **.NET** -- dotnet CLI

---

## Use Cases

This orb is designed for:

- **Startups** -- Get production-grade CI/CD without building from scratch
- **Platform Teams** -- Standardize pipelines across all projects in your org
- **Enterprises** -- Self-host for security compliance and full auditability
- **Multi-Cloud Teams** -- Deploy to AWS, GCP, and Azure from one orb
- **Learning** -- Study real-world CircleCI orb patterns and best practices
- **Interviews** -- Demonstrate CI/CD and DevOps expertise in your portfolio

---

## Examples

See the [`examples/`](examples/) directory for complete workflow configs:

- **[Complete ECR Workflow](examples/complete-workflow-with-enhanced-ecr.yml)** -- Full CI/CD with Docker, ECR, and AWS deployment
- **[Launch-Ready Workflow](examples/launch-ready-workflow.yml)** -- Production-ready pipeline with staging and approval gates
- **[Docker Image Job](examples/docker-image-job-only-workflow.yml)** -- Docker build and multi-account ECR push
- **[OIDC Authentication](examples/oidc-authentication-example.yml)** -- AWS OIDC-based authentication (no long-lived credentials)

---

## Development

### Local Commands

```bash
make build           # Pack and validate the orb
make publish-dev     # Publish as dev:latest
make publish-prod    # Auto-bump version and publish production
make validate        # Run validation checks
make clean           # Clean build artifacts
make version-info    # Show current version and detected bump type
```

### CI/CD Pipeline

The orb uses its own CircleCI pipeline for continuous delivery:

```
lint --> build --> test --> publish-dev --> integration-test --> [approval] --> publish-prod
```

| Stage | What it does |
|-------|-------------|
| **lint** | YAML lint, shellcheck, structure validation |
| **build** | Pack orb, validate with CircleCI API, size check |
| **test** | Verify orb contains expected components, validate examples, security scan |
| **publish-dev** | Publish as `dev:latest` to orb registry |
| **integration-test** | Resolve example configs against published dev orb via `circleci config process` |
| **approval** | Manual gate before production publish (main branch only) |
| **publish-prod** | Bump version, publish to registry, tag release, create GitHub Release |

### Semantic Versioning

Version bumps are automatic based on [Conventional Commits](https://conventionalcommits.org/):

| Commit prefix | Version bump | Example |
|---------------|-------------|---------|
| `fix:`, `chore:`, `docs:` | Patch | 1.0.1 --> 1.0.2 |
| `feat:`, `feature:` | Minor | 1.0.1 --> 1.1.0 |
| `feat!:`, `breaking change` | Major | 1.0.1 --> 2.0.0 |

---

## Contributing

Contributions are welcome. Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

Areas we'd love help with:

- Additional deployment targets (Vercel, Netlify, Fly.io)
- More framework support (Rust, Ruby, PHP)
- Improved test coverage and integration tests
- Documentation and example workflows
- Bug fixes and optimizations

---

## Security

This project implements security best practices, but **you are responsible** for:

- Reviewing orb source code before publishing to your namespace
- Using CircleCI contexts for secrets (never hardcode credentials)
- Keeping dependencies and Docker images updated
- Enabling OIDC authentication where possible

**Never commit** credentials, secrets, or API keys to version control.

See [SECURITY.md](SECURITY.md) for vulnerability reporting.

---

## License

This project is licensed under the MIT License -- see [LICENSE](LICENSE) for details.

---

## Acknowledgments

This orb is built on:

- **[CircleCI Orb Development Kit](https://circleci.com/docs/orb-development-kit/)** -- Orb structure and tooling
- **[Conventional Commits](https://conventionalcommits.org/)** -- Automated semantic versioning
- **Real Production Experience** -- Battle-tested patterns and solutions
- **Community Feedback** -- Incorporating lessons from the field

---

## Support and Contact

- **Issues**: [GitHub Issues](https://github.com/<your-org>/circleci-orb-velocity/issues)
- **Discussions**: [GitHub Discussions](https://github.com/<your-org>/circleci-orb-velocity/discussions)
- **Security**: Please report security issues privately via [SECURITY.md](SECURITY.md)

If you find this project helpful, please consider giving it a star. It helps others discover the project and motivates continued development.
