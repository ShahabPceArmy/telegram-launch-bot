from typing import Dict, Any

def fmt_percent(v, suffix="%"):
    try:
        return f"{float(v):.1f}{suffix}"
    except:
        return "—"

def fmt_usd(v):
    try:
        v = float(v)
        if v >= 1_000_000: return f"${v/1_000_000:.2f}M"
        if v >= 1_000: return f"${v/1_000:.1f}k"
        return f"${v:.0f}"
    except:
        return "$—"

def format_alert(d: Dict[str, Any]) -> str:
    ds = d.get("dexscreener", {}) or {}
    base = (ds.get("baseToken") or {}).get("symbol") or (d.get("baseToken") or {}).get("symbol") or "?"
    quote = (ds.get("quoteToken") or {}).get("symbol") or "?"
    pair = ds.get("pairAddress") or d.get("pairAddress","")
    chain = d.get("chain","?").upper()

    price = (d.get("metrics") or {}).get("price_usd") or ds.get("priceUsd")
    fdv = (d.get("metrics") or {}).get("fdv") or ds.get("fdv")
    liq = (d.get("metrics") or {}).get("liquidity_usd") or (ds.get("liquidity") or {}).get("usd")
    daily_vol = (d.get("metrics") or {}).get("daily_volume")

    txns5m = (ds.get("txns") or {}).get("m5") or {}
    buys5 = txns5m.get("buys", 0); sells5 = txns5m.get("sells", 0)
    m5 = (ds.get("priceChange") or {}).get("m5")

    r = d.get("risk", {})
    score = r.get("score", 50); label = r.get("label", "—"); emoji = r.get("emoji", "🟡")
    reasons = r.get("reasons", [])
    buy_tax = r.get("buy_tax"); sell_tax = r.get("sell_tax")
    hp_flag = "🚫 Honeypot suspected" if r.get("hp") else "✅ Tradable (no honeypot flags)"
    ts_score = r.get("tokensniffer_score")

    links = d.get("links", {}) or {}
    ds_link = links.get("dexscreener",""); dt_link = links.get("dextools","")
    tg = links.get("telegram",""); tw = links.get("twitter",""); web = links.get("website","")

    lines = []
    lines.append(f"🔔 <b>{base}/{quote}</b> • {chain}")
    if price: lines.append(f"💵 Price: <b>{fmt_usd(price)}</b>")
    if fdv: lines.append(f"🏷️ FDV: <b>{fmt_usd(fdv)}</b>")
    if liq: lines.append(f"💧 Liquidity: <b>{fmt_usd(liq)}</b>")
    if daily_vol: lines.append(f"📊 24h Volume: <b>{fmt_usd(daily_vol)}</b>")
    lines.append(f"⏱️ 5m: {fmt_percent(m5)} • txns: {buys5} buys / {sells5} sells")
    lines.append("")
    lines.append(f"{emoji} <b>Risk:</b> {score}/100 • {label}")
    if ts_score is not None:
        lines.append(f"🧪 TokenSniffer: <b>{ts_score}/100</b>")
    if buy_tax is not None or sell_tax is not None:
        lines.append(f"🧾 Taxes: buy {fmt_percent(buy_tax)} • sell {fmt_percent(sell_tax)}")
    lines.append(hp_flag)
    if reasons:
        joined = "; ".join(reasons[:4])
        lines.append(f"⚠️ {joined}")

    if ds_link or dt_link or tg or tw or web:
        lines.append("")
        if ds_link: lines.append(f"🟪 DexScreener: {ds_link}")
        if dt_link: lines.append(f"🟦 DexTools: {dt_link}")
        if tw: lines.append(f"🐦 X: {tw}")
        if tg: lines.append(f"💬 TG: {tg}")
        if web: lines.append(f"🌐 Web: {web}")

    if pair:
        lines.append(f"\n🔗 Pair: <code>{pair}</code>")
    return "\n".join(lines)
