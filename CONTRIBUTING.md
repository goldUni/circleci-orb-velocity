# Contributing

Thanks for your interest in contributing to the Velocity CircleCI Orb.

## Getting Started

1. Fork the repository
2. Clone your fork locally
3. Create a branch for your changes

```bash
git clone https://github.com/<your-username>/circleci-orb-velocity.git
cd circleci-orb-velocity
git checkout -b my-feature
```

## Development Setup

You need:

- [CircleCI CLI](https://circleci.com/docs/local-cli/) installed
- A CircleCI Personal API Token (for orb validation)

```bash
export CIRCLE_API_TOKEN=your_token
make build      # Pack and validate the orb
```

## Project Structure

```
src/
  @orb.yml          # Orb metadata
  commands/         # Reusable step definitions (.yml)
  jobs/             # Job definitions (.yml)
  executors/        # Execution environments (.yml)
  scripts/          # Shell scripts used by commands and jobs
  python-scripts/   # Python utilities used by commands
  examples/         # Usage examples shown in orb registry
```

## Making Changes

### Adding a command

1. Create `src/commands/my_command.yml` with parameters and steps
2. If it needs a shell script, add it to `src/scripts/commands/my_command/`
3. Use `<<include(scripts/commands/my_command/script.sh)>>` to reference it

### Adding a job

1. Create `src/jobs/my_job.yml` with parameters, executor, and steps
2. If it needs scripts, add them to `src/scripts/jobs/my_job/`
3. Reference an existing executor or create a new one in `src/executors/`

### Adding an executor

1. Create `src/executors/my_executor.yml` with a Docker image and resource class

## Testing Your Changes

```bash
make build                    # Pack and validate
make publish-dev              # Publish as dev:latest for testing
```

Then test in a CircleCI config:

```yaml
orbs:
  velocity: <your-namespace>/velocity@dev:latest
```

## Commit Messages

We use [Conventional Commits](https://conventionalcommits.org/) for automatic versioning:

- `fix: description` -- patch bump (1.0.0 --> 1.0.1)
- `feat: description` -- minor bump (1.0.0 --> 1.1.0)
- `feat!: description` or `breaking change: description` -- major bump (1.0.0 --> 2.0.0)
- `chore:`, `docs:`, `refactor:` -- patch bump

## Submitting Changes

1. Push your branch and open a Pull Request
2. Describe what you changed and why
3. The CI pipeline will validate your changes automatically
4. Once approved, your changes will be merged and published

## Reporting Issues

Use the [issue templates](https://github.com/<your-org>/circleci-orb-velocity/issues/new/choose) for bug reports and feature requests.
