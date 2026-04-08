#!/usr/bin/env python3
"""
Run Knowledge Graph Builder as a module
Usage: python -m kg_builder
"""

import sys
from pathlib import Path

# Add parent directory to path to import main.py from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from main import main as kg_main

if __name__ == "__main__":
    sys.exit(kg_main())