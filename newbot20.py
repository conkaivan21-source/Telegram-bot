import telebot

import requests

import pandas as pd

import numpy as np

import time

import threading


from ta.momentum import RSIIndicator

from ta.trend import EMAIndicator, MACD


# =========================

# CONFIG

# =========================

TOKEN = "8603683593:AAHCgWvnJl_dHzLxJ6aTcsKTJQd4IGpdHoA"

bot = telebot.TeleBot(TOKEN)


subscribers = set()

AUTO = False

waiting_search = {}


POPULAR = [

    "BTCUSDT",

    "ETHUSDT",

    "SOLUSDT",

    "BNBUSDT",

    "XRPUSDT",

    "DOGEUSDT",

    "TRXUSDT"

]


BACK = "⬅️ Назад"



# =========================

# BYBIT DATA

# =========================

def get_symbols():

    url = "https://api.bybit.com/v5/market/tickers?category=spot"

    data = requests.get(url).json()


    return [x["symbol"] for x in data["result"]["list"] if x["symbol"].endswith("USDT")]



def get_klines(symbol):

    url = f"https://api.bybit.com/v5/market/kline?category=spot&symbol={symbol}&interval=15&limit=100"

    data = requests.get(url).json()["result"]["list"]


    closes = [float(i[4]) for i in data]

    volumes = [float(i[5]) for i in data]


    return closes, volumes



# =========================

# TIME ESTIMATION

# =========================

def estimate_time(closes, volumes):

    move = abs((closes[-1] - closes[-6]) / closes[-6] * 100)


    vol_now = volumes[-1]

    vol_avg = sum(volumes[-20:]) / 20


    score = 0


    if move > 2:

        score += 3

    elif move > 1:

        score += 2

    else:

        score += 1


    if vol_now > vol_avg * 1.3:

        score += 3

    elif vol_now > vol_avg:

        score += 2

    else:

        score += 1


    if score >= 5:

        return "1–4 год"

    elif score == 4:

        return "4–8 год"

    else:

        return "8–24 год"



# =========================

# ANALYSIS ENGINE

# =========================

def analyze(symbol):

    try:

        closes, volumes = get_klines(symbol)


        if len(closes) < 60:

            return None


        df = pd.DataFrame({"close": closes})


        price = closes[-1]


        rsi = RSIIndicator(df["close"], 14).rsi().iloc[-1]

        ema20 = EMAIndicator(df["close"], 20).ema_indicator().iloc[-1]

        ema50 = EMAIndicator(df["close"], 50).ema_indicator().iloc[-1]


        macd = MACD(df["close"])

        macd_val = macd.macd().iloc[-1]

        macd_sig = macd.macd_signal().iloc[-1]


        vol_now = volumes[-1]

        vol_avg = np.mean(volumes[-20:])


        buy = 0

        sell = 0


        if ema20 > ema50:

            buy += 40

        else:

            sell += 40


        if rsi < 30:

            buy += 30

        elif rsi > 70:

            sell += 30

        else:

            buy += 15

            sell += 15


        if macd_val > macd_sig:

            buy += 20

        else:

            sell += 20


        if vol_now > vol_avg * 1.3:

            buy += 10

        else:

            sell += 5


        total = buy + sell

        up = int((buy / total) * 100)

        down = 100 - up


        return price, up, down, closes, volumes


    except:

        return None



# =========================

# FULL ANALYSIS

# =========================

def full_analysis(symbol):

    res = analyze(symbol)

    if not res:

        return "❌ Нема даних"


    price, up, down, closes, volumes = res


    resistance = max(closes[-20:])

    support = min(closes[-20:])


    direction = "📈 РОСТ" if up > down else "📉 ПАДІННЯ"

    prob = max(up, down)


    time_est = estimate_time(closes, volumes)


    tp1 = price * (1.02 if up > down else 0.98)

    tp2 = price * (1.05 if up > down else 0.95)


    tp1_p = max(prob - 5, 5)

    tp2_p = max(prob - 25, 5)


    return f"""

📊 {symbol}


💰 Ціна: {price}


🧠 Сценарій: {direction}


📈 Ймовірність: {prob}%


🎯 TP1: {tp1:.4f} → {tp1_p}%

🎯 TP2: {tp2:.4f} → {tp2_p}%


⏱ Час: {time_est}


📊 Buy {up}% / Sell {down}%


💡 BREAKOUT зона:


🔼 Прорив вверх: {resistance:.4f}

👉 якщо проб’є → ціль {(price*1.05):.4f}


🔽 Прорив вниз: {support:.4f}

👉 якщо проб’є → ціль {(price*0.95):.4f}


⏱ Зараз ринок у накопиченні

👉 чекай пробою рівня, не входь раніше

"""



# =========================

# SEARCH

# =========================

def find_symbol(q):

    q = q.upper()

    for s in get_symbols():

        if q in s:

            return s

    return None



# =========================

# AUTO SIGNAL

# =========================

def signal(symbol):

    res = analyze(symbol)

    if not res:

        return None


    price, up, down, _, _ = res


    if up >= 80 or down >= 80:

        if up > down:

            return f"🔥 LONG {symbol} {price} {up}%"

        else:

            return f"🔥 SHORT {symbol} {price} {down}%"

    return None



# =========================

# SCANNER

# =========================

def scanner():

    global AUTO


    while True:

        if AUTO:

            for s in get_symbols()[:60]:

                try:

                    sig = signal(s)

                    if sig:

                        for u in list(subscribers):

                            try:

                                bot.send_message(u, sig)

                            except:

                                subscribers.remove(u)

                except:

                    continue


        time.sleep(300)



# =========================

# UI

# =========================

@bot.message_handler(commands=["start"])

def start(m):

    subscribers.add(m.chat.id)


    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)

    kb.row("📊 Аналіз", "🔎 Пошук монети")

    kb.row("🔥 AUTO ON", "⛔ OFF")


    bot.send_message(m.chat.id, "🚀 Бот запущено", reply_markup=kb)



# 📊 MENU

@bot.message_handler(func=lambda m: m.text == "📊 Аналіз")

def menu(m):

    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)


    for c in POPULAR:

        kb.row(c)


    kb.row("🔎 Пошук монети")

    kb.row(BACK)


    bot.send_message(m.chat.id, "📊 Обери монету", reply_markup=kb)



# 🔎 SEARCH

@bot.message_handler(func=lambda m: m.text == "🔎 Пошук монети")

def search(m):

    waiting_search[m.chat.id] = True


    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)

    kb.row(BACK)


    bot.send_message(m.chat.id, "Напиши назву монети", reply_markup=kb)



# 🔙 BACK BUTTON

@bot.message_handler(func=lambda m: m.text == BACK)

def back(m):

    waiting_search[m.chat.id] = False


    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)

    kb.row("📊 Аналіз", "🔎 Пошук монети")

    kb.row("🔥 AUTO ON", "⛔ OFF")


    bot.send_message(m.chat.id, "⬅️ Головне меню", reply_markup=kb)



# 🔥 AUTO

@bot.message_handler(func=lambda m: m.text == "🔥 AUTO ON")

def on(m):

    global AUTO

    AUTO = True

    bot.send_message(m.chat.id, "🔥 AUTO ON")



# ⛔ OFF

@bot.message_handler(func=lambda m: m.text == "⛔ OFF")

def off(m):

    global AUTO

    AUTO = False

    bot.send_message(m.chat.id, "⛔ AUTO OFF")



# =========================

# MAIN HANDLER

# =========================

@bot.message_handler(func=lambda m: True)

def handle(m):

    text = m.text.upper()


    # search mode

    if waiting_search.get(m.chat.id):

        waiting_search[m.chat.id] = False


        sym = find_symbol(text)

        if sym:

            bot.send_message(m.chat.id, full_analysis(sym))

        else:

            bot.send_message(m.chat.id, "❌ не знайдено")

        return


    # coin buttons

    if text in POPULAR:

        bot.send_message(m.chat.id, full_analysis(text))

        return


    # direct usdt

    if "USDT" in text:

        bot.send_message(m.chat.id, full_analysis(text))



# =========================

# START BOT

# =========================

threading.Thread(target=scanner, daemon=True).start()

bot.polling()
