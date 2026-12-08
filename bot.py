# OBAKENG BOT v5.4 - NO EXCEPT BUG
# SMC Zone to Zone - EURUSD GOLD GBPUSD 15M

import os
import time
import requests
import yfinance as yf
import pandas as pd
import threading
from datetime import datetime
import pytz
from flask import Flask

NL = chr(10)
app = Flask(__name__)

@app.route('/')
def home():
    return "Obakeng Bot v5.4 ALIVE"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

threading.Thread(target=run_web, daemon=True).start()

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
SA_TZ = pytz.timezone("Africa/Johannesburg")

if not TOKEN or not CHAT_ID:
    print("ERROR: TOKEN or CHAT_ID missing")
else:
    print("Env OK")

PAIRS = {}
PAIRS["EURUSD"] = "EURUSD=X"
PAIRS["GOLD"] = "GC=F"
PAIRS["GBPUSD"] = "GBPUSD=X"

last_offset = 0
last_signal = {}
last_signal_time = {}

def send(msg, chat_id=None):
    target = CHAT_ID
    if chat_id is not None:
        target = chat_id
    if not TOKEN or not target:
        print("Send skipped - no TOKEN")
        return
    try:
        url = "https://api.telegram.org/bot"
        url = url + TOKEN + "/sendMessage"
        data = {}
        data["chat_id"] = target
        data["text"] = msg
        r = requests.post(url, json=data, timeout=15)
        print("Sent:", msg[:60])
        print("Status:", r.status_code)
    except Exception as e:
        print("Send failed:", e)

def get_price(name):
    try:
        if name == "EURUSD":
            url = "https://open.er-api.com/v6/latest/USD"
            r = requests.get(url, timeout=10).json()
            eur = r["rates"]["EUR"]
            return 1 / eur
        if name == "GBPUSD":
            url = "https://open.er-api.com/v6/latest/USD"
            r = requests.get(url, timeout=10).json()
            gbp = r["rates"]["GBP"]
            return 1 / gbp
        if name == "GOLD":
            t = yf.Ticker("GC=F")
            p = t.fast_info["lastPrice"]
            return float(p)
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
    if name == "GOLD":
        return "$" + str(round(price, 2))
    return str(round(price, 5))

def is_gold(name):
    if name == "GOLD":
        return True
    return False

def has_fvg(df, direction):
    if len(df) < 4:
        return False
    c1 = df.iloc[-3]
    c3 = df.iloc[-1]
    if direction == "BUY":
        low3 = float(c3["Low"])
        high1 = float(c1["High"])
        if low3 > high1:
            return True
        return False
    high3 = float(c3["High"])
    low1 = float(c1["Low"])
    if high3 < low1:
        return True
    return False

def check_pair(name, symbol):
    df = get_candles(symbol)
    now = datetime.now(SA_TZ)
    n = 0
    if df is not None:
        n = len(df)
    print("Check", name, "Candles:", n)
    if df is None or len(df) < 30:
        return None
    recent = df.tail(30)
    supply = float(recent["High"].max())
    demand = float(recent["Low"].min())
    hour = now.hour
    in_london = False
    in_ny = False
    if 8 <= hour <= 12:
        in_london = True
    if 13 <= hour <= 17:
        in_ny = True
    if in_london == False and in_ny == False:
        print(name, "outside session", hour)
        return None
    last = df.iloc[-1]
    prev = df.iloc[-2]
    lc = float(last["Close"])
    ll = float(last["Low"])
    lh = float(last["High"])
    dec = 2
    sl_gap = 2.0
    max_dist = 5.0
    if is_gold(name) == False:
        dec = 5
        sl_gap = 0.0008
        max_dist = 0.0015
    if name in last_signal_time:
        diff = time.time() - last_signal_time[name]
        if diff < 7200:
            print(name, "in cooldown")
            return None
    cond1 = ll <= demand * 1.0005
    cond2 = lc > demand
    cond3 = lc > float(prev["High"])
    if cond1 and cond2 and cond3:
        if abs(lc - demand) > max_dist:
            print(name, "BUY too far, skip")
            return None
        if last_signal.get(name) == "BUY":
            print(name, "duplicate BUY, skip")
            return None
        fvg = has_fvg(df, "BUY")
        fvg_txt = "Weak - BOS confirmed"
        if fvg == True:
            fvg_txt = "YES"
        sl = demand - sl_gap
        tp1 = lc + (lc - sl) * 1.5
        tp2 = supply
        last_signal[name] = "BUY"
        last_signal_time[name] = time.time()
        msg = "SMC SIGNAL - " + name + " 15M [v5.4]"
        msg = msg + NL + NL + "BUY" + NL + NL
        msg = msg + "Entry: " + str(round(lc, dec)) + NL
        msg = msg + "SL: " + str(round(sl, dec)) + NL
        msg = msg + "TP1: " + str(round(tp1, dec)) + NL
        msg = msg + "TP2: " + str(round(tp2, dec)) + NL + NL
        msg = msg + "Strategy: SMC Zone to Zone" + NL
        msg = msg + "SMC BUY: Sweep lows + BOS up" + NL
        msg = msg + "FVG: " + fvg_txt + NL
        msg = msg + "Demand: " + str(round(demand, dec))
        msg = msg + " -> Supply: " + str(round(supply, dec)) + NL
        msg = msg + "Zone to Zone" + NL + NL
        msg = msg + "Risk 1% only. Move SL to BE at TP1." + NL
        msg = msg + "NO NEWS - SMC ONLY"
        return msg
    cond4 = lh >= supply * 0.9995
    cond5 = lc < supply
    cond6 = lc < float(prev["Low"])
    if cond4 and cond5 and cond6:
        if abs(lc - supply) > max_dist:
            print(name, "SELL too far, skip")
            return None
        if last_signal.get(name) == "SELL":
            print(name, "duplicate SELL, skip")
            return None
        fvg = has_fvg(df, "SELL")
        fvg_txt = "Weak - BOS confirmed"
        if fvg == True:
            fvg_txt = "YES"
        sl = supply + sl_gap
        tp1 = lc - (sl - lc) * 1.5
        tp2 = demand
        last_signal[name] = "SELL"
        last_signal_time[name] = time.time()
        msg = "SMC SIGNAL - " + name + " 15M [v5.4]"
        msg = msg + NL + NL + "SELL" + NL + NL
        msg = msg + "Entry: " + str(round(lc, dec)) + NL
        msg = msg + "SL: " + str(round(sl, dec)) + NL
        msg = msg + "TP1: " + str(round(tp1, dec)) + NL
        msg = msg + "TP2: " + str(round(tp2, dec)) + NL + NL
        msg = msg + "Strategy: SMC Zone to Zone" + NL
        msg = msg + "SMC SELL: Sweep highs + BOS down" + NL
        msg = msg + "FVG: " + fvg_txt + NL
        msg = msg + "Supply: " + str(round(supply, dec))
        msg = msg + " -> Demand: " + str(round(demand, dec)) + NL
        msg = msg + "Zone to Zone" + NL + NL
        msg = msg + "Risk 1% only. Move SL to BE at TP1." + NL
        msg = msg + "NO NEWS - SMC ONLY"
        return msg
    print(name, "No setup. Price", round(lc, dec))
    return None

def message_loop():
    global last_offset
    try:
        url = "https://api.telegram.org/bot" + TOKEN
        url = url + "/getUpdates?timeout=5"
        r = requests.get(url, timeout=10).json()
        if r.get("result"):
            last_offset = r["result"][-1]["update_id"]
    except Exception as e:
        print("Clear error:", e)
    print("Message listener started")
    while True:
        try:
            base = "https://api.telegram.org/bot" + TOKEN
            off = str(last_offset + 1)
            url2 = base + "/getUpdates?offset=" + off + "&timeout=5"
            r = requests.get(url2, timeout=10).json()
            for u in r.get("result", []):
                last_offset = u["update_id"]
                msg = u.get("message", {})
                text = msg.get("text", "").lower().strip()
                from_chat = msg.get("chat", {}).get("id")
                if not text:
                    continue
                print("Got message:", text)
                if "/status" in text or text == "hi":
                    e = get_price("EURUSD")
                    g = get_price("GOLD")
                    gb = get_price("GBPUSD")
                    tm = datetime.now(SA_TZ).strftime("%H:%M")
                    reply = "I AM ALIVE - v5.4 - " + tm + " SA"
                    reply = reply + NL + NL
                    reply = reply + "EURUSD: " + fmt(e, "EURUSD") + NL
                    reply = reply + "GOLD: " + fmt(g, "GOLD") + NL
                    reply = reply + "GBPUSD: " + fmt(gb, "GBPUSD") + NL + NL
                    reply = reply + "Watching: EURUSD + GOLD + GBPUSD 15M" + NL
                    reply = reply + "Strategy: SMC Zone to Zone [ADVANCED]" + NL
                    reply = reply + "Session: London 08-12 + NY 13-17"
                    send(reply, chat_id=from_chat)
                elif "/test" in text or "test" in text:
                    reply2 = "TEST SIGNAL - v5.4" + NL + NL
                    reply2 = reply2 + "SMC SIGNAL - GOLD 15M" + NL + NL
                    reply2 = reply2 + "BUY" + NL + NL
                    reply2 = reply2 + "Entry: 2650.00" + NL
                    reply2 = reply2 + "SL: 2645.00" + NL
                    reply2 = reply2 + "TP1: 2657.50" + NL
                    reply2 = reply2 + "TP2: 2665.00" + NL + NL
                    reply2 = reply2 + "Strategy: SMC Zone to Zone" + NL
                    reply2 = reply2 + "FVG: YES"
                    send(reply2, chat_id=from_chat)
                elif "/help" in text:
                    send("Commands: /status /test /help", chat_id=from_chat)
                else:
                    send("Got you - I am alive v5.4. Send /status.", chat_id=from_chat)
        except Exception as e:
            print("Msg loop error:", e)
        time.sleep(3)

def main():
    threading.Thread(target=message_loop, daemon=True).start()
    start_msg = "Obakeng Bot RESTARTED - v5.4 FINAL"
    start_msg = start_msg + NL + NL
    start_msg = start_msg + "PROBLEM-PROOF + ADVANCED" + NL
    start_msg = start_msg + "Real FVG check" + NL
    start_msg = start_msg + "No duplicate signals" + NL
    start_msg = start_msg + "2h Cooldown per pair" + NL
    start_msg = start_msg + "3 Pairs: EURUSD + GOLD + GBPUSD" + NL
    start_msg = start_msg + "SMC Zone to Zone 15M" + NL + NL
    start_msg = start_msg + "Try me now: Send /status"
    send(start_msg)
    print("Bot v5.4 started")
    last_heartbeat = 0
    while True:
        for name, symbol in PAIRS.items():
            sig = check_pair(name, symbol)
            if sig:
                send(sig)
            time.sleep(5)
        if time.time() - last_heartbeat > 3600:
            e = get_price("EURUSD")
            g = get_price("GOLD")
            gb = get_price("GBPUSD")
            tm2 = datetime.now(SA_TZ).strftime("%H:%M")
            hb = "Heartbeat v5.4 " + tm2 + " SA" + NL
            hb = hb + "EURUSD: " + fmt(e, "EURUSD")
            hb = hb + " | GOLD: " + fmt(g, "GOLD")
            hb = hb + " | GBPUSD: " + fmt(gb, "GBPUSD")
            send(hb)
            last_heartbeat = time.time()
        time.sleep(900)

if __name__ == "__main__":
    main()
