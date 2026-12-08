# OBAKENG BOT v5.3 - SHORT LINES SAFE
# SMC Zone to Zone - EURUSD GOLD GBPUSD 15M

import os
import time
import requests
import yfinance as yf
import pandas as pd
import threading
import traceback
from datetime import datetime
import pytz
from flask import Flask

NL = chr(10)
app = Flask(__name__)

@app.route('/')
def home():
    return "Obakeng Bot v5.3 ALIVE"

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
        if r.status_code != 200:
            print("Telegram error:", r.text[:200])
    except Exception as e:
        print("Send failed:", e)
        traceback.print_exc()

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
    try:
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
        else:
            high3 = float(c3["High"])
            low1 = float(c1["Low"])
            if high3 < low1:
                return True
            return False
    except:
        return False

def check_pair(name, symbol):
    try:
        df = get_candles(symbol)
        now = datetime.now(SA_TZ)
        n = 0
        if df is not None:
            n = len(df)
        print("Check", name, "Candles:", n)
        if df is None or len(df) < 30:
            return None
        recent = df.tail(30)
       
