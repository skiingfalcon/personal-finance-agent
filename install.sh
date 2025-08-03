#!/bin/bash

# Personal Finance Agent Installation Script

echo "🚀 Installing Personal Finance Agent..."

# Check if Python 3.11+ is available
python_version=$(python3 --version 2>&1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
required_version="3.11"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" = "$required_version" ]; then
    echo "✅ Python $python_version found (>= 3.11 required)"
else
    echo "❌ Python 3.11 or higher is required. Found: $python_version"
    echo "Please install Python 3.11+ and try again."
    exit 1
fi

# Create virtual environment
echo "📦 Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    echo "❌ uv is not installed. Please install uv first:"
    echo "   curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
fi

echo "✅ uv found"

# Install dependencies using uv
echo "📚 Installing dependencies with uv..."
uv sync

# Install the package in development mode
echo "🔗 Installing package in development mode..."
uv pip install -e .

echo ""
echo "✅ Installation complete!"
echo ""
echo "🚀 To run the application:"
echo "   uv run python run_app.py"
echo "   # or activate the environment and run:"
echo "   source .venv/bin/activate"
echo "   python run_app.py"
echo ""
echo "💡 Make sure you have AWS credentials configured before running!"
echo "   You can configure them using: aws configure" 