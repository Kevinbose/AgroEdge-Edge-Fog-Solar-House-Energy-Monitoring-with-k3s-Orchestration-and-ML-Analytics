#!/usr/bin/env python3
"""Wrapper script to run the historical data loader with choice 2 (10k items)"""
import subprocess
import sys

# Run the loader and pipe choice 2 to stdin
process = subprocess.Popen(
    [sys.executable, 'load_historical_data_to_dynamodb.py'],
    stdin=subprocess.PIPE,
    text=True
)

# Send choice 2 to stdin
process.communicate(input="2\n")

sys.exit(process.returncode)
