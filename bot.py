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
        sl_gap = 0.0008 if name in ["EUR
