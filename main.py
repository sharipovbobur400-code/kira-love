import os
import sys
import json
import uuid
import asyncio
from contextlib import asynccontextmanager
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import aiohttp
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# ================= SOZLAMALAR =================
BOT_TOKEN = os.getenv("BOT_TOKEN", "9269214599:AAFB8HIF_Wk1l8LYLv2mkkw2t1hDzRE5ctI")
# Botni yoqish/o'chirish: boshqa bot instansiyasi bilan conflict bo'lmasligi uchun
ENABLE_BOT = os.getenv("ENABLE_BOT", "1").lower() not in ("0", "false", "no")
WEB_APP_URL = os.getenv("WEB_APP_URL", "http://localhost:8000")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
PHOTO_URL = os.getenv("PHOTO_URL", "https://pin.it/328HJhvha")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "love_pages.json")
LOVE_HTML_FILE = os.path.join(BASE_DIR, "love.html")
if not os.path.exists(DB_FILE):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump({}, f)


def load_db():
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_db(data):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def esc(s) -> str:
    return (
        str(s if s is not None else "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


async def send_raw(method: str, payload: dict):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=payload) as resp:
                try:
                    return await resp.json()
                except Exception:
                    return {"ok": False}
    except Exception as e:
        print(f"[!] Telegram so'rovida xatolik ({method}): {e}")
        return {"ok": False}


# ================= TELEGRAM BOT =================
try:
    if not ENABLE_BOT or not BOT_TOKEN:
        raise RuntimeError("Bot o'chirilgan (ENABLE_BOT=0)")
    from aiogram import Bot, Dispatcher, types
    from aiogram.filters import CommandStart

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def start_cmd(message: types.Message):
        caption = (
            "Xush kelibsiz 💞\n\n"
            "Bu yerda sevgan insoningizga sevgi sahifasini yaratasiz, "
            "birga moslik testidan o'tasiz ♪ va har kuni DUET o'ynaysiz ►\n\n"
            "Nimadan boshlaymiz •"
        )
        reply_markup = {
            "inline_keyboard": [
                [
                    {
                        "text": "Sevgi sahifasini yaratish ❤️‍🔥",
                        "web_app": {"url": f"{WEB_APP_URL}/"},
                        "style": "primary",
                        "icon_custom_emoji_id": "5260244316554562171",
                    }
                ],
                [
                    {
                        "text": "Moslik testini boshlash 💘",
                        "callback_data": "compatibility_test",
                        "style": "success",
                        "icon_custom_emoji_id": "5281024210146201465",
                    }
                ],
                [
                    {
                        "text": "DUET o'ynash 💞",
                        "callback_data": "play_duet",
                        "style": "danger",
                        "icon_custom_emoji_id": "5278525655871424505",
                    }
                ],
            ]
        }
        payload = {
            "chat_id": message.chat.id,
            "photo": PHOTO_URL,
            "caption": caption,
            "parse_mode": "HTML",
            "reply_markup": json.dumps(reply_markup),
        }
        result = await send_raw("sendPhoto", payload)
        if not result.get("ok"):
            payload_msg = {
                "chat_id": message.chat.id,
                "text": caption,
                "parse_mode": "HTML",
                "reply_markup": json.dumps(reply_markup),
            }
            await send_raw("sendMessage", payload_msg)

    @dp.callback_query()
    async def callbacks(call: types.CallbackQuery):
        if call.data == "compatibility_test":
            await call.answer("Moslik testi tez orada ishga tushadi! 💘", show_alert=True)
        elif call.data == "play_duet":
            await call.answer("DUET o'yini tez orada ishga tushadi! 💞", show_alert=True)
        else:
            await call.answer()

except Exception as e:
    bot = None
    dp = None
    print(f"[!] Aiogram yuklanmadi, bot o'chirilgan: {e}")


def default_main_html() -> str:
    return """<!DOCTYPE html>
<html lang="uz"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Sevgi Sahifasi</title></head>
<body style="background:#1a0510;color:#fff;font-family:sans-serif;text-align:center;padding:60px 20px;">
<h1 style="font-size:36px;">Sevgi Sahifasi</h1>
<p>love.html fayli topilmadi.</p>
</body></html>"""


# ================= WEB SAYT (FASTAPI) =================
@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"Sayt manzili: {WEB_APP_URL}/")
    yield


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def read_main_html() -> str:
    try:
        with open(LOVE_HTML_FILE, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return default_main_html()


@app.get("/", response_class=HTMLResponse)
async def index():
    return read_main_html()


@app.post("/api/create")
async def create_page(req: Request):
    try:
        body = await req.json()
    except Exception:
        return JSONResponse({"error": "JSON noto'g'ri"}, status_code=400)
    if not isinstance(body, dict):
        return JSONResponse({"error": "Ma'lumot noto'g'ri"}, status_code=400)
    page_id = str(uuid.uuid4())[:8]
    db = load_db()
    db[page_id] = body
    save_db(db)
    return JSONResponse({"id": page_id})


def render_love_page(data: dict) -> str:
    photos = data.get("photos", []) or []
    if not isinstance(photos, list):
        photos = []
    photos_html = "".join(
        f'<img src="{p}" style="width:100%; border-radius:16px; margin:8px 0; border:2px solid rgba(255,255,255,0.2);">'
        for p in photos[:5]
        if isinstance(p, str) and p.startswith(("data:image/", "http://", "https://"))
    )
    name = esc(data.get("name"))
    quote = esc(data.get("quote"))
    effect = esc(data.get("effect"))
    color = esc(data.get("color"))
    letter = esc(data.get("letter") or "")
    secret = esc(data.get("secret"))
    first_meet = data.get("first_meet") or ""

    days_line = ""
    try:
        parts = first_meet.split()
        MONTHS = {
            "Yanvar": 1, "Fevral": 2, "Mart": 3, "Aprel": 4, "May": 5, "Iyun": 6,
            "Iyul": 7, "Avgust": 8, "Sentabr": 9, "Oktabr": 10, "Noyabr": 11, "Dekabr": 12,
        }
        meet = date(int(parts[0]), MONTHS[parts[1]], int(parts[2]))
        days = (date.today() - meet).days
        if days >= 0:
            days_line = f'<div class="meta">💞 Birga {days} kun</div>'
    except Exception:
        pass

    return f"""<!DOCTYPE html>
<html lang="uz">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{name} — Sevgi Sahifasi</title>
<link href="https://fonts.googleapis.com/css2?family=Great+Vibes&family=Poppins:wght@300;400;600&display=swap" rel="stylesheet">
<style>
  body {{ margin:0; padding:20px; background:linear-gradient(135deg,#240615,#4a0e2b,#14020b); color:#fff; font-family:'Poppins',sans-serif; min-height:100vh; text-align:center; }}
  .card {{ max-width:520px; margin:20px auto; background:rgba(255,255,255,0.08); backdrop-filter:blur(12px); border:1px solid rgba(230,190,107,0.4); border-radius:24px; padding:28px 20px; box-shadow:0 15px 40px rgba(0,0,0,0.5); }}
  h1 {{ font-family:'Great Vibes',cursive; font-size:52px; color:#f7d98c; margin:0 0 8px; }}
  .quote {{ font-style:italic; color:#ffb3cd; margin-bottom:20px; }}
  .letter {{ text-align:left; background:rgba(0,0,0,0.25); padding:16px; border-radius:14px; line-height:1.6; white-space:pre-wrap; margin:16px 0; }}
  .secret {{ margin-top:16px; font-size:13px; color:#f7d98c; border-top:1px dashed rgba(255,255,255,0.2); padding-top:12px; }}
  .meta {{ font-size:13px; color:#ffd1e3; margin:6px 0; }}
</style>
</head>
<body>
  <div class="card">
    <h1>{name}</h1>
    <div class="quote">“{quote}”</div>
    <div style="font-size:13px; color:#ddd; margin-bottom:14px;">Effekt: {effect} • Rang: {color}</div>
    {days_line}
    {photos_html}
    <div class="letter">{letter}</div>
    <div class="secret">🔒 Sirli gap: {secret}</div>
  </div>
</body>
</html>"""


@app.get("/page/{page_id}", response_class=HTMLResponse)
async def view_page(page_id: str):
    db = load_db()
    data = db.get(page_id)
    if not data:
        return HTMLResponse("<h2>Sahifa topilmadi 💔</h2>", status_code=404)
    return render_love_page(data)


@app.get("/health")
async def health():
    return {"status": "ok", "bot": bot is not None}


# ================= ISHGA TUSHIRISH =================
async def run_bot():
    """Bot polling alohida vazifada yuritiladi; xatolik bo'lsa sayt to'xtamaydi."""
    if bot is None or dp is None:
        return
    while True:
        try:
            await dp.start_polling(bot)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[!] Bot pollingda xatolik: {e}")
        await asyncio.sleep(5)


async def main():
    config = uvicorn.Config(app, host=HOST, port=PORT, log_level="info")
    server = uvicorn.Server(config)
    bot_task = asyncio.create_task(run_bot()) if (bot is not None and dp is not None) else None
    try:
        await server.serve()
    finally:
        if bot_task is not None:
            bot_task.cancel()


if __name__ == "__main__":
    asyncio.run(main())