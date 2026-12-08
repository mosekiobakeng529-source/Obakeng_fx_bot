import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import time
import requests
import yfinance as yf
from datetime import datetime
import pytz

def keep_alive():
    port = int(os.environ.get("PORT", 10000))
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Bot is alive")
        def log_message(self, *a):
            pass
    HTTPServer(("0.0.0.0", port), H).serve_forever()
threading.Thread(target=keep_alive, daemon=True).start()

TOKEN = os.environ.get("BOT_TOKEN", "PASTE_YOUR_TOKEN_HERE")
URL = f"https://api.telegram.org/bot{TOKEN}"
PAIR = "EURUSD"
TIMEFRAME = "15M"

def send(chat_id, text):
    requests.post(f"{URL}/sendMessage", data={"chat_id": chat_id, "text": text, "parse_mode": "Markdown"})

def get_price():
    try:
        r = requests.get("https://api.exchangerate.host/convert?from=EUR&to=USD&amount=1", timeout=10).json()
        return float(r["result"])
    except:
        return None

def get_candles():
    try:
        df = yf.download("EURUSD=X", period="2d", interval="15m", progress=False)
        return df
    except:
        return None

def analyse_smc(df, price):
    if df is None or len(df) < 50:
        return None
    closes = df['Close'].values.flatten()
    highs = df['High'].values.flatten()
    lows = df['Low'].values.flatten()
    swing_high = max(highs[-20:-1])
    swing_low = min(lows[-20:-1])
    swept_low = lows[-1] < swing_low and closes[-1] > swing_low
    swept_high = highs[-1] > swing_high and closes[-1] < swing_high
    broke_high = closes[-1] > swing_high
    broke_low = closes[-1] < swing_low
    fvg_bull = lows[-1] > highs[-3] if len(highs) > 3 else False
    fvg_bear = highs[-1] < lows[-3] if len(lows) > 3 else False
    hour = datetime.utcnow().hour
    in_session = (8 <= hour <= 12) or (13 <= hour <= 17)
    if not in_session:
        return None
    if (swept_low or broke_high) and price > swing_low:
        entry = price
        sl = swing_low - 0.0008
        risk = entry - sl
        return {"dir": "BUY", "entry": entry, "sl": sl, "tp1": entry + risk * 1.5, "tp2": entry + risk * 3.0, "reason": f"SMC BUY: Sweep lows + BOS up\nDemand: {swing_low:.5f} -> Supply: {swing_high:.5f}\nFVG: {fvg_bull}\nZone to Zone"}
    if (swept_high or broke_low) and price < swing_high:
        entry = price
        sl = swing_high + 0.0008
        risk = sl - entry
        return {"dir": "SELL", "entry": entry, "sl": sl, "tp1": entry - risk * 1.5, "tp2": entry - risk * 3.0, "reason": f"SMC SELL: Sweep highs + BOS down\nSupply: {swing_high:.5f} -> Demand: {swing_low:.5f}\nFVG: {fvg_bear}\nZone to Zone"}
    return None

def format_signal(s):
    return f"🔥 *SMC SIGNAL - {PAIR} {TIMEFRAME}*\n\n*{s['dir']}*\n\n*Entry:* {s['entry']:.5f}\n*SL:* {s['sl']:.5f}\n*TP1:* {s['tp1']:.5f}\n*TP2:* {s['tp2']:.5f}\n\n📊 *Strategy:* Smart Money Concepts\n{s['reason']}\n\n⚠️ Risk 1% only. Move SL to BE at TP1.\n_NO NEWS SIGNALS - SMC ONLY_"

print("SMC Bot started...")
chat_id_found = None
last_signal_time = 0
while True:
    try:
        if not chat_id_found:
            updates = requests.get(f"{URL}/getUpdates", timeout=10).json()
            for u in updates.get("result", []):
                chat = u.get("message", {}).get("chat", {})
                if chat.get("type") in ["group", "supergroup"]:
                    chat_id_found = chat["id"]
                    send(chat_id_found, "✅ Obakeng fx bot is ONLINE\n🔥 SMC Zone-to-Zone Mode ON\nNo News Signals - SMC Only")
                    print(f"Found group {chat_id_found}")
                    break
            time.sleep(5)
            continue
        now = time.time()
        if now - last_signal_time > 900:
            df = get_candles()
            price = get_price()
            if price:
                sig = analyse_smc(df, price)
                if sig:
                    send(chat_id_found, format_signal(sig))
                    last_signal_time = now
                else:
                    print(f"No SMC setup at {price} - waiting...")
        time.sleep(30)
    except Exception as e:
        print(f"Error: {e}")
        time.sleep(10)
