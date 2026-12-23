#!/bin/bash
set -eo pipefail

# Save dependencies cache using advanced Python dependency manager

echo "Saving dependencies cache..."

echo "Calling dependency manager Python script..."

MAX_CACHE_AGE="<< parameters.max-cache-age-days >>"
EXTRA_ARGS=""
if [ -n "${MAX_CACHE_AGE}" ]; then
    EXTRA_ARGS="--max-cache-age-days ${MAX_CACHE_AGE}"
fi

# Call the Python script (extracted by setup_orb_environment)
python3 "${CIRCLE_WORKING_DIRECTORY}/src/python-scripts/dependency_manager.py" \
    --action save_cache \
    --framework "<< parameters.framework >>" \
    --cache-version "<< parameters.cache-version >>" \
    ${EXTRA_ARGS}

echo "Dependencies cache save completed successfully"
