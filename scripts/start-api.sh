#!/bin/bash

# Start the Python API server for background removal
cd "$(dirname "$0")/../python"

echo "Starting Background Removal API Server..."
echo "Server will be available at http://localhost:8000"
echo ""
echo "Make sure you have installed the dependencies:"
echo "  pip install flask flask-cors opencv-python numpy pillow"
echo ""

python api_server.py
