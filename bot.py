# ============================================================
# OBAKENG FX BOT - v5 ADVANCED - FINAL
# STRATEGY: SMC - Smart Money Concepts
# SYSTEM: Zone to Zone to Zone - ADVANCED
# PAIRS: EURUSD + GOLD (XAUUSD) + GBPUSD
# TIMEFRAME: 15M ONLY
# SESSION: London 08-12 + New York 13-17 SA Time
# ADVANCED: Real FVG + No Duplicates + Cooldown + Spread Filter
# RISK: 1% ONLY
# ============================================================

import os, time, requests, yfinance as yf, pandas as pd, threading, traceback
from datetime import datetime
import pytz

# --- Flask for Render ---
from flask import Flask
app = Flask(__name__)
@app.route('/')
def home():
    return "Obakeng FX Bot v5 ADVANCED is ALIVE - SMC Zone to Zone to Zone - EURUSD + GOLD + GBPUSD"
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
    print("!!! ERROR: TELEGRAM_TOKEN or TELEGRAM_CHAT_ID missing in Render Environment !!!")
else:
    print(f"Env OK - CHAT_ID starts with: {str(CHAT_ID)[:4]}...")

PAIRS = {
    "EURUSD": "EURUSD=X",
    "GOLD": "GC=F",
    "GBPUSD": "GBPUSD=X",
}

last_offset = 0
# ADVANCED: Remember last signals to stop duplicates + cooldown
last_signal = {}  # pair -> (direction, time)
last_signal_time = {}  # pair -> timestamp

def send(msg, chat_id=None):
    target = chat_id if chat_id is not None else CHAT_ID
    if not TOKEN or not target:
        print("Send skipped - no TOKEN/CHAT_ID")
        return
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": target, "text": msg}, timeout=15)
        print(f"Sent to {target}: {msg[:80]} | Telegram reply: {r.status_code}")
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
                print(f"{symbol} empty, retry {attempt+1}")
                time.sleep(10); continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df = df.dropna()
            if len(df) < 30:
                print(f"{symbol} not enough candles: {len(df)}")
                continue
            return df
        except Exception as e:
            print(f"Candles {symbol} error attempt {attempt+1}: {e}")
            time.sleep(15)
    return None

def fmt(price, name):
    if price is None: return "N/A"
    return f"{price:.5f}" if name in ["EURUSD","GBPUSD"] else f"${price:.2f}"

def has_fvg(df, direction):
    # ADVANCED: Real FVG - check last 3 candles for a gap
    try:
        if len(df) < 4: return False
        c1 = df.iloc[-3]; c2 = df.iloc[-2]; c3 = df.iloc[-1]
        if direction == "BUY":
            # Bullish FVG: low of c3 > high of c1
            return float(c3["Low"]) > float(c1["High"])
        else:
            # Bearish FVG: high of c3 < low of c1
            return float(c3["High"]) < float(c1["Low"])
    except:
        return False

def check_pair(name, symbol):
    try:
        df = get_candles(symbol)
        now = datetime.now(SA_TZ)
        print(f"[{now.strftime('%H:%M')}] {name} Candles: {len(df) if df is not None else 0}")
        if df is None or len(df) < 30: return None

        # ADVANCED: 30 candles for better zones
        recent = df.tail(30)
        supply = float(recent["High"].max())
        demand = float(recent["Low"].min())
        hour = now.hour
        if not ((8 <= hour <= 12) or (13 <= hour <= 17)):
            print(f"{name} outside session {hour}"); return None

        last = df.iloc[-1]; prev = df.iloc[-2]
        lc = float(last["Close"]); ll = float(last["Low"]); lh = float(last["High"])
        dec = 5 if name in ["EURUSD","GBPUSD"] else 2
        sl_gap = 0.0008 if name in ["EURUSD","GBPUSD"] else 2.0
        # ADVANCED: Max distance from zone - don't chase
        max_dist = 0.0015 if name in ["EURUSD","GBPUSD"] else 5.0

        # --- COOLDOWN: Don't send same pair again within 2 hours ---
        if name in last_signal_time and time.time() - last_signal_time[name] < 7200:
            print(f"{name} in cooldown, last signal {int((time.time()-last_signal_time[name])/60)} min ago")
            return None

        # --- SMC BUY ---
        if ll <= demand * 1.0005 and lc > demand and lc > float(prev["High"]):
            # Spread filter: price must be close to zone
            if abs(lc - demand) > max_dist:
                print(f"{name} BUY too far from zone, skip")
                return None
            # No duplicate check
            if last_signal.get(name) == "BUY":
                print(f"{name} duplicate BUY, skip"); return None
            fvg = has_fvg(df, "BUY")
            sl = demand - sl_gap; tp1 = lc + (lc - sl)*1.5; tp2 = supply
            last_signal[name] = "BUY"; last_signal_time[name] = time.time()
            return f"🔥 SMC SIGNAL - {name} 15M [ADVANCED v5]\n\nBUY\n\nEntry: {lc:.{dec}f}\nSL: {sl:.{dec}f}\nTP1: {tp1:.{dec}f}\nTP2: {tp2:.{dec}f}\n\n📊 Strategy: SMC Zone to Zone to Zone\nSMC BUY: Sweep lows + BOS up\nFVG: {'✅ YES' if fvg else '⚠️ Weak - BOS confirmed'}\nDemand: {demand:.{dec}f} -> Supply: {supply:.{dec}f}\nZone to Zone\n\n⚠️ Risk 1% only. Move SL to BE at TP1.\nNO NEWS SIGNALS - SMC ONLY"

        # --- SMC SELL ---
        if lh >= supply * 0.9995 and lc < supply and lc < float(prev["Low"]):
            if abs(lc - supply) > max_dist:
                print(f"{name} SELL too far from zone, skip")
                return None
            if last_signal.get(name) == "SELL":
                print(f"{name} duplicate SELL, skip"); return None
            fvg = has_fvg(df, "SELL")
            sl = supply + sl_gap; tp1 = lc - (sl - lc)*1.5; tp2 = demand
            last_signal[name] = "SELL"; last_signal_time[name] = time.time()
            return f"🔥 SMC SIGNAL - {name} 15M [ADVANCED v5]\n\nSELL\n\nEntry: {lc:.{dec}f}\nSL: {sl:.{dec}f}\nTP1: {tp1:.{dec}f}\nTP2: {tp2:.{dec}f}\n\n📊 Strategy: SMC Zone to Zone to Zone\nSMC SELL: Sweep highs + BOS down\nFVG: {'✅ YES' if fvg else '⚠️ Weak - BOS confirmed'}\nSupply: {supply:.{dec}f} -> Demand: {demand:.{dec}f}\nZone to Zone\n\n⚠️ Risk 1% only. Move SL to BE at TP1.\nNO NEWS SIGNALS - SMC ONLY"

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
                    send(f"✅ I'M ALIVE - v5 ADVANCED - {datetime.now(SA_TZ).strftime('%H:%M')} SA\n\nEURUSD: {fmt(e,'EURUSD')}\nGOLD: {fmt(g,'GOLD')}\nGBPUSD: {fmt(gb,'GBPUSD')}\n\nWatching: EURUSD + GOLD + GBPUSD 15M\nStrategy: SMC Zone to Zone to Zone [ADVANCED]\nFeatures: Real FVG + No Duplicates + 2h Cooldown\nSession: London 08-12 + NY 13-17\n\nI reply instantly. Send /test for test signal.", chat_id=from_chat)
                elif "/test" in text or "test" in text:
                    send("🧪 TEST SIGNAL - v5 ADVANCED - Real signals look like this:\n\n🔥 SMC SIGNAL - GOLD 15M [ADVANCED v5]\n\nBUY\n\nEntry: 2650.00\nSL: 2645.00\nTP1: 2657.50\nTP2: 2665.00\n\n📊 Strategy: SMC Zone to Zone to Zone\nSMC BUY: Sweep lows + BOS up\nFVG: ✅ YES\nZone to Zone", chat_id=from_chat)
                elif "/help" in text:
                    send("Commands:\n/status - Am I alive? + live prices\n/test - Test signal\n/help - This list", chat_id=from_chat)
                else:
                    send(f"✅ Got you - I'm alive v5 ADVANCED and watching EURUSD + GOLD + GBPUSD for SMC Zone to Zone to Zone setups.\nSend /status to see live prices.", chat_id=from_chat)
        except Exception as e:
            print(f"Msg loop error: {e}")
        time.sleep(3)

def main():
    threading.Thread(target=message_loop, daemon=True).start()
    send("✅ Obakeng FX Bot RESTARTED - v5 ADVANCED FINAL\n\n✅ PROBLEM-PROOF + MORE ADVANCED\n✅ Real FVG check\n✅ No duplicate signals\n✅ 2h Cooldown per pair\n✅ Spread filter - No chasing\n✅ 3 Pairs: EUR
