import requests
import pandas as pd
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

def send_telegram_alert(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "Markdown"}
    try:
        requests.post(url, data=data)
    except:
        pass

def log_trade(symbol, action, price, target_price=None, reason="", profit_percent=None):
    log = {
        'timestamp': pd.Timestamp.now(),
        'symbol': symbol,
        'action': action,
        'price': price,
        'target_price': target_price,
        'profit_percent': profit_percent,
        'reason': reason
    }
    df = pd.DataFrame([log])
    df.to_csv('trades_log.csv', mode='a', header=not pd.io.common.file_exists('trades_log.csv'), index=False)

def load_halal_coins():
    try:
        df = pd.read_csv('halal_coins.csv')
        return df[df['symbol'].str.endswith('/USDT')]['symbol'].tolist()
    except:
        return [
            'BTC/USDT', 'ETH/USDT', 'ADA/USDT', 'XRP/USDT', 'DOT/USDT', 'SOL/USDT',
            'AVAX/USDT', 'MATIC/USDT', 'LTC/USDT', 'XLM/USDT', 'ATOM/USDT', 'LINK/USDT',
            'UNI/USDT', 'BNB/USDT', 'FIL/USDT', 'NEAR/USDT', 'ALGO/USDT', 'ICP/USDT',
            'VET/USDT', 'EGLD/USDT', 'APT/USDT', 'ARB/USDT', 'OP/USDT', 'TIA/USDT',
            'SEI/USDT', 'RNDR/USDT'
        ]
