# ============================================================
# OBAKENG FX BOT - FINAL v4
# STRATEGY: SMC - Smart Money Concepts
# SYSTEM: Zone to Zone to Zone
# PAIRS: EURUSD + GOLD (XAUUSD) + GBPUSD
# TIMEFRAME: 15M ONLY
# SESSION: London 08-12 + New York 13-17 SA Time
# RULES: Sweep + BOS + Zone Touch = SIGNAL
# BUY at Demand -> TP Supply
# SELL at Supply -> TP Demand
# TP1 = 1.5R, TP2 = Other Zone
# RISK: 1% ONLY
# NO NEWS SIGNALS - SMC ONLY
# ============================================================

import os, time, requests, yfinance as yf, pandas as pd, threading
from datetime import datetime
import pytz

# --- FIX: Fake website for Render so "No open ports" goes away ---
from flask import Flask
app = Flask(__name__)
@app.route('/')
def home():
    return "Obakeng FX Bot is ALIVE - SMC Zone to Zone to Zone - EURUSD + GOLD + GBPUSD"
def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
threading.Thread(target=run_web, daemon=True).start()

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
SA_TZ = pytz.timezone("Africa/Johannesburg")

PAIRS = {
    "EURUSD": "EURUSD=X",
    "GOLD": "GC=F",
    "GBPUSD": "GBPUSD=X",
}
last_offset = 0

def send(msg, chat_id=None):
    target = chat_id if chat_id is not None else CHAT_ID
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": target, "text": msg}, timeout=10)
        print(f"Sent to {target}: {msg[:80]}")
    except Exception as e:
        print(f"Send failed: {e}")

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
    for _ in range(3):
        try:
            df = yf.download(symbol, period="2d", interval="15m", progress=False, auto_adjust=True)
            if df is None or df.empty:
                time.sleep(10); continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            return df.dropna()
        except Exception as e:
            print(f"Candles {symbol} error: {e}")
            time.sleep(15)
    return None

def fmt(price, name):
    if price is None: return "N/A"
    return f"{price:.5f}" if name in ["EURUSD","GBPUSD"] else f"${price:.2f}"

def check_pair(name, symbol):
    df = get_candles(symbol)
    now = datetime.now(SA_TZ)
    print(f"[{now.strftime('%H:%M')}] {name} Candles: {len(df) if df is not None else 0}")
    if df is None or len(df) < 30: return None
    # --- SMC ZONES ---
    recent = df.tail(20)
    supply = float(recent["High"].max())
    demand = float(recent["Low"].min())
    hour = now.hour
    if not ((8 <= hour <= 12) or (13 <= hour <= 17)):
        print(f"{name} outside session"); return None
    last = df.iloc[-1]; prev = df.iloc[-2]
    lc = float(last["Close"]); ll = float(last["Low"]); lh = float(last["High"])
    dec = 5 if name in ["EURUSD","GBPUSD"] else 2
    sl_gap = 0.0008 if name in ["EURUSD","GBPUSD"] else 2.0

    # --- SMC BUY: Sweep lows + BOS up + Zone Touch ---
    if ll <= demand * 1.0005 and lc > demand and lc > float(prev["High"]):
        sl = demand - sl_gap; tp1 = lc + (lc - sl)*1.5; tp2 = supply
        return f"🔥 SMC SIGNAL - {name} 15M\n\nBUY\n\nEntry: {lc:.{dec}f}\nSL: {sl:.{dec}f}\nTP1: {tp1:.{dec}f}\nTP2: {tp2:.{dec}f}\n\n📊 Strategy: SMC Zone to Zone to Zone\nSMC BUY: Sweep lows + BOS up\nDemand: {demand:.{dec}f} -> Supply: {supply:.{dec}f}\nZone to Zone\n\n⚠️ Risk 1% only. Move SL to BE at TP1.\nNO NEWS SIGNALS - SMC ONLY"
    # --- SMC SELL: Sweep highs + BOS down + Zone Touch ---
    if lh >= supply * 0.9995 and lc < supply and lc < float(prev["Low"]):
        sl = supply + sl_gap; tp1 = lc - (sl - lc)*1.5; tp2 = demand
        return f"🔥 SMC SIGNAL - {name} 15M\n\nSELL\n\nEntry: {lc:.{dec}f}\nSL: {sl:.{dec}f}\nTP1: {tp1:.{dec}f}\nTP2: {tp2:.{dec}f}\n\n📊 Strategy: SMC Zone to Zone to Zone\nSMC SELL: Sweep highs + BOS down\nSupply: {supply:.{dec}f} -> Demand: {demand:.{dec}f}\nZone to Zone\n\n⚠️ Risk 1% only. Move SL to BE at TP1.\nNO NEWS SIGNALS - SMC ONLY"
    print(f"{name} No SMC setup. Price {lc:.{dec}f} Demand {demand:.{dec}f} Supply {supply:.{dec}f}")
    return None

def message_loop():
    global last_offset
    try:
        r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates?timeout=5", timeout=10).json()
        if r.get("result"):
            last_offset = r["result"][-1]["update_id"]
            print(f"Cleared old messages, starting from {last_offset}")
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
                if not text: continue
                print(f"Got message from {from_chat}: {text}")
                if "/status" in text or text in ["hi","hello","hey","alive","status"]:
                    e = get_price("EURUSD"); g = get_price("GOLD"); gb = get_price("GBPUSD")
                    send(f"✅ I'M ALIVE - {datetime.now(SA_TZ).strftime('%H:%M')} SA\n\nEURUSD: {fmt(e,'EURUSD')}\nGOLD: {fmt(g,'GOLD')}\nGBPUSD: {fmt(gb,'GBPUSD')}\n\nWatching: EURUSD + GOLD + GBPUSD 15M\nStrategy: SMC Zone to Zone to Zone\nSession: London 08-12 + NY 13-17\n\nI reply instantly. Send /test for test signal.", chat_id=from_chat)
                elif "/test" in text or "test" in text:
                    send("🧪 TEST SIGNAL - Real signals look like this:\n\n🔥 SMC SIGNAL - GOLD 15M\n\nBUY\n\nEntry: 2650.00\nSL: 2645.00\nTP1: 2657.50\nTP2: 2665.00\n\n📊 Strategy: SMC Zone to Zone to Zone\nSMC BUY: Sweep lows + BOS up\nZone to Zone", chat_id=from_chat)
                elif "/help" in text:
                    send("Commands:\n/status - Am I alive? + live prices\n/test - Test signal\n/help - This list", chat_id=from_chat)
                else:
                    send(f"✅ Got you - I'm alive and watching EURUSD + GOLD + GBPUSD for SMC Zone to Zone to Zone setups.\nSend /status to see live prices.", chat_id=from_chat)
        except Exception as e:
            print(f"Msg loop error: {e}")
        time.sleep(3)

def main():
    threading.Thread(target=message_loop, daemon=True).start()
    send("✅ Obakeng FX Bot RESTARTED - v4 FINAL FIXED\n\n✅ Port fix - No more No open ports\n✅ INSTANT REPLY - Send /status\n✅ 3 Pairs: EURUSD + GOLD + GBPUSD\n✅ SMC Zone to Zone to Zone 15M\n\nTry me now: Send /status")
    print("Bot v4 FINAL started")
    last_heartbeat = 0
    while True:
        try:
            for name, symbol in PAIRS.items():
                sig = check_pair(name, symbol)
                if sig: send(sig)
                time.sleep(5)
            if time.time() - last_heartbeat > 3600:
                e = get_price("EURUSD"); g = get_price("GOLD"); gb = get_price("GBPUSD")
                send(f"💓 Heartbeat {datetime.now(SA_TZ).strftime('%H:%M')} SA\nEURUSD: {fmt(e,'EURUSD')} | GOLD: {fmt(g,'GOLD')} | GBPUSD: {fmt(gb,'GBPUSD')}\nWatching SMC Zone to Zone to Zone...")
                last_heartbeat = time.time()
        except Exception as e:
            print(f"Loop error: {e}")
        time.sleep(900)

if __name__ == "__main__":
    main()
