"""Pytest configuration to ensure the backend root is on sys.path."""
import sys
from pathlib import Path

# Add the backend directory to sys.path so that 'app' can be imported
backend_dir = Path(__file__).parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))
