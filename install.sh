#!/bin/bash

# Personal Finance Agent Installation Script

echo "🚀 Installing Personal Finance Agent..."

# Check if uv is installed
if ! command -v uv &> /dev/null; then
    echo "❌ uv is not installed. Please install uv first:"
    echo "   curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
fi

echo "✅ uv found"

# uv creates and manages its own .venv (per .python-version, requires >=3.11)
# and installs the project in editable mode — no manual venv/pip step needed.
echo "📦 Syncing dependencies..."
uv sync

echo ""
echo "✅ Installation complete!"
echo ""
echo "🚀 To run the application:"
echo "   uv run python run_app.py"
echo ""
echo "💡 AWS credentials (via 'aws configure' or environment variables) are only"
echo "   needed for the chat panel and LLM-based merchant categorization — the"
echo "   dashboard works fully offline with rules-only categorization."
