from telegram import Update
from telegram.ext import ContextTypes
from services.honeypot import check_honeypot_and_score
from services.formatters import format_alert
import asyncio
import httpx
import re
import json

async def _fetch_dexscreener_pair(chain: str, address: str) -> dict:
    url = f"https://api.dexscreener.com/latest/dex/pairs/{chain}/{address}"
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(url)
        r.raise_for_status()
        js = r.json()
        pairs = js.get("pairs") or []
        return pairs[0] if pairs else {}

async def risk_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        args = context.args
        if len(args) < 2:
            await update.message.reply_text("Usage: /risk <eth|ethereum|bsc> <token_or_pair_address>")
            return
        chain = args[0].lower()
        addr = args[1]

        ds = {}
        try:
            ds = await _fetch_dexscreener_pair(chain, addr)
        except Exception:
            ds = {}

        token_addr = (ds.get("baseToken") or {}).get("address") or addr
        hp = await check_honeypot_and_score(chain, token_addr, dexscreener=ds or None)

        links = {
            "dexscreener": f"https://dexscreener.com/{chain}/{addr}",
            "dextools": f"https://www.dextools.io/app/en/{chain}/pair-explorer/{addr}",
        }

        payload = {
            "chain": chain,
            "pairAddress": ds.get("pairAddress") or addr,
            "dexscreener": ds,
            "links": links,
            "risk": {
                "score": hp.get("risk_score"),
                "label": hp.get("risk_label"),
                "emoji": hp.get("risk_emoji"),
                "reasons": hp.get("verdict", {}).get("reasons", []),
                "buy_tax": hp.get("verdict", {}).get("buy_tax"),
                "sell_tax": hp.get("verdict", {}).get("sell_tax"),
                "hp": hp.get("verdict", {}).get("is_honeypot"),
            },
        }

        await update.message.reply_html(format_alert(payload), disable_web_page_preview=False)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")
