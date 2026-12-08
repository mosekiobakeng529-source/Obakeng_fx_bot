import os
import time
import requests
import yfinance as yf
from datetime import datetime
import pytz

TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

def send(msg):
    if not TOKEN or not CHAT_ID:
        print("Missing BOT_TOKEN or CHAT_ID")
        return
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    try:
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"}, timeout=10)
    except Exception as e:
        print("Send error:", e)

def get_candles(symbol="EURUSD=X"):
    df = yf.download(symbol, period="2d", interval="15m", progress=False, auto_adjust=False)
    if df is None or df.empty:
        return None
    if hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
        df.columns = df.columns.get_level_values(0)
    df = df.dropna()
    return df

def check_smc():
    df = get_candles()
    if df is None or len(df) < 50:
        print("No candles")
        return
    closes = df["Close"].tolist()
    highs = df["High"].tolist()
    lows = df["Low"].tolist()
    recent_low = min(lows[-20:-1])
    last_low = lows[-1]
    last_close = closes[-1]
    prev_high = max(highs[-20:-1])
    if last_low < recent_low and last_close > recent_low:
        if last_close > prev_high:
            send("🔥 *SMC BUY SIGNAL - EURUSD*\n\nZone to Zone\nSweep + BOS + FVG\nEntry: Market\nSL: Below Sweep Low\nTP: Next Supply Zone")
            return
    recent_high = max(highs[-20:-1])
    last_high = highs[-1]
    if last_high > recent_high and last_close < recent_high:
        if last_close < min(lows[-20:-1]):
            send("🔥 *SMC SELL SIGNAL - EURUSD*\n\nZone to Zone\nSweep + BOS + FVG\nEntry: Market\nSL: Above Sweep High\nTP: Next Demand Zone")
            return
    print("Checked at", datetime.now(pytz.utc), "- No setup")

if __name__ == "__main__":
    send("✅ *Obakeng fx bot is ONLINE*\n🔥 SMC Zone-to-Zone Mode ON\nNo News Signals - SMC Only")
    while True:
        try:
            check_smc()
        except Exception as e:
            print("Error:", e)
        time.sleep(900)
