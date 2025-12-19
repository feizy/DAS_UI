#!/usr/bin/env python3
"""
Simple Test Runner for DAS UI Phase 2 Infrastructure
Uses current virtual environment - no try..except in imports!
"""

import sys
import os
import subprocess
from pathlib import Path

# Add src to Python path
project_root = Path(__file__).parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

def main():
    """Simple test runner that uses current virtual environment"""
    print("DAS UI Phase 2 Test Runner")
    print("="*60)
    print(f"Python: {sys.executable}")
    print(f"Working Directory: {os.getcwd()}")
    print(f"PYTHONPATH: {os.getenv('PYTHONPATH', 'Not set')}")
    print("="*60)

    # Test options
    test_options = {
        '1': {
            'name': 'Memory Pool Tests (No external deps)',
            'module': 'tests/test_memory_pool.py',
            'description': 'Test memory pool management'
        },
        '2': {
            'name': 'Error Handling Tests (No external deps)',
            'module': 'tests/test_error_handling.py',
            'description': 'Test error handling infrastructure'
        },
        '3': {
            'name': 'Spatial Mapping Tests (No external deps)',
            'module': 'tests/test_spatial_mapping.py',
            'description': 'Test spatial mapping foundation'
        },
        '4': {
            'name': 'Database Tests (Needs psycopg2)',
            'module': 'tests/test_database.py',
            'description': 'Test PostgreSQL time-series storage'
        },
        '5': {
            'name': 'Redis Tests (Needs redis)',
            'module': 'tests/test_redis_manager.py',
            'description': 'Test Redis caching layer'
        },
        '6': {
            'name': 'Integration Tests',
            'module': 'tests/integration/test_phase2_infrastructure.py',
            'description': 'Test component integration'
        }
    }

    print("\nAvailable Tests:")
    for key, option in test_options.items():
        print(f"  {key}. {option['name']}")
        print(f"     {option['description']}")

    choice = input("\nSelect test to run (1-6): ").strip()

    if choice not in test_options:
        print("Invalid choice")
        return 1

    selected = test_options[choice]
    print(f"\nRunning: {selected['name']}")
    print(f"Description: {selected['description']}")
    print("-" * 60)

    # Set environment for subprocess
    env = os.environ.copy()
    if 'PYTHONPATH' not in env:
        env['PYTHONPATH'] = str(src_path)
    else:
        env['PYTHONPATH'] = str(src_path) + os.pathsep + env['PYTHONPATH']

    # Check if pytest is available
    try:
        subprocess.run([sys.executable, '-c', 'import pytest'],
                      capture_output=True, check=True, env=env)
        print("pytest found")
    except subprocess.CalledProcessError:
        print("pytest not found. Installing...")
        result = subprocess.run([sys.executable, '-m', 'pip', 'install', 'pytest'], env=env)
        if result.returncode != 0:
            print("Failed to install pytest")
            return 1
        print("pytest installed")

    # Run the test
    cmd = [sys.executable, '-m', 'pytest', selected['module'], '-v']
    print(f"Running: {' '.join(cmd)}")

    # Change to project root
    os.chdir(project_root)

    # Run pytest
    result = subprocess.run(cmd, env=env)

    if result.returncode == 0:
        print("\nTests completed successfully!")
        return 0
    else:
        print(f"\nTests failed with exit code: {result.returncode}")
        if result.stderr:
            print("Error output:")
            print(result.stderr.decode('utf-8', errors='ignore'))
        return 1

if __name__ == "__main__":
    sys.exit(main())