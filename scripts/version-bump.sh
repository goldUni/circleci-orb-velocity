#!/bin/bash
set -e

# Version bump script
CURRENT_VERSION=$(cat VERSION)
BUMP_TYPE=${1:-patch}

# Function to bump version
bump_version() {
    local version=$1
    local type=$2

    # Split version
    IFS='.' read -r major minor patch <<< "$version"

    case $type in
        major)
            major=$((major + 1))
            minor=0
            patch=0
            ;;
        minor)
            minor=$((minor + 1))
            patch=0
            ;;
        patch)
            patch=$((patch + 1))
            ;;
        *)
            echo "Invalid bump type: $type"
            exit 1
            ;;
    esac

    echo "${major}.${minor}.${patch}"
}

NEW_VERSION=$(bump_version "$CURRENT_VERSION" "$BUMP_TYPE")

# Update VERSION file
echo "$NEW_VERSION" > VERSION

# Update @orb.yml
sed -i "s/version: .*/version: $NEW_VERSION/" src/@orb.yml

# Update CHANGELOG
cat > CHANGELOG.tmp << EOF
# Changelog

## [${NEW_VERSION}] - $(date +%Y-%m-%d)

### Added
-

### Changed
-

### Fixed
-

EOF

# Append existing changelog
if [ -f CHANGELOG.md ]; then
    tail -n +2 CHANGELOG.md >> CHANGELOG.tmp
fi

mv CHANGELOG.tmp CHANGELOG.md

echo "Bumped version from $CURRENT_VERSION to $NEW_VERSION"
echo "Please update CHANGELOG.md with your changes"