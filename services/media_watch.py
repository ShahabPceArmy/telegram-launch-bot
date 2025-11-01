# services/media_watch.py
import json, os
from typing import Dict, Tuple

STORE = os.path.join("data", "media_seen.json")
os.makedirs("data", exist_ok=True)

def _load_store() -> Dict[str, Dict[str, bool]]:
    if not os.path.exists(STORE): return {}
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            return json.load(f)
    except: return {}

def _save_store(data: Dict[str, Dict[str, bool]]):
    try:
        with open(STORE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except: pass

def _flags_from_info(info: dict) -> Dict[str, bool]:
    website = bool((info or {}).get("website"))
    twitter = bool((info or {}).get("twitter"))
    telegram = bool((info or {}).get("telegram"))
    return {"website": website, "twitter": twitter, "telegram": telegram}

def check_media_update(chain: str, token_address: str, info: dict) -> Tuple[bool, str]:
    key = f"{chain}:{token_address.lower()}"
    store = _load_store()
    prev = store.get(key, {"website": False, "twitter": False, "telegram": False})
    curr = _flags_from_info(info)
    added = [k for k in ["website", "twitter", "telegram"] if (not prev.get(k) and curr.get(k))]
    if not added:
        if key not in store:
            store[key] = curr; _save_store(store)
        return False, ""
    store[key] = curr; _save_store(store)
    labels = {"website":"Web", "twitter":"X/Twitter", "telegram":"Telegram"}
    added_labels = ", ".join(labels[a] for a in added)
    return True, f"🆕 Media updated: {added_labels} added."
