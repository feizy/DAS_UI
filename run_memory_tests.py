#!/usr/bin/env python3
"""
Direct test runner for DAS UI Phase 2 Infrastructure
Runs memory pool tests without user interaction
"""

import sys
import os
from pathlib import Path

# Add src to Python path
project_root = Path(__file__).parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

def main():
    """Run memory pool tests directly"""
    print("DAS UI Phase 2 Memory Pool Test Runner")
    print("="*50)

    try:
        import pytest
        print("pytest found")
    except ImportError:
        print("pytest not found. Installing...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pytest'])
        print("pytest installed")

    # Run the memory pool tests
    test_file = "tests/test_memory_pool.py"
    print(f"\nRunning: {test_file}")
    print("-" * 50)

    # Change to project root
    os.chdir(project_root)

    # Run pytest
    result = os.system(f"{sys.executable} -m pytest {test_file} -v")

    if result == 0:
        print("\nAll memory pool tests completed successfully!")
        return 0
    else:
        print(f"\nTests failed with exit code: {result}")
        return 1

if __name__ == "__main__":
    sys.exit(main())