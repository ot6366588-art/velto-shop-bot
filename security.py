import hashlib, hmac, json, time
from urllib.parse import parse_qsl
from fastapi import HTTPException, Header
from app.config import BOT_TOKEN, ADMIN_IDS, SECRET_KEY

def verify_telegram_init_data(init_data: str) -> dict:
    if not BOT_TOKEN:
        raise HTTPException(503, "BOT_TOKEN не настроен")
    try:
        parsed = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed.pop("hash", "")
        auth_date = int(parsed.get("auth_date", "0"))
        if not received_hash or abs(time.time() - auth_date) > 86400:
            raise ValueError()
        data_check = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calculated = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calculated, received_hash):
            raise ValueError()
        user = json.loads(parsed.get("user", "{}"))
        if not user.get("id"):
            raise ValueError()
        return user
    except Exception:
        raise HTTPException(401, "Недействительная Telegram-сессия")

def get_user(x_telegram_init_data: str = Header(default="")):
    if not x_telegram_init_data:
        raise HTTPException(401, "Откройте приложение через Telegram")
    return verify_telegram_init_data(x_telegram_init_data)

def require_admin(user: dict):
    if int(user["id"]) not in ADMIN_IDS:
        raise HTTPException(403, "Нет доступа администратора")
    return user
