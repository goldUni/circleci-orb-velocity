#!/usr/bin/env python3
"""Main documentation generator that calls other generation scripts"""

import subprocess
import sys
from pathlib import Path

def main():
    """Run all documentation generation scripts"""
    tools_dir = Path(__file__).parent
    
    scripts = [
        'generate-command-reference.py',
        'generate-job-reference.py', 
        'generate-examples.py'
    ]
    
    for script in scripts:
        script_path = tools_dir / script
        if script_path.exists():
            print(f"Running {script}...")
            try:
                subprocess.run([sys.executable, str(script_path)], check=True)
                print(f"✓ {script} completed successfully")
            except subprocess.CalledProcessError as e:
                print(f"✗ {script} failed with error: {e}")
                continue
        else:
            print(f"⚠️  {script} not found, skipping...")
    
    print("✓ Documentation generation completed")

if __name__ == '__main__':
    main()