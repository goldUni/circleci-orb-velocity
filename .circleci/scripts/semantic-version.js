#!/usr/bin/env node

const fs = require('fs');
const { execSync } = require('child_process');

// Get current version from VERSION file
function getCurrentVersion() {
  try {
    return fs.readFileSync('VERSION', 'utf8').trim();
  } catch (error) {
    return '0.0.0'; // Default version if file doesn't exist
  }
}

// Parse semantic version
function parseVersion(version) {
  const match = version.match(/^(\d+)\.(\d+)\.(\d+)(?:-(.+))?$/);
  if (!match) {
    throw new Error(`Invalid version format: ${version}`);
  }
  
  return {
    major: parseInt(match[1]),
    minor: parseInt(match[2]),
    patch: parseInt(match[3]),
    prerelease: match[4] || null
  };
}

// Bump version based on type
function bumpVersion(version, type) {
  const parsed = parseVersion(version);
  
  switch (type) {
    case 'major':
      parsed.major++;
      parsed.minor = 0;
      parsed.patch = 0;
      break;
    case 'minor':
      parsed.minor++;
      parsed.patch = 0;
      break;
    case 'patch':
      parsed.patch++;
      break;
    default:
      throw new Error(`Invalid bump type: ${type}`);
  }
  
  return `${parsed.major}.${parsed.minor}.${parsed.patch}`;
}

// Analyze commits to determine version bump type
function analyzeCommits() {
  try {
    // Get commits since last tag
    const lastTag = execSync('git describe --tags --abbrev=0 2>/dev/null || echo "v0.0.0"', { encoding: 'utf8' }).trim();
    const commits = execSync(`git log ${lastTag}..HEAD --oneline`, { encoding: 'utf8' }).trim();
    
    if (!commits) {
      return 'patch'; // Default to patch if no commits
    }
    
    // Analyze commit messages for conventional commits
    const lines = commits.split('\n');
    let hasMajor = false;
    let hasMinor = false;
    
    for (const line of lines) {
      const message = line.toLowerCase();
      
      // Breaking changes (major version)
      if (message.includes('breaking change') || message.includes('!:')) {
        hasMajor = true;
      }
      
      // New features (minor version)
      if (message.startsWith('feat:') || message.startsWith('feature:')) {
        hasMinor = true;
      }
      
      // Major version indicators
      if (message.includes('major:')) {
        hasMajor = true;
      }
      
      // Minor version indicators
      if (message.includes('minor:')) {
        hasMinor = true;
      }
    }
    
    if (hasMajor) return 'major';
    if (hasMinor) return 'minor';
    return 'patch';
    
  } catch (error) {
    console.warn('Could not analyze commits, defaulting to patch version');
    return 'patch';
  }
}

// Generate development version
function generateDevVersion(baseVersion, branch, commit) {
  // For development, return the current version from VERSION file
  // This way dev versions use semantic format but don't increment
  return baseVersion;
}

// Main function
function main() {
  const args = process.argv.slice(2);
  const command = args[0];
  
  switch (command) {
    case 'bump':
      const bumpType = args[1] || analyzeCommits();
      const currentVersion = getCurrentVersion();
      const newVersion = bumpVersion(currentVersion, bumpType);
      
      // Write new version to file
      fs.writeFileSync('VERSION', newVersion);
      
      console.log(`Version bumped from ${currentVersion} to ${newVersion} (${bumpType})`);
      console.log(newVersion);
      break;
      
    case 'dev':
      const baseVersion = getCurrentVersion();
      const branch = args[1] || process.env.CIRCLE_BRANCH || 'unknown';
      const commit = args[2] || process.env.CIRCLE_SHA1 || 'unknown';
      
      const devVersion = generateDevVersion(baseVersion, branch, commit);
      console.log(devVersion);
      break;
      
    case 'current':
      console.log(getCurrentVersion());
      break;
      
    case 'analyze':
      console.log(analyzeCommits());
      break;
      
    default:
      console.error(`Usage: ${process.argv[1]} <bump|dev|current|analyze> [args...]`);
      console.error('Commands:');
      console.error('  bump [major|minor|patch]  - Bump version (auto-detect if not specified)');
      console.error('  dev [branch] [commit]     - Generate development version');
      console.error('  current                   - Show current version');
      console.error('  analyze                   - Analyze commits to determine bump type');
      process.exit(1);
  }
}

if (require.main === module) {
  main();
}

module.exports = {
  getCurrentVersion,
  parseVersion,
  bumpVersion,
  analyzeCommits,
  generateDevVersion
};