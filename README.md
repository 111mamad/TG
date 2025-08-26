# TON Gift Bot

A Telegram bot that monitors the TON blockchain for gift opportunities and allows automated purchasing through inline buttons.

## Features

- 🔍 Real-time monitoring of TON blockchain transactions
- 🎁 Automatic gift detection and alerts
- 💰 Quick purchase options (1x, 3x quantities)
- 🤖 Telegram integration with inline keyboards
- 🚀 Railway deployment ready
- 🛡️ Error handling and retry mechanisms

## Prerequisites

1. **Telegram Bot**: Create a bot via [@BotFather](https://t.me/botfather)
2. **TON Wallet**: Have a TON wallet with mnemonic phrase
3. **Python 3.9+**: For local development and testing

## Local Setup

### 1. Clone and Install Dependencies

```bash
git clone <your-repo>
cd ton-gift-bot
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with your values:

```bash
# Get from @BotFather
BOT_TOKEN=1234567890:XXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX

# Your Telegram chat/group ID (can get from @userinfobot)
CHAT_ID=-1001234567890

# Your 24-word TON wallet mnemonic
MNEMONIC=word1 word2 word3 ... word24

# Optional: TON Center API key for better rate limits
RPC_KEY=your_api_key_here
```

### 3. Test Your Setup

```bash
python test_bot.py
```

This will validate:
- ✅ Environment variables
- ✅ TON wallet configuration  
- ✅ Telegram bot connectivity

### 4. Run Locally

```bash
python main.py
```

## Railway Deployment

### 1. Prepare for Railway

1. Push your code to GitHub (excluding `.env`)
2. Sign up at [Railway](https://railway.app)
3. Connect your GitHub repository

### 2. Configure Environment Variables

In Railway dashboard, add these environment variables:

| Variable | Value | Required |
|----------|-------|----------|
| `BOT_TOKEN` | Your Telegram bot token | ✅ |
| `CHAT_ID` | Your Telegram chat ID | ✅ |
| `MNEMONIC` | Your 24-word wallet phrase | ✅ |
| `RPC_KEY` | TON Center API key | ⚠️ Optional |
| `PYTHONPATH` | `/app` | ⚠️ Recommended |

### 3. Deploy

Railway will automatically:
- Detect Python project
- Install dependencies from `requirements.txt`
- Start the bot with `python main.py`

### 4. Monitor

Check Railway logs to ensure:
- Bot connects successfully
- WebSocket connection established
- No configuration errors

## How It Works

### Gift Detection Pipeline

1. **WebSocket Monitoring**: Connects to TON API WebSocket for real-time transaction events
2. **Transaction Filtering**: Uses `is_candidate_gift()` to identify potential gifts
3. **Contract Analysis**: Fetches detailed sale data from detected contracts
4. **Alert System**: Sends Telegram notifications with purchase options

### Purchase Flow

1. User receives gift alert with inline buttons
2. Selects quantity (1x or 3x)
3. Bot builds and signs TON transaction
4. Broadcasts transaction to network
5. Confirms transaction status

### Error Handling

- **Retry Logic**: Automatic retries for network requests
- **Connection Recovery**: WebSocket reconnection with exponential backoff
- **Transaction Validation**: Pre-flight checks before broadcasting
- **Logging**: Comprehensive logging for debugging

## Customization

### Gift Detection Logic

Modify `is_candidate_gift()` in `main.py`:

```python
def is_candidate_gift(tx_json: dict) -> bool:
    """Customize your gift detection criteria"""
    # Add your specific gift detection logic
    if "some_condition" in tx_json:
        return True
    return False
```

### Purchase Options

Modify button configuration in `send_alert()`:

```python
kb = [
    [InlineKeyboardButton("Buy 1", callback_data=f"buy:1:{price}:{address}")],
    [InlineKeyboardButton("Buy 5", callback_data=f"buy:5:{price}:{address}")],
    [InlineKeyboardButton("Buy 10", callback_data=f"buy:10:{price}:{address}")],
    # Add more options...
]
```

## Security Notes

⚠️ **Important Security Considerations**:

- **Never commit `.env`** to version control
- **Use Railway environment variables** for production secrets
- **Monitor wallet balance** to prevent over-spending
- **Test thoroughly** before deploying to mainnet
- **Consider rate limiting** for high-frequency trading

## API Documentation

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `BOT_TOKEN` | Telegram bot token from @BotFather | Required |
| `CHAT_ID` | Target chat/group ID for alerts | Required |
| `MNEMONIC` | 24-word TON wallet mnemonic phrase | Required |
| `RPC_SEND_BOC` | TON RPC endpoint for broadcasting | `https://toncenter.com/api/v2/sendBoc` |
| `RPC_KEY` | API key for TON Center | Optional |
| `WS_PROVIDER` | WebSocket endpoint for events | `wss://tonapi.io/v2/websocket` |

### Bot Commands

The bot operates automatically but responds to these callback actions:

- `buy:quantity:price:address` - Purchase gifts
- `ignore:address` - Ignore specific contract

## Troubleshooting

### Common Issues

**❌ "Failed to initialize wallet"**
- Check mnemonic has exactly 24 words
- Verify mnemonic is from valid TON wallet

**❌ "Telegram bot test failed"**  
- Verify bot token from @BotFather
- Ensure bot is added to target chat
- Check chat ID is correct (negative for groups)

**❌ "WebSocket connection failed"**
- Check internet connectivity
- Verify WebSocket provider URL
- Try alternative WS providers

**❌ "Transaction broadcast failed"**
- Ensure wallet has sufficient balance
- Check network connectivity
- Verify RPC endpoint is working

### Debug Mode

Add debug logging:

```python
logging.getLogger().setLevel(logging.DEBUG)
```

### Getting Help

1. Check Railway deployment logs
2. Run local tests with `python test_bot.py`
3. Verify all environment variables are set
4. Test individual components separately

## License

This project is for educational purposes. Use at your own risk and ensure compliance with local regulations regarding automated trading.

---

🚀 **Ready to deploy? Run the test script first, then push to Railway!**