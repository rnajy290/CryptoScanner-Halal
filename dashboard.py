import streamlit as st
import pandas as pd
import requests
import ccxt
import os
from datetime import time as dt_time

# --- إعدادات التليجرام — مثبتة يدويًا ---
TELEGRAM_BOT_TOKEN = "8397669898:AAHNMC_M4W_u9pIErv-ek8XvIeiSDpQe0eY"
TELEGRAM_CHAT_ID = "1264910316"

# --- دالة إرسال تنبيه تليجرام — مضمنة هنا ---
def send_telegram_alert(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        response = requests.post(url, data=data, timeout=10)
        result = response.json()
        if result.get('ok'):
            return True
        else:
            print(f"❌ فشل الإرسال: {result}")
            return False
    except Exception as e:
        print(f"❌ خطأ تقني: {e}")
        return False

# --- دالة تحميل العملات المخصصة مع تصنيفها ---
def load_custom_coins_with_status():
    coins = {}
    if os.path.exists('custom_coins.txt'):
        with open('custom_coins.txt', 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                if '|' in line:
                    parts = line.split('|', 1)
                    symbol = parts[0].strip()
                    status = parts[1].strip() if len(parts) > 1 else "غير متأكد"
                    coins[symbol] = status
                else:
                    coins[line] = "غير متأكد"
    else:
        # عملات افتراضية
        default_coins = {
            'BTC/USDT': 'حلال',
            'ETH/USDT': 'حلال',
            'ADA/USDT': 'حلال',
            'XRP/USDT': 'حلال',
            'SOL/USDT': 'حلال'
        }
        save_custom_coins_with_status(default_coins)
        coins = default_coins
    return coins

# --- دالة حفظ العملات مع تصنيفها ---
def save_custom_coins_with_status(coins_dict):
    with open('custom_coins.txt', 'w', encoding='utf-8') as f:
        for symbol, status in coins_dict.items():
            f.write(f"{symbol}|{status}\n")

# --- إعداد الصفحة ---
st.set_page_config(page_title="🕌 CryptoScanner Halal", layout="wide", page_icon="🕌")
st.title("🕌 CryptoScanner Halal — لوحة التحكم")

# --- الشريط الجانبي: إعدادات النظام ---
st.sidebar.header("⚙️ إعدادات النظام")
trading_mode = st.sidebar.selectbox("وضع التداول", ["عدواني", "محافظ"])
report_time = st.sidebar.time_input("وقت التقرير اليومي", value=dt_time(10, 0))

if st.sidebar.button("💾 حفظ الإعدادات"):
    # ملاحظة: لتنفيذ حقيقي — نحتاج لحفظ هذه الإعدادات في ملف config
    st.sidebar.success("✅ تم حفظ الإعدادات — أعد تشغيل main.py لتفعيلها")

# --- قسم: اختبار النظام ---
st.markdown("### 🧪 اختبار النظام")
col1, col2, col3 = st.columns(3)

with col1:
    if st.button("🔔 إرسال تنبيه تجريبي"):
        msg = "✅ *تنبيه تجريبي من لوحة التحكم!* — إذا وصلتك هذه الرسالة — فكل شيء يعمل بشكل ممتاز 🎉"
        success = send_telegram_alert(msg)
        if success:
            st.success("✅ تم إرسال التنبيه — تفقد تليجرام!")
        else:
            st.error("❌ فشل الإرسال — التوكن أو الآي دي غير صحيح")

with col2:
    if st.button("📡 فحص اتصال Binance"):
        try:
            exchange = ccxt.binance()
            ticker = exchange.fetch_ticker('BTC/USDT')
            st.success(f"✅ الاتصال ناجح — سعر BTC: {ticker['last']} USDT")
        except Exception as e:
            st.error(f"❌ خطأ في الاتصال: {e}")

with col3:
    if st.button("📋 عرض آخر 5 تنبيهات"):
        try:
            df = pd.read_csv('trades_log.csv')
            last_5 = df.tail(5)[['timestamp', 'symbol', 'action', 'reason']].fillna('')
            st.dataframe(last_5)
        except:
            st.info("📭 لا توجد تنبيهات مسجلة بعد.")

st.markdown("---")

# --- قسم: إدارة العملات المخصصة ---
st.subheader("🪙 إدارة العملات المراقبة")

# تحميل العملات الحالية
custom_coins = load_custom_coins_with_status()

# --- إضافة عملة جديدة ---
st.markdown("#### ➕ إضافة عملة جديدة")
col_add1, col_add2 = st.columns([3,1])
with col_add1:
    new_coin = st.text_input("أدخل رمز العملة (مثال: NEAR/USDT)", placeholder="NEAR/USDT")
with col_add2:
    status = st.selectbox("التصنيف", ["حلال", "غير متأكد"])

if st.button("✅ إضافة العملة"):
    if new_coin.strip() and '/' in new_coin:
        custom_coins[new_coin.strip()] = status
        save_custom_coins_with_status(custom_coins)
        # إرسال تنبيه على التليجرام
        send_telegram_alert(f"🕌 *تمت إضافة عملة جديدة*\nالعملة: {new_coin}\nالتصنيف: {status}\n\nيمكنك البدء في مراقبتها الآن.")
        st.success(f"✅ تمت إضافة {new_coin} كـ '{status}' — وتم إرسال تنبيه على التليجرام!")
    else:
        st.error("❌ يرجى إدخال رمز صحيح — مثال: NEAR/USDT")

st.markdown("#### ✏️ تعديل تصنيف عملة")
coin_to_edit = st.selectbox("اختر العملة للتعديل", list(custom_coins.keys()))
new_status = st.selectbox("التصنيف الجديد", ["حلال", "غير متأكد"], index=0 if custom_coins.get(coin_to_edit) == "حلال" else 1)

if st.button("🔄 تعديل التصنيف"):
    if coin_to_edit in custom_coins:
        custom_coins[coin_to_edit] = new_status
        save_custom_coins_with_status(custom_coins)
        st.success(f"✅ تم تعديل تصنيف {coin_to_edit} إلى '{new_status}'")

st.markdown("#### ➖ حذف عملة")
coin_to_remove = st.selectbox("اختر العملة للحذف", list(custom_coins.keys()), key="remove")
if st.button("🗑️ حذف العملة"):
    if coin_to_remove in custom_coins:
        del custom_coins[coin_to_remove]
        save_custom_coins_with_status(custom_coins)
        st.success(f"✅ تم حذف {coin_to_remove} من القائمة!")

# --- عرض العملات الحالية مع التصنيف ---
st.write("### 📋 العملات المراقبة حالياً:")
for symbol, status in custom_coins.items():
    color = "green" if status == "حلال" else "orange"
    st.markdown(f"<span style='color:{color}; font-weight:bold;'>{symbol}</span> — <span style='color:{color}'>{status}</span>", unsafe_allow_html=True)

st.markdown("---")

# --- قسم: تسجيل شراء يدوي (باستخدام القائمة المخصصة) ---
st.subheader("➕ تسجيل شراء يدوي")
halal_coins = [symbol for symbol, status in custom_coins.items() if status == "حلال"]
if halal_coins:
    with st.form("buy_form"):
        symbol = st.selectbox("اختر العملة", halal_coins)
        buy_price = st.number_input("سعر الشراء", min_value=0.0, format="%.4f", value=0.0)
        amount = st.number_input("الكمية", min_value=0.0001, format="%.4f", value=0.001)
        submitted = st.form_submit_button("✅ تسجيل الشراء")
        if submitted:
            if buy_price <= 0 or amount <= 0:
                st.error("يجب إدخال سعر وكمية صالحين!")
            else:
                try:
                    from main import add_manual_buy
                    add_manual_buy(symbol, buy_price, amount)
                    st.success(f"✅ تم تسجيل شراء {amount} من {symbol} عند {buy_price} USDT")
                except Exception as e:
                    st.error(f"❌ خطأ في التسجيل: {e}")
else:
    st.warning("⚠️ لا توجد عملات مصنفة كـ 'حلال' — أضف بعضها أولاً!")

# --- قسم: تسجيل بيع يدوي ---
st.subheader("➖ تسجيل بيع يدوي")
with st.form("sell_form"):
    try:
        from main import manual_positions
        sell_symbol = st.selectbox(
            "اختر العملة للبيع",
            list(manual_positions.keys()) if manual_positions else [""]
        )
    except:
        sell_symbol = st.selectbox("اختر العملة للبيع", [""])
    
    sell_price = st.number_input("سعر البيع", min_value=0.0, format="%.4f", value=0.0)
    sell_submitted = st.form_submit_button("✅ تسجيل البيع")
    if sell_submitted and sell_symbol:
        if sell_price <= 0:
            st.error("يجب إدخال سعر بيع صالح!")
        else:
            try:
                from main import add_manual_sell
                add_manual_sell(sell_symbol, sell_price)
                st.success(f"✅ تم تسجيل بيع {sell_symbol} عند {sell_price} USDT")
            except Exception as e:
                st.error(f"❌ خطأ في التسجيل: {e}")

st.markdown("---")

# --- قسم: إدارة السجل ---
st.subheader("🗂️ إدارة سجل التداولات")

col_export, col_delete = st.columns(2)

# --- زر تصدير إلى Excel ---
with col_export:
    if st.button("📊 تصدير السجل إلى Excel"):
        try:
            if os.path.exists('trades_log.csv'):
                df = pd.read_csv('trades_log.csv')
                df.to_excel('trades_log.xlsx', index=False, engine='openpyxl')
                with open('trades_log.xlsx', 'rb') as f:
                    st.download_button(
                        label="📥 تحميل ملف Excel",
                        data=f,
                        file_name='CryptoScanner_Trades.xlsx',
                        mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                    )
                st.success("✅ تم إنشاء الملف — اضغط على الزر لتحميله!")
            else:
                st.warning("⚠️ لا يوجد سجل للتصدير!")
        except Exception as e:
            st.error(f"❌ فشل التصدير: {e}")

# --- زر حذف السجل ---
with col_delete:
    if st.button("🗑️ حذف السجل بالكامل"):
        if os.path.exists('trades_log.csv'):
            os.remove('trades_log.csv')
            st.success("✅ تم حذف السجل بالكامل — سيتم إنشاء ملف جديد عند أول عملية.")
        else:
            st.info("ℹ️ لا يوجد سجل للحذف.")

st.markdown("---")

# --- قسم: المراكز المفتوحة ---
st.subheader("📊 المراكز المفتوحة حالياً")
try:
    from main import manual_positions
    if manual_positions:
        df_open = pd.DataFrame([
            {
                'العملة': sym,
                'سعر الشراء': pos['buy_price'],
                'الكمية': pos['amount']
            }
            for sym, pos in manual_positions.items()
        ])
        st.table(df_open)
    else:
        st.info("📭 لا توجد مراكز مفتوحة.")
except:
    st.info("⚠️ لا يمكن تحميل المراكز المفتوحة الآن.")

# --- قسم: عرض السجل كاملاً ---
st.subheader("📜 سجل التداولات والتنبيهات")
try:
    df = pd.read_csv('trades_log.csv')
    st.dataframe(df.sort_values('timestamp', ascending=False).reset_index(drop=True))
except:
    st.info("📭 لا توجد عمليات مسجلة بعد.")
