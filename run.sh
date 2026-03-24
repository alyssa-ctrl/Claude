#!/bin/bash
# Quick launcher for the AI Email Agent
# Usage: ./run.sh

set -e

# Activate virtual environment if it exists
if [ -d ".venv" ]; then
  source .venv/bin/activate
elif [ -d "venv" ]; then
  source venv/bin/activate
fi

echo "Running AI Email Agent..."
python email_agent.py
