# Velocity Orb Versioning Guide

This document explains the automated semantic versioning system used in the Velocity CircleCI Orb project.

## Table of Contents

- [Overview](#overview)
- [Semantic Versioning Strategy](#semantic-versioning-strategy)
- [Commit Message Conventions](#commit-message-conventions)
- [Version Types](#version-types)
- [Release Process](#release-process)
- [Using Different Versions](#using-different-versions)
- [Manual Version Operations](#manual-version-operations)
- [Troubleshooting](#troubleshooting)

## Overview

The Velocity Orb uses **automated semantic versioning** to manage releases. The system:

- 🤖 **Automatically detects** version bump type from commit messages
- 🚀 **Publishes development versions** for feature branches
- 📦 **Creates production releases** with proper semantic versioning
- 🏷️ **Tags releases** automatically with release notes
- 📝 **Updates VERSION file** and commits back to repository

## Semantic Versioning Strategy

We follow [Semantic Versioning 2.0.0](https://semver.org/) with the format `MAJOR.MINOR.PATCH`:

### Version Components

| Component | When to Increment | Example |
|-----------|-------------------|---------|
| **MAJOR** | Breaking changes, incompatible API changes | `1.0.0` → `2.0.0` |
| **MINOR** | New features, backwards-compatible functionality | `1.0.0` → `1.1.0` |
| **PATCH** | Bug fixes, backwards-compatible fixes | `1.0.0` → `1.0.1` |

### Auto-Detection Rules

The system analyzes commit messages since the last tag to determine the version bump:

- **MAJOR**: Contains `breaking change`, `!:`, or `major:`
- **MINOR**: Contains `feat:`, `feature:`, or `minor:`
- **PATCH**: All other commits (default)

## Commit Message Conventions

We use [Conventional Commits](https://www.conventionalcommits.org/) to enable automatic versioning:

### Format
```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Examples

#### Patch Version (Bug Fixes)
```bash
fix: resolve parameter validation error
fix(commands): correct cache key generation
docs: update installation instructions
```

#### Minor Version (New Features)
```bash
feat: add new cloud deployment command
feat(jobs): implement parallel testing support
minor: enhance security scanning capabilities
```

#### Major Version (Breaking Changes)
```bash
feat!: remove deprecated setup-application command
feat: redesign API with breaking changes

BREAKING CHANGE: The setup-application command has been removed.
Use setup-environment instead.
```

```bash
major: completely rewrite orb structure
breaking change: remove support for CircleCI 2.0
```

### Commit Types

| Type | Description | Version Impact |
|------|-------------|----------------|
| `feat` | New feature | MINOR |
| `fix` | Bug fix | PATCH |
| `docs` | Documentation changes | PATCH |
| `style` | Code style changes | PATCH |
| `refactor` | Code refactoring | PATCH |
| `test` | Test additions/changes | PATCH |
| `chore` | Maintenance tasks | PATCH |
| `perf` | Performance improvements | PATCH |
| `ci` | CI/CD changes | PATCH |

## Version Types

### Production Versions

**Format**: `your-org/velocity@1.2.3` or `your-org/velocity@latest`

- ✅ **Stable** and thoroughly tested
- 🏷️ **Tagged** with git tags (`v1.2.3`)
- 📚 **Documented** with release notes
- 🔒 **Immutable** once published

### Development Versions

**Format**: `your-org/velocity@1.2.3-dev.branch-name.a1b2c3d`

- 🚧 **Work in progress** from feature branches
- 🔄 **Automatically generated** for each commit
- ⚠️ **May be unstable** or incomplete
- 🗑️ **Temporary** and may be removed

## Release Process

### Development Releases (Automatic)

1. **Push to feature branch** → Triggers development build
2. **Generate dev version** → `1.2.3-dev.feature-branch.a1b2c3d`
3. **Publish orb** → Available as development version
4. **Test integration** → Validate in development environment

### Production Releases (Automatic)

1. **Merge to main/master** → Triggers production build
2. **Analyze commits** → Determine version bump type
3. **Bump version** → `1.2.3` → `1.3.0` (example)
4. **Create git tag** → `v1.3.0` with release notes
5. **Publish orb** → Available as production version
6. **Update repository** → Commit VERSION file back

### Release Workflow

```mermaid
graph TD
    A[Commit to Feature Branch] --> B[Development Build]
    B --> C[Publish Dev Version]
    C --> D[Manual Testing]
    D --> E[Merge to Main]
    E --> F[Analyze Commits]
    F --> G[Bump Version]
    G --> H[Create Tag]
    H --> I[Publish Production]
    I --> J[Update Repository]
```

## Using Different Versions

### Production Usage (Recommended)

```yaml
# Latest stable version
version: 2.1
orbs:
  velocity: your-org/velocity@latest

# Specific version (recommended for production)
version: 2.1
orbs:
  velocity: your-org/velocity@1.2.3

# Major version constraint
version: 2.1
orbs:
  velocity: your-org/velocity@1
```

### Development Usage

```yaml
# Latest development version
version: 2.1
orbs:
  velocity: your-org/velocity@dev:latest

# Specific development version
version: 2.1
orbs:
  velocity: your-org/velocity@1.2.3-dev.feature-branch.a1b2c3d
```

### Version Selection Guide

| Use Case | Recommended Version | Stability |
|----------|-------------------|-----------|
| **Production** | `@latest` or `@1.2.3` | ✅ Stable |
| **Staging** | `@latest` | ✅ Stable |
| **Development** | `@dev:latest` | ⚠️ Unstable |
| **Feature Testing** | `@1.2.3-dev.branch.commit` | ⚠️ Unstable |

## Manual Version Operations

### Check Current Version

```bash
# View current version
cat VERSION

# Or use the versioning script
node .circleci/scripts/semantic-version.js current
```

### Analyze Commits

```bash
# See what version bump would be applied
node .circleci/scripts/semantic-version.js analyze
```

### Manual Version Bump

```bash
# Bump patch version
node .circleci/scripts/semantic-version.js bump patch

# Bump minor version
node .circleci/scripts/semantic-version.js bump minor

# Bump major version
node .circleci/scripts/semantic-version.js bump major

# Auto-detect bump type
node .circleci/scripts/semantic-version.js bump
```

### Generate Development Version

```bash
# Generate dev version for current branch
node .circleci/scripts/semantic-version.js dev

# Generate dev version for specific branch
node .circleci/scripts/semantic-version.js dev feature-branch abc1234
```

## Troubleshooting

### Common Issues

#### Version Not Bumping

**Problem**: Version stays the same after commits
**Solution**: Check commit message format follows conventions

```bash
# Check what bump type is detected
node .circleci/scripts/semantic-version.js analyze

# Verify commit messages
git log --oneline -5
```

#### Development Version Issues

**Problem**: Development version not found
**Solution**: Ensure development build completed successfully

```bash
# Check if dev version was published
circleci orb list your-org/velocity
```

#### Permission Errors

**Problem**: Cannot publish orb
**Solution**: Verify CircleCI API token is set

```bash
# Check environment variables
echo $CIRCLE_API_TOKEN
```

### Environment Variables

Required environment variables for versioning:

| Variable | Purpose | Required For |
|----------|---------|--------------|
| `CIRCLE_API_TOKEN` | CircleCI API access | Publishing orbs |
| `CIRCLE_BRANCH` | Current branch name | Development versioning |
| `CIRCLE_SHA1` | Commit hash | Development versioning |
| `GITHUB_TOKEN` | GitHub API access | Release creation |

### Version History

View version history:

```bash
# List all tags
git tag -l

# View recent releases
git log --oneline --decorate --graph

# Check orb versions
circleci orb list your-org/velocity
```

## Best Practices

### For Contributors

1. **Use conventional commits** for automatic versioning
2. **Test with development versions** before merging
3. **Write clear commit messages** that explain the change
4. **Use breaking change indicators** when appropriate

### For Users

1. **Pin to specific versions** in production
2. **Use @latest** for non-critical environments
3. **Test with development versions** for early feedback
4. **Monitor releases** for security updates

### For Maintainers

1. **Review version bumps** before merging
2. **Validate automated releases** work correctly
3. **Update documentation** when versioning changes
4. **Monitor orb usage** and version adoption

## Resources

- [Semantic Versioning](https://semver.org/)
- [Conventional Commits](https://www.conventionalcommits.org/)
- [CircleCI Orb Documentation](https://circleci.com/docs/orb-intro/)
- [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github)

---

**Questions?** Open an issue or check the [troubleshooting section](#troubleshooting) above.