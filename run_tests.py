#!/usr/bin/env python3
"""
Bootstrap script: installs dependencies then runs the test suite.
Usage: python run_tests.py
"""
import subprocess
import sys
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

PACKAGES = [
    "networkx>=3.0",
    "matplotlib>=3.7.0",
    "numpy>=1.24.0",
    "reportlab>=4.0.0",
    "Pillow>=10.0.0",
    "gradio>=4.44.0",
    "rich>=13.0.0",
    "python-dotenv>=1.0.0",
    "pytest>=7.0.0",
    "pytest-asyncio>=0.23.0",
]

print("Installing dependencies...")
subprocess.check_call([sys.executable, "-m", "pip", "install"] + PACKAGES + ["-q"])

print("\nRunning tests...")
result = subprocess.run([sys.executable, "-m", "pytest", "tests/", "-q", "--tb=short"], check=False)
sys.exit(result.returncode)
