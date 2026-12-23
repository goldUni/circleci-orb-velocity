#!/bin/bash
set -e

# Prepare private key — handle raw PEM, escaped newlines, and base64
if echo "$GITHUB_APP_PRIVATE_KEY" | grep -q "BEGIN"; then
    PRIVATE_KEY=$(printf '%b' "$GITHUB_APP_PRIVATE_KEY")
else
    PRIVATE_KEY=$(echo "$GITHUB_APP_PRIVATE_KEY" | base64 -d)
fi

# Generate JWT
generate_jwt() {
    local app_id=$1

    # Header
    header='{"alg":"RS256","typ":"JWT"}'
    header_base64=$(echo -n "$header" \
        | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')

    # Payload
    iat=$(date +%s)
    exp=$((iat + 600))
    payload=$(echo -n "{\"iat\":$iat,\"exp\":$exp,\"iss\":\"$app_id\"}")
    payload_base64=$(echo -n "$payload" \
        | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')

    # Sign using process substitution (no temp file)
    header_payload="${header_base64}.${payload_base64}"
    signature=$(echo -n "$header_payload" \
        | openssl dgst -sha256 -sign <(echo "$PRIVATE_KEY") \
        | base64 | tr -d '=' | tr '/+' '_-' | tr -d '\n')

    echo "${header_payload}.${signature}"
}

JWT=$(generate_jwt "$GITHUB_APP_ID")

# Get installation access token
GITHUB_TOKEN=$(curl -s -X POST \
    -H "Authorization: Bearer $JWT" \
    -H "Accept: application/vnd.github.v3+json" \
    "https://api.github.com/app/installations/$GITHUB_APP_INSTALLATION_ID/access_tokens" \
    | jq -r .token)

# Export for use in subsequent steps
echo "export GITHUB_TOKEN=$GITHUB_TOKEN" >> "$BASH_ENV"

# Clear sensitive vars
unset PRIVATE_KEY JWT
