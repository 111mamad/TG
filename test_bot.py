#!/usr/bin/env python3
"""
Enhanced test script for Railway deployment
Includes Railway-specific checks and environment validation
"""

import os
import asyncio
import sys
import httpx
from dotenv import load_dotenv
from telegram.ext import Application
from tonsdk.crypto import mnemonic_to_wallet_key
from tonsdk.contract.wallet import Wallets, WalletVersionEnum

# Load environment variables
load_dotenv()

class RailwayTestRunner:
    def __init__(self):
        self.test_results = {}
        self.is_railway = os.getenv("RAILWAY_ENVIRONMENT") is not None
        
    def log_result(self, test_name: str, passed: bool, message: str = ""):
        """Log test result"""
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status} {test_name}")
        if message:
            print(f"     {message}")
        self.test_results[test_name] = {"passed": passed, "message": message}
        
    def test_railway_environment(self):
        """Test Railway-specific environment"""
        if self.is_railway:
            railway_env = os.getenv("RAILWAY_ENVIRONMENT", "unknown")
            self.log_result("Railway Environment", True, f"Running on {railway_env}")
            
            # Check Railway-specific variables
            project_id = os.getenv("RAILWAY_PROJECT_ID")
            service_id = os.getenv("RAILWAY_SERVICE_ID")
            
            if project_id and service_id:
                self.log_result("Railway Config", True, f"Project: {project_id[:8]}...")
            else:
                self.log_result("Railway Config", False, "Missing Railway metadata")
        else:
            self.log_result("Railway Environment", True, "Running locally")
        
        return True

    def test_environment_variables(self):
        """Test all required environment variables"""
        required_vars = {
            "BOT_TOKEN": "Telegram bot token",
            "CHAT_ID": "Telegram chat ID", 
            "MNEMONIC": "TON wallet mnemonic"
        }
        
        optional_vars = {
            "RPC_SEND_BOC": "TON RPC endpoint",
            "RPC_KEY": "TON Center API key",
            "WS_PROVIDER": "WebSocket provider"
        }
        
        all_good = True
        
        for var, desc in required_vars.items():
            value = os.getenv(var)
            if value and value.strip():
                self.log_result(f"ENV: {var}", True, f"{desc} present")
            else:
                self.log_result(f"ENV: {var}", False, f"Missing {desc}")
                all_good = False
                
        for var, desc in optional_vars.items():
            value = os.getenv(var)
            if value:
                self.log_result(f"ENV: {var}", True, f"{desc} configured")
            else:
                self.log_result(f"ENV: {var}", True, f"{desc} using default")
                
        return all_good

    def test_ton_wallet(self):
        """Test TON wallet configuration"""
        mnemonic = os.getenv("MNEMONIC", "").strip()
        
        if not mnemonic:
            self.log_result("TON Wallet", False, "No mnemonic provided")
            return False
            
        try:
            words = mnemonic.split()
            if len(words) != 24:
                self.log_result("TON Wallet", False, f"Invalid mnemonic: {len(words)} words (need 24)")
                return False
                
            pub, priv = mnemonic_to_wallet_key(words)
            wallet = Wallets.from_version(version=WalletVersionEnum.v4r2, public_key=pub, wc=0)
            
            address = wallet.address.to_string(True, True, True)
            self.log_result("TON Wallet", True, f"Address: {address[:10]}...{address[-10:]}")
            return True
            
        except Exception as e:
            self.log_result("TON Wallet", False, f"Wallet error: {str(e)}")
            return False

    async def test_telegram_bot(self):
        """Test Telegram bot connectivity"""
        bot_token = os.getenv("BOT_TOKEN")
        chat_id = os.getenv("CHAT_ID")
        
        if not bot_token or not chat_id:
            self.log_result("Telegram Bot", False, "Missing bot token or chat ID")
            return False
            
        try:
            app = Application.builder().token(bot_token).build()
            await app.initialize()
            
            # Test bot info
            bot_info = await app.bot.get_me()
            self.log_result("Telegram Connection", True, f"Connected as @{bot_info.username}")
            
            # Test message sending (only if not in CI/test mode)
            run_mode = os.getenv("RUN_MODE", "").lower()
            if run_mode != "test":
                try:
                    await app.bot.send_message(
                        chat_id=chat_id,
                        text=f"🧪 Test successful from {'Railway' if self.is_railway else 'local'}"
                    )
                    self.log_result("Telegram Messaging", True, f"Test message sent to {chat_id}")
                except Exception as e:
                    self.log_result("Telegram Messaging", False, f"Cannot send to {chat_id}: {e}")
            else:
                self.log_result("Telegram Messaging", True, "Skipped (test mode)")
                
            await app.shutdown()
            return True
            
        except Exception as e:
            self.log_result("Telegram Bot", False, f"Connection failed: {e}")
            return False

    async def test_network_connectivity(self):
        """Test network connectivity to required services"""
        endpoints = [
            ("TON Center", "https://toncenter.com/api/v2/jsonRPC"),
            ("TON API", "https://tonapi.io/v2/status"),
            ("Telegram API", "https://api.telegram.org/bot{}/getMe".format(os.getenv("BOT_TOKEN", "test")))
        ]
        
        all_good = True
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            for name, url in endpoints:
                try:
                    response = await client.get(url)
                    if response.status_code < 400:
                        self.log_result(f"Network: {name}", True, f"Status {response.status_code}")
                    else:
                        self.log_result(f"Network: {name}", False, f"HTTP {response.status_code}")
                        all_good = False
                except Exception as e:
                    self.log_result(f"Network: {name}", False, f"Connection error: {e}")
                    all_good = False
                    
        return all_good

    def print_summary(self):
        """Print test summary"""
        total_tests = len(self.test_results)
        passed_tests = sum(1 for r in self.test_results.values() if r["passed"])
        
        print("\n" + "="*60)
        print("📊 TEST SUMMARY")
        print("="*60)
        
        for test_name, result in self.test_results.items():
            status = "✅" if result["passed"] else "❌"
            print(f"{status} {test_name}")
            if result["message"]:
                print(f"   └─ {result['message']}")
        
        print(f"\n📈 Results: {passed_tests}/{total_tests} tests passed")
        
        if passed_tests == total_tests:
            print("🎉 ALL TESTS PASSED - Ready for deployment!")
            return True
        else:
            print("⚠️  SOME TESTS FAILED - Check configuration")
            return False

    async def run_all_tests(self):
        """Run all tests"""
        print("🚀 Starting Railway Test Suite")
        print(f"Environment: {'Railway' if self.is_railway else 'Local'}")
        print("-" * 60)
        
        # Run tests
        self.test_railway_environment()
        env_ok = self.test_environment_variables()
        wallet_ok = self.test_ton_wallet()
        
        if env_ok:
            telegram_ok = await self.test_telegram_bot()
            network_ok = await self.test_network_connectivity()
        else:
            print("⏭️  Skipping connectivity tests due to missing environment variables")
            telegram_ok = False
            network_ok = False
        
        # Print summary
        all_passed = self.print_summary()
        
        # Exit with appropriate code
        sys.exit(0 if all_passed else 1)

async def main():
    """Main test runner"""
    runner = RailwayTestRunner()
    await runner.run_all_tests()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n❌ Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Test runner crashed: {e}")
        sys.exit(1)