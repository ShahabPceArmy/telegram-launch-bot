import os
import asyncio
import logging
import json
import re
from dotenv import load_dotenv
from web3 import Web3
from telegram import Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
)
import httpx

from services.retry import with_retries
from services.honeypot import check_honeypot_and_score
from services.formatters import format_alert
from handlers.commands import risk_command

# === Load environment ===
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

ETH_RPC = os.getenv("ETH_RPC")
BSC_RPC = os.getenv("BSC_RPC")

STEP_SIZE = int(os.getenv("STEP_SIZE", "50"))
SLEEP_SECONDS = int(os.getenv("SLEEP_SECONDS", "15"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
RETRY_BASE_DELAY = int(os.getenv("RETRY_BASE_DELAY", "2"))

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("pce_radar")

w3_eth = Web3(Web3.HTTPProvider(ETH_RPC)) if ETH_RPC else None
w3_bsc = Web3(Web3.HTTPProvider(BSC_RPC)) if BSC_RPC else None
async_client = httpx.AsyncClient(timeout=15)

# ======================================================
# Core functions (DexScreener, DexTools, TokenSniffer)
# ======================================================

async def fetch_dexscreener_pair(chain: str, pair_address: str) -> dict:
    url = f"https://api.dexscreener.com/latest/dex/pairs/{chain}/{pair_address}"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(url)
            r.raise_for_status()
            js = r.json()
            pairs = js.get("pairs") or []
            return pairs[0] if pairs else {}
    except Exception as e:
        logger.warning(f"[DexScreener] fetch error: {e}")
        return {}

async def fetch_tokensniffer_score(token_address: str) -> dict:
    url = f"https://tokensniffer.com/token/{token_address.lower()}"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(url)
            r.raise_for_status()
            text = r.text
            match = re.search(r"Score[:\s]*([0-9]{1,3})", text)
            if match:
                score = int(match.group(1))
                return {"tokensniffer_score": score, "source": url}
        return {"tokensniffer_score": None, "source": url}
    except Exception as e:
        logger.warning(f"[TokenSniffer] fetch error: {e}")
        return {"tokensniffer_score": None, "source": url}

# ======================================================
# Enrichment and Alert
# ======================================================
async def enrich_and_send(context, chain: str, pair_address: str):
    ds = await with_retries(lambda: fetch_dexscreener_pair(chain, pair_address), MAX_RETRIES, RETRY_BASE_DELAY)
    base_token_addr = (ds.get("baseToken") or {}).get("address") or ""
    hp = await check_honeypot_and_score(chain, base_token_addr or pair_address, dexscreener=ds)
    tokensniffer = await fetch_tokensniffer_score(base_token_addr) if base_token_addr else {"tokensniffer_score": None}

    links = {
        "dexscreener": f"https://dexscreener.com/{chain}/{pair_address}",
        "dextools": f"https://www.dextools.io/app/en/{chain}/pair-explorer/{pair_address}",
    }

    socials = (ds.get("info") or {}).get("socials") or []
    for s in socials:
        try:
            t = s.get("type"); u = s.get("url")
            if t == "telegram": links["telegram"] = u
            elif t == "twitter": links["twitter"] = u
            elif t == "website": links["website"] = u
        except:
            pass

    payload = {
        "chain": chain,
        "pairAddress": pair_address,
        "dexscreener": ds,
        "links": links,
        "risk": {
            "score": hp["risk_score"],
            "label": hp["risk_label"],
            "emoji": hp["risk_emoji"],
            "reasons": hp["verdict"]["reasons"],
            "buy_tax": hp["verdict"]["buy_tax"],
            "sell_tax": hp["verdict"]["sell_tax"],
            "hp": hp["verdict"]["is_honeypot"],
            "tokensniffer_score": tokensniffer.get("tokensniffer_score"),
        },
    }

    text = format_alert(payload)
    await context.bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=text,
        parse_mode="HTML",
        disable_web_page_preview=False,
    )

# ======================================================
# Command Handlers
# ======================================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🤖 PCE Radar Bot is online and ready!")

async def scan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🚀 Scanner activated (ETH + BSC placeholder).")

async def health(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("✅ Bot is healthy and connected.")

async def version(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("PCE Radar v1.3.1")

# ======================================================
# Main run function (async)
# ======================================================
async def main():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("scan", scan))
    app.add_handler(CommandHandler("health", health))
    app.add_handler(CommandHandler("version", version))
    app.add_handler(CommandHandler("risk", risk_command))

    logger.info("Bot started successfully ✅")
    await app.initialize()
    await app.start()
    await app.updater.start_polling()
    await idle(app)

async def idle(app: Application):
    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down...")
        await app.stop()
        await app.shutdown()

if __name__ == "__main__":
    asyncio.run(main())