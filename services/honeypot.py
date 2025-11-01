import os
import httpx
from typing import Dict, Any, Optional

GOPLUS_API_KEY = os.getenv("GOPLUS_API_KEY", "").strip()
MAX_TAX_PERCENT = float(os.getenv("MAX_TAX_PERCENT", "15"))

def _parse_percent(v) -> Optional[float]:
    try:
        if v is None:
            return None
        return float(v)
    except:
        return None

def _cap(v: Optional[float]) -> Optional[float]:
    if v is None:
        return None
    return max(0.0, min(100.0, v))

def _boolish(x) -> Optional[bool]:
    if x is None:
        return None
    if isinstance(x, bool):
        return x
    s = str(x).lower()
    if s in ("1","true","yes","y"): return True
    if s in ("0","false","no","n"): return False
    return None

def _grade(score: int):
    if score >= 85: return ("Very Low Risk", "🟢")
    if score >= 70: return ("Low Risk", "🟢")
    if score >= 55: return ("Moderate", "🟡")
    if score >= 40: return ("High", "🟠")
    return ("Severe", "🔴")

async def _goplus_evm_security(chain: str, contract: str) -> Optional[Dict[str, Any]]:
    if not GOPLUS_API_KEY:
        return None
    url = f"https://api.gopluslabs.io/api/v1/token_security/{chain}"
    params = {"contract_addresses": contract}
    headers = {"Accept": "application/json", "X-API-KEY": GOPLUS_API_KEY}
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(url, params=params, headers=headers)
        r.raise_for_status()
        data = r.json()
        if data and data.get("result") and isinstance(data["result"], dict):
            return data["result"].get(contract.lower()) or data["result"].get(contract)
    return None

async def check_honeypot_and_score(chain: str, contract: str, dexscreener: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    chain_map = {"eth":"1","ethereum":"1","bsc":"56","bnb":"56"}
    gchain = chain_map.get(chain.lower(), chain)

    reasons = []
    hp = False
    buy_tax = None
    sell_tax = None
    score = 100

    gp = await _goplus_evm_security(gchain, contract)
    if gp:
        buy_tax = _cap(_parse_percent(gp.get("buy_tax")))
        sell_tax = _cap(_parse_percent(gp.get("sell_tax")))
        if buy_tax is not None and buy_tax > MAX_TAX_PERCENT:
            reasons.append(f"Buy tax {buy_tax:.1f}% > {MAX_TAX_PERCENT}%")
            score -= 25
        if sell_tax is not None and sell_tax > MAX_TAX_PERCENT:
            reasons.append(f"Sell tax {sell_tax:.1f}% > {MAX_TAX_PERCENT}%")
            score -= 25

        can_buy = _boolish(gp.get("can_buy"))
        can_sell = _boolish(gp.get("can_sell"))
        is_blacklisted = _boolish(gp.get("is_blacklisted"))
        if can_buy is False or can_sell is False:
            reasons.append("Trading disabled (buy or sell)")
            hp = True
            score -= 50
        if is_blacklisted:
            reasons.append("Blacklist function present")
            score -= 15

        can_take_back_ownership = _boolish(gp.get("can_take_back_ownership"))
        is_proxy = _boolish(gp.get("is_proxy"))
        owner_change_balance = _boolish(gp.get("owner_change_balance"))
        is_mintable = _boolish(gp.get("is_mintable"))
        if can_take_back_ownership: score -= 10; reasons.append("Owner can reclaim ownership")
        if is_proxy: score -= 10; reasons.append("Proxy contract")
        if owner_change_balance: score -= 10; reasons.append("Owner can change balance")
        if is_mintable: score -= 10; reasons.append("Mintable token")

        lp_holders = gp.get("lp_holders") or []
        has_locked = any(_boolish(h.get("is_locked")) for h in lp_holders if isinstance(h, dict))
        if not has_locked:
            reasons.append("No locked liquidity detected")
            score -= 15

    if dexscreener:
        try:
            txns = dexscreener.get("txns", {})
            buys = 0
            sells = 0
            for window in txns.values():
                if isinstance(window, dict):
                    buys += int(window.get("buys", 0))
                    sells += int(window.get("sells", 0))
            if buys > 10 and sells == 0:
                reasons.append("Many buys but zero sells observed")
                score -= 20
                hp = True
        except Exception:
            pass

    score = max(0, min(100, score))
    label, emoji = _grade(score)
    return {
        "verdict": {
            "is_honeypot": hp,
            "buy_tax": buy_tax,
            "sell_tax": sell_tax,
            "reasons": reasons
        },
        "risk_score": score,
        "risk_label": label,
        "risk_emoji": emoji
    }
