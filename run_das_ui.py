#!/usr/bin/env python3
"""
DAS UI - Quick Entry Point Script
Alternative way to run the DAS UI application
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path
project_root = Path(__file__).parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

try:
    # Try module-based import first (preferred)
    from das_ui.main import main as run_das_ui
    print("Running DAS UI using module import...")
except ImportError:
    # Fallback to direct import
    try:
        from src.das_ui.main import main as run_das_ui
        print("Running DAS UI using direct import...")
    except ImportError as e:
        print(f"Error: Could not import DAS UI modules: {e}")
        print("\nTroubleshooting:")
        print("1. Make sure you're in the das_ui root directory")
        print("2. Check that Python 3.11+ is installed")
        print("3. Run: python -m venv venv && venv\\Scripts\\activate (Windows)")
        print("4. Run: pip install -r requirements-minimal.txt")
        print("5. Run: python test_installation.py")
        sys.exit(1)

if __name__ == "__main__":
    sys.exit(run_das_ui())