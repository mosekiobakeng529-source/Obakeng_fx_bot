# ============================================================
# OBAKENG FX BOT - v5.1 ADVANCED - SYNTAX FIXED
# STRATEGY: SMC Zone to Zone to Zone
# PAIRS: EURUSD + GOLD + GBPUSD - 15M
# SESSION: London 08-12 + NY 13-17 SA
# ============================================================

import os, time, requests, yfinance as yf, pandas as pd, threading, traceback
from datetime import datetime
import pytz

from flask import Flask
app = Flask(__name__)
@app.route('/')
def home():
    return "Obakeng FX Bot v5.1 ADVANCED is ALIVE - SMC Zone to Zone to Zone"
def run_web():
    try:
        port = int(os.environ.get("PORT", 10000))
        app.run(host="0.0.0.0", port=port)
    except Exception as e:
        print(f"Flask error: {e}")
threading.Thread(target=run_web, daemon=True).start()

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
SA_TZ = pytz.timezone("Africa/Johannesburg")

if not TOKEN or not CHAT_ID:
    print("ERROR: TOKEN or CHAT_ID missing in Render Environment")
else:
    print("Env OK")

PAIRS = {"EURUSD": "EURUSD=X", "GOLD": "GC=F", "GBPUSD": "GBPUSD=X"}
last_offset = 0
last_signal = {}
last_signal_time = {}

def send(msg, chat_id=None):
    target = chat_id if chat_id is not None else CHAT_ID
    if not TOKEN or not target:
        print("Send skipped - no TOKEN/CHAT_ID")
        return
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", json={"chat_id": target, "text": msg}, timeout=15)
        print(f"Sent: {msg[:80]} | Status: {r.status_code}")
        if r.status_code != 200:
            print(f"Telegram error: {r.text[:200]}")
    except Exception as e:
        print(f"Send failed: {e}")
        traceback.print_exc()

def get_price(name):
    try:
        if name == "EURUSD":
            r = requests.get("https://open.er-api.com/v6/latest/USD", timeout=10).json()
            return 1 / r["rates"]["EUR"]
        if name == "GBPUSD":
            r = requests.get("https://open.er-api.com/v6/latest/USD", timeout=10).json()
            return 1 / r["rates"]["GBP"]
        if name == "GOLD":
            return float(yf.Ticker("GC=F").fast_info["lastPrice"])
    except Exception as e:
        print(f"Price {name} error: {e}")
        return None
    return None

def get_candles(symbol):
    for attempt in range(3):
        try:
            df = yf.download(symbol, period="3d", interval="15m", progress=False, auto_adjust=True)
            if df is None or df.empty:
                time.sleep(10); continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df.dropna()
            if len(df) < 30:
                continue
            return df
        except Exception as e:
            print(f"Candles {symbol} error: {e}")
            time.sleep(15)
    return None

def fmt(price, name):
    if price is None:
        return "N/A"
    if name in ["EURUSD", "GBPUSD"]:
        return f"{price:.5f}"
    return f"${price:.2f}"

def has_fvg(df, direction):
    try:
        if len(df) < 4:
            return False
        c1 = df.iloc[-3]; c3 = df.iloc[-1]
        if direction == "BUY":
            return float(c3["Low"]) > float(c1["High"])
        else:
            return float(c3["High"]) < float(c1["Low"])
    except:
        return False

def check_pair(name, symbol):
    try:
        df = get_candles(symbol)
        now = datetime.now(SA_TZ)
        print(f"[{now.strftime('%H:%M')}] {name} Candles: {len(df) if df is not None else 0}")
        if df is None or len(df) < 30:
            return None
        recent = df.tail(30)
        supply = float(recent["High"].max())
        demand = float(recent["Low"].min())
        hour = now.hour
        if not ((8 <= hour <= 12) or (13 <= hour <= 17)):
            print(f"{name} outside session {hour}")
            return None
        last = df.iloc[-1]; prev = df.iloc[-2]
        lc = float(last["Close"]); ll = float(last["Low"]); lh = float(last["High"])
        dec = 5 if name in ["EURUSD", "GBPUSD"] else 2
        sl_gap = 0.0008 if name in ["EURUSD", "GBPUSD"] else 2.0
        max_dist = 0.0015 if name in ["EURUSD", "GBPUSD"] else 5.0
        if name in last_signal_time and time.time() - last_signal_time[name] < 7200:
            print(f"{name} in cooldown")
            return None
        if ll <= demand * 1.0005 and lc > demand and lc > float(prev["High"]):
            if abs(lc - demand) > max_dist:
                print(f"{name} BUY too far, skip")
                return None
            if last_signal.get(name) == "BUY":
                print(f"{name} duplicate BUY, skip")
                return None
            fvg = has_fvg(df, "BUY")
            fvg_txt = "YES" if fvg else "Weak - BOS confirmed"
            sl = demand - sl_gap; tp1 = lc + (lc - sl) * 1.5; tp2 = supply
            last_signal[name] = "BUY"; last_signal_time[name] = time.time()
            msg = """🔥 SMC SIGNAL - """ + name + """ 15M [ADVANCED v5.1]

BUY

Entry: """ + f"{lc:.{dec}f}" + """
SL: """ + f"{sl:.{dec}f}" + """
TP1: """ + f"{tp1:.{dec}f}" + """
TP2: """ + f"{tp2:.{dec}f}" + """

Strategy: SMC Zone to Zone to Zone
SMC BUY: Sweep lows + BOS up
FVG: """ + fvg_txt + """
Demand: """ + f"{demand:.{dec}f}" + """ -> Supply: """ + f"{supply:.{dec}f}" + """
Zone to Zone

Risk 1% only. Move SL to BE at TP1.
NO NEWS SIGNALS - SMC ONLY"""
            return msg
        if lh >= supply * 0.9995 and lc < supply and lc < float(prev["Low"]):
            if abs(lc - supply) > max_dist:
                print(f"{name} SELL too far, skip")
                return None
            if last_signal.get(name) == "SELL":
                print(f"{name} duplicate SELL, skip")
                return None
            fvg = has_fvg(df, "SELL")
            fvg_txt = "YES" if fvg else "Weak - BOS confirmed"
            sl = supply + sl_gap; tp1 = lc - (sl - lc) * 1.5; tp2 = demand
            last_signal[name] = "SELL"; last_signal_time[name] = time.time()
            msg = """🔥 SMC SIGNAL - """ + name + """ 15M [ADVANCED v5.1]

SELL

Entry: """ + f"{lc:.{dec}f}" + """
SL: """ + f"{sl:.{dec}f}" + """
TP1: """ + f"{tp1:.{dec}f}" + """
TP2: """ + f"{tp2:.{dec}f}" + """

Strategy: SMC Zone to Zone to Zone
SMC SELL: Sweep highs + BOS down
FVG: """ + fvg_txt + """
Supply: """ + f"{supply:.{dec}f}" + """ -> Demand: """ + f"{demand:.{dec}f}" + """
Zone to Zone

Risk 1% only. Move SL to BE at TP1.
NO NEWS SIGNALS - SMC ONLY"""
            return msg
        print(f"{name} No SMC setup. Price {lc:.{dec}f} Demand {demand:.{dec}f} Supply {supply:.{dec}f}")
        return None
    except Exception as e:
        print(f"check_pair {name} CRASH: {e}")
        traceback.print_exc()
        return None

def message_loop():
    global last_offset
    try:
        r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates?timeout=5", timeout=10).json()
        if r.get("result"):
            last_offset = r["result"][-1]["update_id"]
    except Exception as e:
        print(f"Clear error: {e}")
    print("Message listener started - replies in 3 sec")
    while True:
        try:
            r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates?offset={last_offset+1}&timeout=5", timeout=10).json()
            for u in r.get("result", []):
                last_offset = u["update_id"]
                msg = u.get("message", {})
                text = msg.get("text", "").lower().strip()
                from_chat = msg.get("chat", {}).get("id")
                if not text:
                    continue
                print(f"Got message from {from_chat}: {text}")
                if "/status" in text or text in ["hi", "hello", "hey", "alive", "status"]:
                    e = get_price("EURUSD"); g = get_price("GOLD"); gb = get_price("GBPUSD")
                    reply = """✅ I'M ALIVE - v5.1 ADVANCED - """ + datetime.now(SA_TZ).strftime('%H:%M') + """ SA

EURUSD: """ + fmt(e, 'EURUSD') + """
GOLD: """ + fmt(g, 'GOLD') + """
GBPUSD: """ + fmt(gb, 'GBPUSD') + """

Watching: EURUSD + GOLD + GBPUSD 15M
Strategy: SMC Zone to Zone to Zone [ADVANCED]
Features: Real FVG + No Duplicates + 2h Cooldown
Session: London 08-12 + NY 13-17

I reply instantly. Send /test for test signal."""
                    send(reply, chat_id=from_chat)
                elif "/test" in text or "test" in text:
                    reply2 = """🧪 TEST SIGNAL - v5.1 ADVANCED

🔥 SMC SIGNAL - GOLD 15M [ADVANCED v5.1]

BUY

Entry: 2650.00
SL: 2645.00
TP1: 2657.50
TP2: 2665.00

Strategy: SMC Zone to Zone to Zone
SMC BUY: Sweep lows + BOS up
FVG: YES
Zone to Zone"""
                    send(reply2, chat_id=from_chat)
                elif "/help" in text:
                    send("Commands: /status - Am I alive? + live prices | /test - Test signal | /help - This list", chat_id=from_chat)
                else:
                    send("✅ Got you - I'm alive v5.1 ADVANCED and watching EURUSD + GOLD + GBPUSD for SMC Zone to Zone to Zone setups. Send /status to see live prices.", chat_id=from_chat)
        except Exception as e:
            print(f"Msg loop error: {e}")
        time.sleep(3)

def main():
    threading.Thread(target=message_loop, daemon=True).start()
    start_msg = """✅ Obakeng FX Bot RESTARTED - v5.1 ADVANCED FINAL

✅ PROBLEM-PROOF + MORE ADVANCED
✅ Real FVG check
✅ No duplicate signals
✅ 2h Cooldown per pair
✅ Spread filter - No chasing
✅ 3 Pairs: EURUSD + GOLD + GBPUSD
