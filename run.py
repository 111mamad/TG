#!/usr/bin/env python3
"""
Environment-based runner for Railway deployment
Set RUN_MODE environment variable to control behavior
"""

import os
import sys
import asyncio
import subprocess

def run_tests():
    """Run the test script"""
    print("🧪 Running tests...")
    result = subprocess.run([sys.executable, "test_bot.py"], capture_output=False)
    return result.returncode == 0

def run_main_app():
    """Run the main application"""
    print("🚀 Starting main application...")
    subprocess.run([sys.executable, "main.py"])

async def main():
    run_mode = os.getenv("RUN_MODE", "app").lower()
    
    if run_mode == "test":
        print("📋 Test mode enabled")
        success = run_tests()
        if success:
            print("✅ All tests passed!")
            sys.exit(0)
        else:
            print("❌ Tests failed!")
            sys.exit(1)
            
    elif run_mode == "test-then-run":
        print("🔄 Test-then-run mode enabled")
        success = run_tests()
        if success:
            print("✅ Tests passed! Starting main app...")
            run_main_app()
        else:
            print("❌ Tests failed! Aborting deployment.")
            sys.exit(1)
            
    else:  # run_mode == "app" or default
        print("🚀 Application mode (skipping tests)")
        run_main_app()

if __name__ == "__main__":
    asyncio.run(main())