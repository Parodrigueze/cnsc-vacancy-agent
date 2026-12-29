import os
import requests
from dotenv import load_dotenv

load_dotenv()


def enviar_alerta_telegram(mensaje: str) -> bool:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        print("[Error] Faltan TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_ID en .env")
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": mensaje,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }

    resp = requests.post(url, json=payload, timeout=15)
    if resp.status_code != 200:
        print(f"[Error Telegram] {resp.status_code}: {resp.text}")
        return False
    return True