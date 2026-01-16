#!/bin/bash
# Setup and Installation Script

set -e

echo "🎨 Realistic Shadow Generator - Setup"
echo "======================================"
echo ""

# Check Python version
echo "🐍 Checking Python..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python 3.8 or higher."
    exit 1
fi

PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "✅ Python $PYTHON_VERSION found"
echo ""

# Install Python dependencies
echo "📦 Installing Python dependencies..."
cd python
python3 -m pip install -r requirements.txt --quiet
echo "✅ Python dependencies installed"
cd ..
echo ""

# Check Node.js (optional)
echo "🌐 Checking Node.js (optional for web version)..."
if command -v node &> /dev/null; then
    NODE_VERSION=$(node --version)
    echo "✅ Node.js $NODE_VERSION found"
    
    echo "📦 Installing web dependencies..."
    cd web
    npm install --silent
    echo "✅ Web dependencies installed"
    cd ..
else
    echo "⚠️  Node.js not found. Web version will not be available."
    echo "   Install from: https://nodejs.org/"
fi
echo ""

echo "======================================"
echo "✅ Setup complete!"
echo "======================================"
echo ""
echo "Quick Start:"
echo ""
echo "  Python CLI:"
echo "    cd python"
echo "    python3 shadow_generator.py ../sample-images/[foreground].JPG ../sample-images/[background].JPG"
echo ""
echo "  Python GUI:"
echo "    cd python"
echo "    python3 gui.py"
echo ""
if command -v node &> /dev/null; then
echo "  Web Application:"
echo "    cd web"
echo "    npm run dev"
echo "    Then open: http://localhost:5173"
fi
echo ""
