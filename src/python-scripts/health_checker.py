#!/usr/bin/env python3
import argparse
import json
import os
import sys
import time

# Import utilities
try:
    from orb_utils import logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import logger

try:
    import requests
except ImportError as e:
    print(f"Failed to import requests: {e}")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Perform application health check")
    parser.add_argument("--endpoint-url", required=False, help="Health check endpoint URL")
    parser.add_argument(
        "--timeout-seconds", type=int, default=30, help="Request timeout in seconds"
    )
    parser.add_argument("--retry-attempts", type=int, default=5, help="Number of retry attempts")
    parser.add_argument(
        "--retry-delay-seconds", type=int, default=10, help="Delay between retries in seconds"
    )
    parser.add_argument(
        "--expected-status-code", type=int, default=200, help="Expected HTTP status code"
    )
    parser.add_argument(
        "--check-dependencies", action="store_true", default=True, help="Check dependency health"
    )

    args = parser.parse_args()

    # Get parameters from args or environment (args take precedence)
    endpoint = args.endpoint_url or os.getenv("ENDPOINT_URL")
    timeout = args.timeout_seconds or int(os.getenv("TIMEOUT_SECONDS", "30"))
    max_attempts = args.retry_attempts or int(os.getenv("RETRY_ATTEMPTS", "5"))
    delay = args.retry_delay_seconds or int(os.getenv("RETRY_DELAY_SECONDS", "10"))
    expected_code = args.expected_status_code or int(os.getenv("EXPECTED_STATUS_CODE", "200"))
    check_deps = (
        args.check_dependencies or os.getenv("CHECK_DEPENDENCIES", "true").lower() == "true"
    )

    if not endpoint:
        logger.error("ENDPOINT_URL is required")
        return 1

    logger.info(f"Performing health check on {endpoint}")

    for attempt in range(max_attempts):
        try:
            logger.info(f"Health check attempt {attempt + 1}/{max_attempts}...")

            response = requests.get(endpoint, timeout=timeout)

            if response.status_code == expected_code:
                logger.info(f"Health check passed (HTTP {response.status_code})")

                # Parse response for dependency checks
                if check_deps:
                    try:
                        data = response.json()
                        if "dependencies" in data:
                            logger.info("🔍 Checking dependency health...")
                            for dep_name, dep_status in data["dependencies"].items():
                                status = (
                                    dep_status.get("status", dep_status)
                                    if isinstance(dep_status, dict)
                                    else dep_status
                                )
                                logger.info(f"  {dep_name}: {status}")
                    except (json.JSONDecodeError, KeyError):
                        logger.info("No dependency information in health response")

                return 0
            else:
                logger.warning(f"Health check failed (HTTP {response.status_code})")
                if response.text:
                    logger.warning(f"Response: {response.text[:200]}")

        except requests.exceptions.RequestException as e:
            logger.warning(f"Health check failed: {e}")

        if attempt < max_attempts - 1:
            logger.info(f"Waiting {delay}s before retry...")
            time.sleep(delay)

    logger.error(f"Health check failed after {max_attempts} attempts")
    return 1


if __name__ == "__main__":
    sys.exit(main())
