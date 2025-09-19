import ccxt
import pandas as pd
import ta
import time
import requests
from datetime import datetime, time as dt_time
import os
from dotenv import load_dotenv

# --- تحميل .env ---
load_dotenv()

# --- الإعدادات الثابتة ---
API_KEY = os.getenv('BINANCE_API_KEY')
API_SECRET = os.getenv('BINANCE_API_SECRET')
TAKE_PROFIT_PERCENT = 5.0
STOP_LOSS_PERCENT = 1.5
TELEGRAM_BOT_TOKEN = "8397669898:AAHNMC_M4W_u9pIErv-ek8XvIeiSDpQe0eY"
TELEGRAM_CHAT_ID = "1264910316"

# --- إعدادات التداول ---
TRADING_MODE = "عدواني"  # "عدواني" أو "محافظ"
DAILY_REPORT_TIME = "10:00"  # وقت إرسال التقرير اليومي (بتوقيت جهازك)

# --- دالة إرسال التليجرام ---
def send_telegram_alert(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        response = requests.post(url, data=data, timeout=10)
        return response.json().get('ok', False)
    except:
        return False

# --- إعداد البورصة ---
exchange = ccxt.binance({
    'apiKey': API_KEY,
    'secret': API_SECRET,
    'options': {'defaultType': 'spot'},
    'enableRateLimit': True,
})

# --- دالة تحميل العملات مع التصنيف ---
def load_custom_coins_with_status():
    coins = {}
    if os.path.exists('custom_coins.txt'):
        with open('custom_coins.txt', 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line: continue
                if '|' in line:
                    symbol, status = line.split('|', 1)
                    coins[symbol.strip()] = status.strip()
                else:
                    coins[line] = "غير متأكد"
    else:
        default_coins = {'BTC/USDT': 'حلال', 'ETH/USDT': 'حلال'}
        save_custom_coins_with_status(default_coins)
        coins = default_coins
    return coins

def save_custom_coins_with_status(coins_dict):
    with open('custom_coins.txt', 'w', encoding='utf-8') as f:
        for symbol, status in coins_dict.items():
            f.write(f"{symbol}|{status}\n")

# --- المتغيرات العالمية ---
manual_positions = {}
last_daily_report = None

# --- دالة حساب المؤشرات المتقدمة ---
def calculate_advanced_indicators(df):
    try:
        # المؤشرات الأساسية
        df['rsi'] = ta.momentum.RSIIndicator(df['close'], window=14).rsi()
        macd = ta.trend.MACD(df['close'])
        df['macd'] = macd.macd()
        df['macd_signal'] = macd.macd_signal()
        df['ema9'] = ta.trend.EMAIndicator(df['close'], window=9).ema_indicator()
        df['ema21'] = ta.trend.EMAIndicator(df['close'], window=21).ema_indicator()
        bb = ta.volatility.BollingerBands(df['close'])
        df['bb_lower'] = bb.bollinger_lband()
        df['volume_ma'] = df['volume'].rolling(20).mean()
        
        # ✅ Stochastic RSI
        stoch_rsi = ta.momentum.StochRSIIndicator(df['close'])
        df['stoch_rsi_k'] = stoch_rsi.stoch_rsi_k()
        df['stoch_rsi_d'] = stoch_rsi.stoch_rsi_d()
        
        # ✅ Ichimoku Cloud
        ichimoku = ta.trend.IchimokuIndicator(df['high'], df['low'])
        df['ichimoku_a'] = ichimoku.ichimoku_a()
        df['ichimoku_b'] = ichimoku.ichimoku_b()
        df['ichimoku_base'] = ichimoku.ichimoku_base_line()
        df['ichimoku_conversion'] = ichimoku.ichimoku_conversion_line()
        
        return df
    except Exception as e:
        print(f"❌ خطأ في حساب المؤشرات المتقدمة: {e}")
        return df

# --- دالة فحص إشارة الشراء (محدثة) ---
def check_buy_signal(df):
    if df is None or len(df) < 50:
        return 0, []

    last = df.iloc[-1]
    prev = df.iloc[-2]
    score = 0
    reasons = []

    # المؤشرات الأساسية
    if prev['rsi'] < 30 and last['rsi'] > 30: 
        score += 1; reasons.append("RSI_صاعد")
    if prev['macd'] < prev['macd_signal'] and last['macd'] > last['macd_signal']: 
        score += 1; reasons.append("MACD_تقاطع")
    if last['ema9'] > last['ema21'] and last['close'] > last['ema9']: 
        score += 1; reasons.append("EMA_صاعد")
    if prev['close'] <= prev['bb_lower'] and last['close'] > last['bb_lower']: 
        score += 1; reasons.append("بولينجر_ارتداد")
    if last['volume'] > last['volume_ma'] * 1.5: 
        score += 1; reasons.append("حجم_مرتفع")

    # ✅ Stochastic RSI
    if prev['stoch_rsi_k'] < 0.2 and last['stoch_rsi_k'] > last['stoch_rsi_d']:
        score += 1; reasons.append("StochRSI_صاعد")

    # ✅ Ichimoku Cloud
    if (last['close'] > last['ichimoku_a'] and 
        last['close'] > last['ichimoku_b'] and
        last['ichimoku_conversion'] > last['ichimoku_base']):
        score += 1; reasons.append("Ichimoku_صاعد")

    # ✅ تعديل العتبة حسب الوضع
    if TRADING_MODE == "عدواني":
        min_score = 3  # يحتاج 3 مؤشرات فقط
    else:
        min_score = 4  # يحتاج 4 مؤشرات على الأقل

    return score if score >= min_score else 0, reasons

# --- دالة التحليل متعدد الأطر ---
def multi_timeframe_analysis(symbol):
    timeframes = ['15m', '1h', '4h'] if TRADING_MODE == "عدواني" else ['1h', '4h', '1d']
    total_score = 0
    all_reasons = []
    valid_timeframes = 0

    for tf in timeframes:
        try:
            ohlcv = exchange.fetch_ohlcv(symbol, tf, limit=100)
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df = calculate_advanced_indicators(df)
            score, reasons = check_buy_signal(df)
            if score > 0:
                total_score += score
                all_reasons.extend(reasons)
                valid_timeframes += 1
        except:
            continue

    min_timeframes = 1 if TRADING_MODE == "عدواني" else 2
    if valid_timeframes >= min_timeframes and total_score >= (4 if TRADING_MODE == "عدواني" else 6):
        return True, list(set(all_reasons))
    return False, []

# --- دالة إرسال تنبيه شراء ---
def execute_buy_alert(symbol, reasons):
    try:
        ticker = exchange.fetch_ticker(symbol)
        price = ticker['last']
        reason_str = " | ".join(reasons)
        msg = f"🕌 *تنبيه شراء {'عدواني' if TRADING_MODE == 'عدواني' else 'محافظ'}*\nالعملة: {symbol}\nالسعر: {price} USDT\nالأسباب: {reason_str}\n\n✅ قم بالشراء يدويًا إذا رغبت."
        if send_telegram_alert(msg):
            print(f"✅ [تم الإرسال] — {symbol} عند {price}")
        else:
            print(f"❌ [فشل الإرسال] — {symbol}")
    except Exception as e:
        print(f"❌ خطأ في execute_buy_alert: {e}")

# --- دالة التقرير اليومي ---
def send_daily_report():
    global last_daily_report
    now = datetime.now().strftime("%Y-%m-%d")
    if last_daily_report == now:
        return

    try:
        custom_coins = load_custom_coins_with_status()
        halal_coins = [s for s, status in custom_coins.items() if status == "حلال"]
        
        opportunities = []
        for symbol in halal_coins:
            is_buy, reasons = multi_timeframe_analysis(symbol)
            if is_buy:
                ticker = exchange.fetch_ticker(symbol)
                opportunities.append({
                    'symbol': symbol,
                    'price': ticker['last'],
                    'reasons': reasons,
                    'score': len(reasons)
                })

        if opportunities:
            opportunities.sort(key=lambda x: x['score'], reverse=True)
            top_3 = opportunities[:3]
            
            msg = "📊 *التقرير اليومي — أفضل 3 فرص للصعود*\n\n"
            for i, opp in enumerate(top_3, 1):
                msg += f"{i}. {opp['symbol']} — السعر: {opp['price']}\n"
                msg += f"   الأسباب: {' | '.join(opp['reasons'][:3])}\n\n"
            
            send_telegram_alert(msg)
            last_daily_report = now
            print("✅ تم إرسال التقرير اليومي")
    except Exception as e:
        print(f"❌ خطأ في التقرير اليومي: {e}")

# --- دالة المسح الرئيسية ---
def scan_market():
    print(f"\n=== 🌅 بدء المسح في {datetime.now()} ===")
    
    # ✅ إرسال التقرير اليومي في الوقت المحدد
    current_time = datetime.now().strftime("%H:%M")
    if current_time == DAILY_REPORT_TIME.split()[0]:
        send_daily_report()

    custom_coins = load_custom_coins_with_status()
    halal_coins = [s for s, status in custom_coins.items() if status == "حلال"]

    for symbol in halal_coins:
        is_buy, reasons = multi_timeframe_analysis(symbol)
        status = "✅ مؤهلة" if is_buy else "❌ غير مؤهلة"
        print(f"🔍 [تحليل] {symbol} — {status} — الأسباب: {reasons}")
        if is_buy:
            execute_buy_alert(symbol, reasons)

# --- دوال التداول اليدوي (مطلوبة للـ Dashboard) ---
def add_manual_buy(symbol, buy_price, amount):
    global manual_positions
    manual_positions[symbol] = {'buy_price': buy_price, 'amount': amount}
    print(f"✅ تم تسجيل شراء يدوي لـ {symbol} عند {buy_price}")

def add_manual_sell(symbol, sell_price):
    global manual_positions
    if symbol in manual_positions:
        buy_price = manual_positions[symbol]['buy_price']
        profit_percent = (sell_price - buy_price) / buy_price * 100
        del manual_positions[symbol]
        print(f"✅ تم تسجيل بيع يدوي لـ {symbol} عند {sell_price} — ربح: {profit_percent:.2f}%")

# --- التشغيل الرئيسي ---
if __name__ == "__main__":
    print(f"🕌 CryptoScanner Halal — الوضع: {TRADING_MODE}")
    print(f"⏰ التقرير اليومي يُرسل في: {DAILY_REPORT_TIME}")
    send_telegram_alert(f"🚀 *تم تشغيل CryptoScanner Halal*\nالوضع: {TRADING_MODE}\nالتقرير اليومي في: {DAILY_REPORT_TIME}")

    while True:
        scan_market()
        
        # مراقبة الربح/الخسارة
        try:
            for symbol in list(manual_positions.keys()):
                ticker = exchange.fetch_ticker(symbol)
                current_price = ticker['last']
                buy_price = manual_positions[symbol]['buy_price']
                change_percent = (current_price - buy_price) / buy_price * 100
                
                if change_percent >= TAKE_PROFIT_PERCENT:
                    msg = f"🕌 *تنبيه ربح*\nالعملة: {symbol}\nسعر الشراء: {buy_price}\nالسعر الحالي: {current_price}\nالربح: {change_percent:.2f}%"
                    send_telegram_alert(msg)
                elif change_percent <= -STOP_LOSS_PERCENT:
                    msg = f"🕌 *تنبيه خسارة*\nالعملة: {symbol}\nسعر الشراء: {buy_price}\nالسعر الحالي: {current_price}\nالخسارة: {change_percent:.2f}%"
                    send_telegram_alert(msg)
        except:
            pass
            
        time.sleep(300)
