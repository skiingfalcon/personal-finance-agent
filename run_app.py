#!/usr/bin/env python3
"""Launcher script for the Personal Finance Agent Streamlit app."""

import sys
import os
import subprocess

def main():
    """Launch the Streamlit app."""
    
    # Add the src directory to Python path
    src_path = os.path.join(os.path.dirname(__file__), "src")
    sys.path.insert(0, src_path)
    
    # Set the Streamlit app path
    app_path = os.path.join(src_path, "personal_finance_agent", "app.py")
    
    # Check if the app file exists
    if not os.path.exists(app_path):
        print(f"Error: App file not found at {app_path}")
        sys.exit(1)
    
    # Launch Streamlit
    cmd = [
        sys.executable, "-m", "streamlit", "run", app_path,
        "--server.port", "8501",
        "--server.address", "localhost",
        "--browser.gatherUsageStats", "false"
    ]
    
    print("🚀 Starting Personal Finance Agent...")
    print(f"📱 App will be available at: http://localhost:8501")
    print("💡 Make sure you have AWS credentials configured!")
    
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\n👋 App stopped by user")
    except subprocess.CalledProcessError as e:
        print(f"❌ Error starting app: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 