# OBAKENG FX BOT - v5.2 ADVANCED - WHATSAPP COPY SAFE
# STRATEGY: SMC Zone to Zone to Zone
# PAIRS: EURUSD + GOLD + GBPUSD - 15M
# SESSION: London 08-12 + NY 13-17 SA

import os, time, requests, yfinance as yf, pandas as pd, threading, traceback
from datetime import datetime
import pytz
from flask import Flask

NL = chr(10)
app = Flask(__name__)
@app.route('/')
def home():
    return "Obakeng FX Bot v5.2 ADVANCED is ALIVE - SMC Zone to Zone to Zone"
def run_web():
    try:
        port = int(os.environ.get("PORT", 10000))
        app.run(host="0.0.0.0", port=port)
    except Exception as e:
        print("Flask error:", e)
threading.Thread(target=run_web, daemon=True).start()

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
SA_TZ = pytz.timezone("Africa/Johannesburg")
if not TOKEN or not CHAT_ID:
    print("ERROR: TOKEN or CHAT_ID missing")
else:
    print("Env OK")

PAIRS = {"EURUSD": "EURUSD=X", "GOLD": "GC=F", "GBPUSD": "GBPUSD=X"}
last_offset = 0
last_signal = {}
last_signal_time = {}

def send(msg, chat_id=None):
    target = chat_id if chat_id is not None else CHAT_ID
    if not TOKEN or not target:
        print("Send skipped - no TOKEN")
        return
    try:
        r = requests.post("https://api.telegram.org/bot" + TOKEN + "/sendMessage", json={"chat_id": target, "text": msg}, timeout=15)
        print("Sent:", msg[:80], "Status:", r.status_code)
        if r.status_code != 200:
            print("Telegram error:", r.text[:200])
    except Exception as e:
        print("Send failed:", e)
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
        print("Price error:", name, e)
        return None
    return None

def get_candles(symbol):
    for attempt in range(3):
        try:
            df = yf.download(symbol, period="3d", interval="15m", progress=False, auto_adjust=True)
            if df is None or df.empty:
                time.sleep(10)
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df.dropna()
            if len(df) < 30:
                continue
            return df
        except Exception as e:
            print("Candles error:", symbol, e)
            time.sleep(15)
    return None

def fmt(price, name):
    if price is None:
        return "N/A"
    if name in ["EURUSD", "GBPUSD"]:
        return str(round(price, 5))
    return "$" + str(round(price, 2))

def has_fvg(df, direction):
    try:
        if len(df) < 4:
            return False
        c1 = df.iloc[-3]
        c3 = df.iloc[-1]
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
        print("Check", name, "Candles:", len(df) if df is not None else 0)
        if df is None or len(df) < 30:
            return None
        recent = df.tail(30)
        supply = float(recent["High"].max())
        demand = float(recent["Low"].min())
        hour = now.hour
        if not ((8 <= hour <= 12) or (13 <= hour <= 17)):
            print(name, "outside session", hour)
            return None
        last = df.iloc[-1]
        prev = df.iloc[-2]
        lc = float(last["Close"])
        ll = float(last["Low"])
        lh = float(last["High"])
        dec = 5 if name in ["EURUSD", "GBPUSD"] else 2
        sl_gap = 0.0008 if name in ["EURUSD", "GBPUSD"] else 2.0
        max_dist = 0.0015 if name in ["EURUSD", "GBPUSD"] else 5.0
        if name in last_signal_time and time.time() - last_signal_time[name] < 7200:
            print(name, "in cooldown")
            return None
        if ll <= demand * 1.0005 and lc > demand and lc > float(prev["High"]):
            if abs(lc - demand) > max_dist:
                print(name, "BUY too far, skip")
                return None
            if last_signal.get(name) == "BUY":
                print(name, "duplicate BUY, skip")
                return None
            fvg = has_fvg(df, "BUY")
            fvg_txt = "YES" if fvg else "Weak - BOS confirmed"
            sl = demand - sl_gap
            tp1 = lc + (lc - sl) * 1.5
            tp2 = supply
            last_signal[name] = "BUY"
            last_signal_time[name] = time.time()
            msg = "SMC SIGNAL - " + name + " 15M [ADVANCED v5.2]" + NL + NL + "BUY" + NL + NL + "Entry: " + str(round(lc, dec)) + NL + "SL: " + str(round(sl, dec)) + NL + "TP1: " + str(round(tp1, dec)) + NL + "TP2: " + str(round(tp2, dec)) + NL + NL + "Strategy: SMC Zone to Zone to Zone" + NL + "SMC BUY: Sweep lows + BOS up" + NL + "FVG: " + fvg_txt + NL + "Demand: " + str(round(demand, dec)) + " -> Supply: " + str(round(supply, dec)) + NL + "Zone to Zone" + NL + NL + "Risk 1% only. Move SL to BE at TP1." + NL + "NO NEWS SIGNALS - SMC ONLY"
            return msg
        if lh >= supply * 0.9995 and lc < supply and lc < float(prev["Low"]):
            if abs(lc - supply) > max_dist:
                print(name, "SELL too far, skip")
                return None
            if last_signal.get(name) == "SELL":
                print(name, "duplicate SELL, skip")
                return None
            fvg = has_fvg(df, "SELL")
            fvg_txt = "YES" if fvg else "Weak - BOS confirmed"
            sl = supply + sl_gap
            tp1 = lc - (sl - lc) * 1.5
            tp2 = demand
            last_signal[name] = "SELL"
            last_signal_time[name] = time.time()
            msg = "SMC SIGNAL - " + name + " 15M [ADVANCED v5.2]" + NL + NL + "SELL" + NL + NL + "Entry: " + str(round(lc, dec)) + NL + "SL: " + str(round(sl, dec)) + NL + "TP1: " + str(round(tp1, dec)) + NL + "TP2: " + str(round(tp2, dec)) + NL + NL + "Strategy: SMC Zone to Zone to Zone" + NL + "SMC SELL: Sweep highs + BOS down" + NL + "FVG: " + fvg_txt + NL + "Supply: " + str(round(supply, dec)) + " -> Demand: " + str(round(demand, dec)) + NL + "Zone to Zone" + NL + NL + "Risk 1% only. Move SL to BE at TP1." + NL + "NO NEWS SIGNALS - SMC ONLY"
            return msg
        print(name, "No SMC setup. Price", round(lc, dec), "Demand", round(demand, dec), "Supply", round(supply, dec))
        return None
    except Exception as e:
        print("check_pair CRASH:", name, e)
        traceback.print_exc()
        return None

def message_loop():
    global last_offset
    try:
        r = requests.get("https://api.telegram.org/bot" + TOKEN + "/getUpdates?timeout=5", timeout=10).json()
        if r.get("result"):
            last_offset = r["result"][-1]["update_id"]
    except Exception as e:
        print("Clear error:", e)
    print("Message listener started - replies in 3 sec")
    while True:
        try:
            r = requests.get("https://api.telegram.org/bot" + TOKEN + "/getUpdates?offset=" + str(last_offset + 1) + "&timeout=5", timeout=10).json()
            for u in r.get("result", []):
                last_offset = u["update_id"]
                msg = u.get("message", {})
                text = msg.get("text", "").lower().strip()
                from_chat = msg.get("chat", {}).get("id")
                if not text:
                    continue
                print("Got message:", text)
                if "/status" in text or text in ["hi", "hello", "hey", "alive", "status"]:
                    e = get_price("EURUSD")
                    g = get_price("GOLD")
                    gb = get_price("GBPUSD")
                    reply = "I AM ALIVE - v5.2 ADVANCED - " + datetime.now(SA_TZ).strftime("%H:%M") + " SA" + NL + NL + "EURUSD: " + fmt(e, "EURUSD") + NL + "GOLD: " + fmt(g, "GOLD") + NL + "GBPUSD: " + fmt(gb, "GBPUSD") + NL + NL + "Watching: EURUSD + GOLD + GBPUSD 15M" + NL + "Strategy: SMC Zone to Zone to Zone [ADVANCED]" + NL + "Features: Real FVG + No Duplicates + 2h Cooldown" + NL + "Session: London 08-12 + NY 13-17" + NL + NL + "I reply instantly. Send /test for test signal."
                    send(reply, chat_id=from_chat)
                elif "/test" in text or "test" in text:
                    reply2 = "TEST SIGNAL - v5.2 ADVANCED" + NL + NL + "SMC SIGNAL - GOLD 15M" + NL + NL + "BUY" + NL + NL + "Entry: 2650.00" + NL + "SL: 2645.00" + NL + "TP1: 2657.50" + NL + "TP2: 2665.00" + NL + NL + "Strategy: SMC Zone to Zone to Zone" + NL + "SMC BUY: Sweep lows + BOS up" + NL + "FVG: YES" + NL + "Zone to Zone"
                    send(reply2, chat_id=from_chat)
                elif "/help" in text:
                    send("Commands: /status - Am I alive? + live prices | /test - Test signal | /help - This list", chat_id=from_chat)
                else:
                    send("Got you - I am alive v5.2 ADVANCED and watching EURUSD + GOLD + GBPUSD for SMC Zone to Zone to Zone setups. Send /status to see live prices.", chat_id=from_chat)
        except Exception as e:
            print("Msg loop error:", e)
        time.sleep(3)

def main():
    threading.Thread(target=message_loop, daemon=True).start()
    start_msg = "Obakeng FX Bot RESTARTED - v5.2 ADVANCED FINAL" + NL + NL + "PROBLEM-PROOF + MORE ADVANCED" + NL + "Real FVG check" + NL + "No duplicate signals" + NL + "2h Cooldown per pair" + NL + "Spread filter - No chasing" + NL + "3 Pairs: EURUSD + GOLD + GBPUSD" + NL + "SMC Zone to Zone to Zone 15M" + NL + NL + "Try me now: Send /status"
    send(start_msg)
    print("Bot v5.2 ADVANCED started")
    last_heartbeat = 0
    while True:
        try:
            for name, symbol in PAIRS.items():
                try:
                    sig = check_pair(name, symbol)
                    if sig:
                        send(sig)
                except Exception as e:
                    print("Pair failed:", name, e)
                time.sleep(5)
            if time.time() - last_heartbeat > 3600:
                e = get_price("EURUSD")
                g = get_price("GOLD")
                gb = get_price("GBPUSD")
                hb = "Heartbeat v5.2 " + datetime.now(SA_TZ).strftime("%H:%M") + " SA" + NL + "EURUSD: " + fmt(e, "EURUSD") + " | GOLD: " + fmt(g, "GOLD") + " | GBPUSD: " + fmt(gb, "GBPUSD") + NL + "Watching SMC Zone to Zone to Zone [ADVANCED]..."
                send(hb)
                last_heartbeat = time.time()
        except Exception as e:
            print("Loop error:", e)
            traceback.print_exc()
        time.sleep(900)

if __name__ == "__main__":
    main()
