import os
import asyncio
import json
import time
import logging
from decimal import Decimal
from dotenv import load_dotenv
import websockets
import httpx
from tenacity import retry, stop_after_attempt, wait_fixed

# Telegram
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CallbackQueryHandler

# TON SDK
from tonsdk.contract.wallet import Wallets, WalletVersionEnum
from tonsdk.utils import Address, to_nano, bytes_to_b64str
from tonsdk.crypto import mnemonic_to_wallet_key

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

load_dotenv()

# Environment variables
BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")
MNEMONIC = os.getenv("MNEMONIC", "").strip()
RPC_SEND_BOC = os.getenv("RPC_SEND_BOC", "https://toncenter.com/api/v2/sendBoc")
RPC_KEY = os.getenv("RPC_KEY", "")
WS_PROVIDER = os.getenv("WS_PROVIDER", "wss://tonapi.io/v2/websocket")

# Validation
if not BOT_TOKEN or not CHAT_ID or not MNEMONIC:
    raise ValueError("Missing required environment variables: BOT_TOKEN, CHAT_ID, or MNEMONIC")

# Wallet setup
try:
    pub, priv = mnemonic_to_wallet_key(MNEMONIC.split())
    wallet = Wallets.from_version(version=WalletVersionEnum.v4r2, public_key=pub, wc=0)
    logger.info(f"Wallet initialized: {wallet.address.to_string(True, True, True)}")
except Exception as e:
    logger.error(f"Failed to initialize wallet: {e}")
    raise

# Telegram application
app = Application.builder().token(BOT_TOKEN).build()

# Track seen contracts to avoid duplicates
seen_contracts = set()

# ----------------------------
# Broadcast signed BOC
# ----------------------------
@retry(stop=stop_after_attempt(5), wait=wait_fixed(0.1))
async def broadcast_boc(boc_b64: str):
    """Broadcast a signed transaction to the TON network"""
    headers = {"Content-Type": "application/json"}
    if RPC_KEY:
        headers["X-API-Key"] = RPC_KEY
    
    async with httpx.AsyncClient() as client:
        r = await client.post(
            RPC_SEND_BOC, 
            json={"boc": boc_b64}, 
            headers=headers, 
            timeout=5.0
        )
        r.raise_for_status()
        return r.json()

# ----------------------------
# Build & sign transaction
# ----------------------------
def build_signed_transfer(to_address: str, amount_ton: float):
    """Build and sign a TON transfer transaction"""
    try:
        amount_nano = to_nano(amount_ton, "ton")
        transfer = wallet.create_transfer_message(
            to_addr=Address(to_address),
            amount=amount_nano,
            payload=None,
            send_mode=3
        )
        msg = wallet.create_external_message(transfer)
        signed = wallet.sign(msg=msg, private_key=priv)
        boc = signed["message"].to_boc(False)
        return bytes_to_b64str(boc)
    except Exception as e:
        logger.error(f"Failed to build transaction: {e}")
        raise

# ----------------------------
# Determine if transaction is candidate gift
# ----------------------------
def is_candidate_gift(tx_json: dict) -> bool:
    """Check if a transaction might be a gift opportunity"""
    try:
        # Basic validation - adjust according to your gift detection logic
        if "account" in tx_json:
            return True
        # Add more sophisticated gift detection logic here
        return False
    except Exception as e:
        logger.error(f"Error checking gift candidate: {e}")
        return False

# ----------------------------
# Fetch sale data from contract
# ----------------------------
async def fetch_sale_data(contract_address: str):
    """Fetch sale information from a contract address"""
    try:
        url = f"https://tonapi.io/v2/accounts/{contract_address}"
        async with httpx.AsyncClient() as client:
            r = await client.get(url, timeout=3.0)
            if r.status_code == 200:
                j = r.json()
                # Adjust parsing according to your API provider
                price = float(j.get("data", {}).get("price", 0))
                return {
                    "contract_address": contract_address, 
                    "price": price,
                    "balance": j.get("balance", 0)
                }
    except Exception as e:
        logger.error(f"Failed to fetch sale data for {contract_address}: {e}")
        return None

# ----------------------------
# Telegram alert
# ----------------------------
async def send_alert(sale):
    """Send gift detection alert to Telegram"""
    try:
        kb = [
            [InlineKeyboardButton("Buy 1", callback_data=f"buy:1:{sale['price']}:{sale['contract_address']}")],
            [InlineKeyboardButton("Buy 3", callback_data=f"buy:3:{sale['price']}:{sale['contract_address']}")],
            [InlineKeyboardButton("Ignore", callback_data=f"ignore:{sale['contract_address']}")]
        ]
        text = (f"🎁 Gift Detected!\n"
                f"Contract: `{sale['contract_address']}`\n"
                f"Price: {sale['price']} TON\n"
                f"Balance: {sale.get('balance', 'N/A')}")
        
        await app.bot.send_message(
            chat_id=CHAT_ID, 
            text=text, 
            reply_markup=InlineKeyboardMarkup(kb),
            parse_mode='Markdown'
        )
        logger.info(f"Alert sent for contract {sale['contract_address']}")
    except Exception as e:
        logger.error(f"Failed to send alert: {e}")

# ----------------------------
# Handle Telegram callback
# ----------------------------
async def handle_callback(update, context):
    """Handle Telegram inline button callbacks"""
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    
    try:
        if parts[0] == "buy":
            qty = int(parts[1])
            price = float(parts[2])
            contract = parts[3]
            total = Decimal(str(price)) * qty
            
            logger.info(f"Processing buy order: {qty} gifts at {total} TON to {contract}")
            
            boc = build_signed_transfer(contract, float(total))
            res = await broadcast_boc(boc)
            
            await query.edit_message_text(
                f"✅ Sent buy transaction!\n"
                f"Quantity: {qty} gifts\n"
                f"Total: {total} TON\n"
                f"Response: {res}"
            )
            
        elif parts[0] == "ignore":
            await query.edit_message_text("❌ Gift ignored.")
            
    except Exception as e:
        logger.error(f"Callback error: {e}")
        await query.edit_message_text(f"❌ Error: {str(e)}")

# ----------------------------
# WebSocket listener
# ----------------------------
async def ws_listener():
    """Listen to TON blockchain events via WebSocket"""
    max_retries = 5
    retry_count = 0
    
    while retry_count < max_retries:
        try:
            logger.info(f"Connecting to WebSocket: {WS_PROVIDER}")
            async with websockets.connect(
                WS_PROVIDER, 
                ping_interval=20, 
                ping_timeout=10
            ) as ws:
                # Subscribe to transactions
                await ws.send(json.dumps({
                    "type": "subscribe", 
                    "topic": "transactions"
                }))
                logger.info("Subscribed to transaction events")
                
                retry_count = 0  # Reset retry count on successful connection
                
                async for msg in ws:
                    try:
                        data = json.loads(msg).get("data", {})
                        if is_candidate_gift(data):
                            addr = data.get("account") or data.get("dst")
                            if addr and addr not in seen_contracts:
                                seen_contracts.add(addr)
                                logger.info(f"Processing new gift candidate: {addr}")
                                
                                sale = await fetch_sale_data(addr)
                                if sale and sale['price'] > 0:
                                    await send_alert(sale)
                                    
                    except json.JSONDecodeError:
                        continue
                    except Exception as e:
                        logger.error(f"Error processing message: {e}")
                        continue
                        
        except websockets.exceptions.ConnectionClosed:
            logger.warning("WebSocket connection closed")
            retry_count += 1
            if retry_count < max_retries:
                wait_time = 2 ** retry_count  # Exponential backoff
                logger.info(f"Retrying in {wait_time} seconds...")
                await asyncio.sleep(wait_time)
            else:
                logger.error("Max retries exceeded")
                break
                
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
            retry_count += 1
            if retry_count < max_retries:
                await asyncio.sleep(5)
            else:
                logger.error("Max retries exceeded")
                break

# ----------------------------
# Health check endpoint (for Railway)
# ----------------------------
async def health_check():
    """Simple health check for deployment monitoring"""
    return {"status": "healthy", "timestamp": time.time()}

# ----------------------------
# Main entry point
# ----------------------------
async def main():
    """Main application entry point"""
    logger.info("Starting TON Gift Bot...")
    
    # Initialize Telegram bot
    app.add_handler(CallbackQueryHandler(handle_callback))
    await app.initialize()
    await app.start()
    
    logger.info("Telegram bot started")
    
    # Start WebSocket listener
    ws_task = asyncio.create_task(ws_listener())
    
    try:
        await ws_task
    except asyncio.CancelledError:
        logger.info("Application cancelled")
    except Exception as e:
        logger.error(f"Application error: {e}")
    finally:
        logger.info("Stopping application...")
        await app.stop()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Application stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        raise