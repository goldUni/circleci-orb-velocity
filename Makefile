.PHONY: help validate test build publish-dev publish-prod clean version-info version-bump version-dev

help:
	@echo "Velocity Orb - Automated Semantic Versioning"
	@echo ""
	@echo "Available targets:"
	@echo ""
	@echo "Development:"
	@echo "  validate            - Run all validation checks"
	@echo "  test               - Run all tests"
	@echo "  build              - Build the orb"
	@echo "  clean              - Clean build artifacts"
	@echo ""
	@echo "Publishing:"
	@echo "  publish-dev        - Publish development version (branch-based)"
	@echo "  publish-dev-latest - Publish as dev:latest"
	@echo "  publish-prod       - Publish production version (semantic)"
	@echo ""
	@echo "Versioning:"
	@echo "  version-info       - Show current version and analysis"
	@echo "  version-bump       - Bump version based on commits (auto-detect)"
	@echo "  version-bump-major - Bump major version (breaking changes)"
	@echo "  version-bump-minor - Bump minor version (new features)"
	@echo "  version-bump-patch - Bump patch version (bug fixes)"
	@echo "  version-dev        - Generate development version"
	@echo "  version-analyze    - Analyze commits for version bump type"
	@echo ""
	@echo "Documentation:"
	@echo "  docs               - Generate documentation"
	@echo ""
	@echo "Validation:"
	@echo "  validate-all       - Run complete validation suite"

validate:
	@chmod +x ./tools/validate-all.sh
	@./tools/validate-all.sh

test:
	@chmod +x ./tools/run-tests.sh
	@./tools/run-tests.sh

build:
	@echo "Building orb..."
	@mkdir -p dist
	@echo "Packing orb..."
	@circleci orb pack src > dist/orb.yml
	@echo "Validating orb..."
	@if [ -n "$$CIRCLE_API_TOKEN" ]; then \
		circleci orb validate dist/orb.yml --token $$CIRCLE_API_TOKEN; \
	else \
		echo "WARNING: Skipping validation - CIRCLE_API_TOKEN not set"; \
		echo "To validate, set: export CIRCLE_API_TOKEN=your_token"; \
		echo "Get your token from: https://app.circleci.com/settings/user/tokens"; \
	fi
# 	@VERSION=$$(node .circleci/scripts/semantic-version.js current); \
# 	cp dist/orb.yml "dist/orb-$$VERSION.yml"
	@echo "✓ Orb built successfully"

publish-dev: build
	@echo "Publishing development version..."
	@if [ -z "$$CIRCLE_API_TOKEN" ]; then \
		echo "ERROR: CIRCLE_API_TOKEN environment variable is required"; \
		echo "Set it with: export CIRCLE_API_TOKEN=your_circleci_api_token"; \
		echo "Get your token from: https://app.circleci.com/settings/user/tokens"; \
		exit 1; \
	fi
	@echo "Publishing development version with patch increment..."; \
	echo "Note: VERSION file will NOT be updated for development releases"; \
	circleci orb publish dist/orb.yml your-org/velocity@dev:latest --token $$CIRCLE_API_TOKEN; \
	circleci orb publish promote your-org/velocity@dev:latest patch --token $$CIRCLE_API_TOKEN; \
	echo "✓ Published your-org/velocity@dev:latest (development)"

publish-dev-latest: build
	@echo "Publishing development version as dev:latest..."
	@if [ -z "$$CIRCLE_API_TOKEN" ]; then \
		echo "ERROR: CIRCLE_API_TOKEN environment variable is required"; \
		echo "Set it with: export CIRCLE_API_TOKEN=your_token"; \
		exit 1; \
	fi
	@echo "Ensuring namespace and orb exist..."
# 	@circleci namespace create velocity --org-id 13c12794-7859-4618-be6c-104a4d846243 --token $$CIRCLE_API_TOKEN || echo "Namespace already exists"
# 	@circleci orb create your-org/velocity --private --token $$CIRCLE_API_TOKEN || echo "Orb already exists"
	@echo "Publishing your-org/velocity@dev:latest"
	@circleci orb publish promote dist/orb.yml your-org/velocity@dev:latest patch --token $$CIRCLE_API_TOKEN
	@echo "✓ Published your-org/velocity@dev:latest"

publish-prod: build
	@echo "Publishing production version..."
	@if [ -z "$$CIRCLE_API_TOKEN" ]; then \
		echo "ERROR: CIRCLE_API_TOKEN environment variable is required"; \
		echo "Set it with: export CIRCLE_API_TOKEN=your_token"; \
		exit 1; \
	fi
	@echo "Analyzing commits for version bump..."
	@BUMP_TYPE=$$(node .circleci/scripts/semantic-version.js analyze); \
	echo "Detected bump type: $$BUMP_TYPE"; \
	NEW_VERSION=$$(node .circleci/scripts/semantic-version.js bump); \
	echo "New version: $$NEW_VERSION"; \
	echo "Publishing your-org/velocity@$$NEW_VERSION"; \
	circleci orb publish promote dist/orb.yml your-org/velocity@$$NEW_VERSION --token $$CIRCLE_API_TOKEN; \
	echo "Creating git tag v$$NEW_VERSION"; \
	git tag -a "v$$NEW_VERSION" -m "Release version $$NEW_VERSION ($$BUMP_TYPE)"; \
	git push origin "v$$NEW_VERSION"; \
	echo "✓ Published your-org/velocity@$$NEW_VERSION"

clean:
	@rm -rf dist/ build-artifacts/ htmlcov/ .coverage
	@find . -type d -name "__pycache__" -exec rm -rf {} +
	@find . -type f -name "*.pyc" -delete
	@echo "✓ Cleaned build artifacts"

# Development helpers
format:
	@black src/python-scripts/
	@echo "✓ Python code formatted"

lint:
	@yamllint src/
	@pylint src/python-scripts/*.py
	@echo "✓ Linting completed"

# Testing helpers
test-unit:
	@cd tests/python && pytest -v

test-integration:
	@cd tests/integration && pytest -v

test-e2e:
	@cd tests/end-to-end && ./validate-e2e.py

# Version management (Automated Semantic Versioning)
version-info:
	@echo "Version Information:"
	@echo ""
	@CURRENT=$$(node .circleci/scripts/semantic-version.js current); \
	BUMP_TYPE=$$(node .circleci/scripts/semantic-version.js analyze); \
	DEV_VERSION=$$(node .circleci/scripts/semantic-version.js dev); \
	echo "Current version: $$CURRENT"; \
	echo "Detected bump type: $$BUMP_TYPE"; \
	echo "Development version: $$DEV_VERSION"; \
	echo "Next version would be: $$(node .circleci/scripts/semantic-version.js bump)"

version-analyze:
	@echo "Analyzing commits for version bump type..."
	@BUMP_TYPE=$$(node .circleci/scripts/semantic-version.js analyze); \
	echo "Detected bump type: $$BUMP_TYPE"

version-bump:
	@echo "Auto-bumping version based on commits..."
	@OLD_VERSION=$$(node .circleci/scripts/semantic-version.js current); \
	BUMP_TYPE=$$(node .circleci/scripts/semantic-version.js analyze); \
	NEW_VERSION=$$(node .circleci/scripts/semantic-version.js bump); \
	echo "Bump type: $$BUMP_TYPE"; \
	echo "$$OLD_VERSION → $$NEW_VERSION"; \
	echo "✓ Version updated to $$NEW_VERSION"

version-bump-major:
	@echo "Bumping major version..."
	@OLD_VERSION=$$(node .circleci/scripts/semantic-version.js current); \
	NEW_VERSION=$$(node .circleci/scripts/semantic-version.js bump major); \
	echo "Major version bump"; \
	echo "$$OLD_VERSION → $$NEW_VERSION"; \
	echo "✓ Version updated to $$NEW_VERSION"

version-bump-minor:
	@echo "Bumping minor version..."
	@OLD_VERSION=$$(node .circleci/scripts/semantic-version.js current); \
	NEW_VERSION=$$(node .circleci/scripts/semantic-version.js bump minor); \
	echo "Minor version bump"; \
	echo "$$OLD_VERSION → $$NEW_VERSION"; \
	echo "✓ Version updated to $$NEW_VERSION"

version-bump-patch:
	@echo "Bumping patch version..."
	@OLD_VERSION=$$(node .circleci/scripts/semantic-version.js current); \
	NEW_VERSION=$$(node .circleci/scripts/semantic-version.js bump patch); \
	echo "Patch version bump"; \
	echo "$$OLD_VERSION → $$NEW_VERSION"; \
	echo "✓ Version updated to $$NEW_VERSION"

version-dev:
	@echo "Development version uses current semantic version..."
	@CURRENT_VERSION=$$(node .circleci/scripts/semantic-version.js current); \
	echo "Development version: $$CURRENT_VERSION"; \
	echo "Note: VERSION file is NOT incremented for development releases"

# Documentation
docs:
	@python3 tools/generate-docs.py
	@echo "✓ Documentation generated"

# Validation helpers
validate-yaml:
	@find src -name "*.yml" -o -name "*.yaml" | xargs yamllint

validate-python:
	@black --check src/python-scripts/
	@pylint src/python-scripts/*.py

validate-structure:
	@circleci orb validate src/@orb.yml

validate-embeddings:
	@python3 tools/validate_embeddings.py

# Performance analysis
analyze-performance:
	@python3 tools/analyze-orb-performance.py

# Security scanning
security-scan:
	@bandit -r src/python-scripts/
	@safety check

# Nightly tasks
test-matrix:
	@python3 tools/run-matrix-tests.py

test-load:
	@python3 tools/run-load-tests.py

validate-all: validate test security-scan
	@echo "✓ All validations completed"


# # Enhanced Approach 1 Development Workflow

# .PHONY: setup test-python embed-scripts build validate clean

# # Setup development environment
# setup:
# 	pip3 install -r requirements-dev.txt
# 	pip3 install -e .

# # Test Python scripts individually
# test-python:
# 	cd tests/python && python -m pytest -v

# # Test individual script
# test-framework-detector:
# 	cd src/python-scripts && python framework_detector.py

# test-security-scanner:
# 	cd src/python-scripts && python security_scanner.py

# test-docker-builder:
# 	cd src/python-scripts && python docker_builder.py

# # Embed Python scripts into YAML files
# embed-scripts:
# 	python3 tools/embed_scripts.py

# # Build orb with embedded scriptss
# build: embed-scripts
# 	circleci orb pack src/ > dist/orb.yml

# # Validate orb
# validate: build
# 	circleci orb validate dist/orb.yml

# # Clean development artifacts
# clean:
# 	rm -rf dist/
# 	find . -name "*.pyc" -delete
# 	find . -name "__pycache__" -delete

# # Full development workflow
# dev-workflow: test-python embed-scripts build validate
# 	@echo "Development workflow complete"

# # Quick test of specific command
# test-command-%:
# 	@echo "Testing $* command..."
# 	cd tests/integration && python test_$*_command.py