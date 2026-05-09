"""Telegram Bot API wrapper using simple HTTP requests."""
import requests
import threading
import time

_config = {}
_lock = threading.Lock()
_last_send = 0.0  # rate-limit global


def init(config: dict):
    global _config
    _config = config


def _base_url() -> str:
    return f"https://api.telegram.org/bot{_config.get('bot_token', '')}"


def send_message(text: str) -> bool:
    url = f"{_base_url()}/sendMessage"
    try:
        r = requests.post(url, json={"chat_id": _config.get("chat_id"), "text": text}, timeout=10)
        return r.ok
    except Exception as e:
        print(f"[Telegram] sendMessage error: {e}")
        return False


def send_photo_alert(jpeg_bytes: bytes, caption: str = "") -> bool:
    """Envoie une photo au chat Telegram configuré."""
    global _last_send
    with _lock:
        _last_send = time.time()
    url = f"{_base_url()}/sendPhoto"
    try:
        r = requests.post(
            url,
            data={"chat_id": _config.get("chat_id"), "caption": caption},
            files={"photo": ("motion.jpg", jpeg_bytes, "image/jpeg")},
            timeout=15,
        )
        return r.ok
    except Exception as e:
        print(f"[Telegram] sendPhoto error: {e}")
        return False


def send_snapshot(jpeg_bytes: bytes) -> bool:
    return send_photo_alert(jpeg_bytes, caption=f"📸 Snapshot — {time.strftime('%d/%m/%Y %H:%M:%S')}")
