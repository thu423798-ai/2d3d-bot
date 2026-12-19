import re
import os
import json
import threading
from itertools import permutations, product
from flask import Flask
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters, ContextTypes

BOT_TOKEN = "9155255909:AAG9OBZkKd87JrRtHCVSp5RFo4QIT04pMXs"
FORWARD_CHAT_ID = -1005778848050
LEDGER_FILE = "ledger_v13.json"

web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "U Aung 2D 3D Bot (V13) is running 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    web_app.run(host="0.0.0.0", port=port)

def load_data():
    default_data = {
        "forward_id": FORWARD_CHAT_ID,
        "za_2d": 80,
        "comm_2d": 10,
        "za_3d": 500,
        "comm_3d": 20,
        "win_num": None,
        "total_2d": 0,
        "total_3d": 0,
        "users": {}
    }
    if os.path.exists(LEDGER_FILE):
        try:
            with open(LEDGER_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                default_data.update(saved)
        except:
            pass
    return default_data

def save_data(data):
    with open(LEDGER_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

def get_pos_bets(digits, mode, amt):
    res = {}
    def add(k, v):
        res[k] = res.get(k, 0) + v

    if mode == 'pat':
        for d in digits:
            for i in "0123456789":
                if i != d:
                    add(f"{d}{i}", amt)
                    add(f"{i}{d}", amt)
            add(f"{d}{d}", amt)
    elif mode == 'patpuu':
        for d in digits:
            for i in "0123456789":
                add(f"{d}{i}", amt)
                if d != i:
                    add(f"{i}{d}", amt)
    elif mode == 'head':
        for d in digits:
            for i in "0123456789":
                add(f"{d}{i}", amt)
    elif mode == 'tail':
        for d in digits:
            for i in "0123456789":
                add(f"{i}{d}", amt)
    elif mode == 'bk':
        for d in digits:
            target = int(d)
            for a in range(10):
                for b in range(10):
                    if (a + b) % 10 == target:
                        add(f"{a}{b}", amt)
    return res

def expand_single_segment(seg: str):
    raw = seg.strip()
    if not raw:
        return {}

    bets_map = {}
    def add_bet(num_str, amount):
        bets_map[num_str] = bets_map.get(num_str, 0) + amount

    # 3D ခွေပူး
    m_3d_khapuu = re.search(r'(\d+)\s*(?:3d|3D)\s*(?:ခွေပူး|ခပူး|အခွေပူး|ခပ)\s*(\d+)', raw)
    if m_3d_khapuu:
        digits = set(m_3d_khapuu.group(1))
        amt = int(m_3d_khapuu.group(2))
        for p in product(digits, repeat=3):
            add_bet(''.join(p), amt)
        return bets_map

    # 3D အခွေ
    m_3d_kway = re.search(r'(\d+)\s*(?:3d|3D)\s*(?:အခွေ|ခွေ|ခ)\s*(\d+)', raw)
    if m_3d_kway:
        digits = set(m_3d_kway.group(1))
        amt = int(m_3d_kway.group(2))
        for p in permutations(digits, 3):
            add_bet(''.join(p), amt)
        return bets_map

    # 3D ထိပ် / အလယ် / ပိတ် / ဘရိတ်
    m_3d_pos = re.search(r'([\d\s/]+?)\s*(?:3d|3D)\s*(?:ထိပ်|အလယ်|ပိတ်|နောက်|ဘရိတ်|bk|BK|Bk|by|BY|By|ဘ|b|B)\s*(\d+)', raw)
    if m_3d_pos:
        digits = set(re.sub(r'[\s/]+', '', m_3d_pos.group(1)))
        amt = int(m_3d_pos.group(2))
        if 'ထိပ်' in raw:
            for d in digits:
                for p in product("0123456789", repeat=2):
                    add_bet(f"{d}{''.join(p)}", amt)
        elif 'အလယ်' in raw:
            for d in digits:
                for a in "0123456789":
                    for c in "0123456789":
                        add_bet(f"{a}{d}{c}", amt)
        elif any(w in raw for w in ['ပိတ်', 'နောက်']):
            for d in digits:
                for p in product("0123456789", repeat=2):
                    add_bet(f"{''.join(p)}{d}", amt)
        else:
            for d in digits:
                target = int(d)
                for p in product(range(10), repeat=3):
                    if sum(p) % 10 == target:
                        add_bet(f"{p[0]}{p[1]}{p[2]}", amt)
        return bets_map

    # ကပ် / အကပ်
    m_kat = re.search(r'(\d+)\s*[/\\]\s*(\d+)\s*(?:အကပ်|ကပ်)\s*(r|R)?\s*(\d+)', raw)
    if m_kat:
        d1, d2 = set(m_kat.group(1)), set(m_kat.group(2))
        is_r = bool(m_kat.group(3))
        amt = int(m_kat.group(4))
        for a in d1:
            for b in d2:
                add_bet(f"{a}{b}", amt)
                if is_r:
                    add_bet(f"{b}{a}", amt)
        return bets_map

    # ခွေ + ပူး ဈေးခွဲ
    m_kway_puu = re.search(r'(\d+)\s*(?:ခွေ|ခ)\s*(\d+)\s*(?:အပူး|ပူး)\s*(\d+)', raw)
    if m_kway_puu:
        digits = set(m_kway_puu.group(1))
        amt_kway, amt_puu = int(m_kway_puu.group(2)), int(m_kway_puu.group(3))
        for a in digits:
            for b in digits:
                add_bet(f"{a}{b}", amt_puu if a == b else amt_kway)
        return bets_map

    # ခွေပူး / ခပ
    m_khapuu = re.search(r'(\d+)\s*(?:ခွေပူး|ခပူး|အခွေပူး|ခပ)\s*(\d+)', raw)
    if m_khapuu:
        digits = set(m_khapuu.group(1))
        amt = int(m_khapuu.group(2))
        for a in digits:
            for b in digits:
                add_bet(f"{a}{b}", amt)
        return bets_map

    # ရိုးရိုး အခွေ / ခ
    m_kway = re.search(r'(\d+)\s*(?:အခွေ|ခွေ|ခ)\s*(\d+)', raw)
    if m_kway:
        digits = set(m_kway.group(1))
        amt = int(m_kway.group(2))
        for a in digits:
            for b in digits:
                if a != b:
                    add_bet(f"{a}{b}", amt)
        return bets_map

    clean = re.sub(r'[/\\=\-.,]+', ' ', raw).strip()

    # ပတ်သီး + ဘရိတ် တွဲရေးခြင်း (ဥပမာ- 20bybk100, 20ပတ်bk100, 20ပါbk100)
    m_pat_bk = re.search(r'([\d\s]+?)\s*(?:by|BY|By|ပတ်သီး|ပတ်|အပါ|ပါ)\s*(?:bk|BK|Bk|ဘရိတ်|ဘ)\s*(\d+)', clean)
    if m_pat_bk:
        digits = set(re.sub(r'\s+', '', m_pat_bk.group(1)))
        amt = int(m_pat_bk.group(2))
        for k, v in get_pos_bets(digits, 'pat', amt).items():
            add_bet(k, v)
        for k, v in get_pos_bets(digits, 'bk', amt).items():
            add_bet(k, v)
        return bets_map

    # ပါဝါ /1bk 100 ကဲ့သို့ အထူးအတွဲ + ထိပ်/ပိတ်/ဘရိတ် တွဲရေးခြင်း
    m_combo_sp = re.search(r'(ညီအကို|အကိုညီ|ညီကို|ပါဝါ|နက္ခတ်|အပူး|ပူး|ပါ|န|ပ)\s+(\d+)\s*(?:ထိပ်|နောက်|ပိတ်|ဘရိတ်|bk|BK|Bk|by|BY|By|ဘ|b|B)\s*(\d+)', clean)
    if m_combo_sp:
        kw = m_combo_sp.group(1)
        digits = set(m_combo_sp.group(2))
        amt = int(m_combo_sp.group(3))
        if kw in ['ညီအကို', 'အကိုညီ', 'ညီကို']:
            items = ["01","10","12","21","23","32","34","43","45","54","56","65","67","76","78","87","89","98","90","09"]
        elif kw in ['ပါဝါ', 'ပါ']:
            items = ["05","50","16","61","27","72","38","83","49","94"]
        elif kw in ['နက္ခတ်', 'န']:
            items = ["07","70","18","81","24","42","35","53","69","96"]
        else:
            items = ["00","11","22","33","44","55","66","77","88","99"]
        for it in items:
            add_bet(it, amt)

        mode = 'head' if 'ထိပ်' in clean else ('tail' if any(w in clean for w in ['နောက်', 'ပိတ်']) else 'bk')
        for k, v in get_pos_bets(digits, mode, amt).items():
            add_bet(k, v)
        return bets_map

    # စုံစုံ / မမ / စုံမ / မစုံ
    special_25 = re.findall(r'(စုံစုံ|စုံမ|မစုံ|စစ|မမ|စမ|မစ)', clean)
    if special_25:
        nums = re.findall(r'\d+', clean)
        if nums:
            amt = int(nums[-1])
            is_r = bool(re.search(r'[rR]', clean))
            evens, odds = "02468", "13579"
            for kw in special_25:
                if kw in ['စုံစုံ', 'စစ']:
                    pairs = [a+b for a in evens for b in evens]
                elif kw == 'မမ':
                    pairs = [a+b for a in odds for b in odds]
                elif kw in ['စုံမ', 'စမ']:
                    pairs = [a+b for a in evens for b in odds]
                else:
                    pairs = [a+b for a in odds for b in evens]
                for p in pairs:
                    add_bet(p, amt)
                    if is_r:
                        add_bet(p[::-1], amt)
            return bets_map

    # ပတ်ပူး / ပါပူး
    m_patpuu = re.search(r'([\d\s]+?)\s*(?:ပတ်ပူး|အပတ်ပူး|ပါပူး|အပါပူး)\s*(\d+)', clean)
    if m_patpuu:
        digits = set(re.sub(r'\s+', '', m_patpuu.group(1)))
        amt = int(m_patpuu.group(2))
        return get_pos_bets(digits, 'patpuu', amt)

    # 123ထိပ်200, 123ပိတ်200, 123bk200, 123ပတ်200, 123by200
    m_pos = re.search(r'([\d\s]+?)\s*(?:အပါ|ပါ|ပတ်သီး|ပတ်|အပတ်|ထိပ်|နောက်|ပိတ်|ဘရိတ်|bk|BK|Bk|by|BY|By|ဘ|b|B)\s*(\d+)', clean)
    if m_pos:
        digits = set(re.sub(r'\s+', '', m_pos.group(1)))
        amt = int(m_pos.group(2))
        if any(w in clean for w in ['အပါ', 'ပတ်', 'အပတ်']) or (re.search(r'\d\s*ပါ\s*\d+', clean)):
            return get_pos_bets(digits, 'pat', amt)
        elif 'ထိပ်' in clean:
            return get_pos_bets(digits, 'head', amt)
        elif any(w in clean for w in ['နောက်', 'ပိတ်']):
            return get_pos_bets(digits, 'tail', amt)
        else:
            return get_pos_bets(digits, 'bk', amt)

    # ညီအကို / ပါဝါ / နက္ခတ် / အပူး
    special_10_list = re.findall(r'(?:^|\s)(ညီအကို|အကိုညီ|ညီကို|ပါဝါ|နက္ခတ်|အပူး|ပူး|ပါ|န|ပ)(?=\s|\d|[rR]|$)', clean)
    if special_10_list:
        nums = re.findall(r'\d+', clean)
        if nums:
            amt = int(nums[-1])
            for kw in special_10_list:
                if kw in ['ညီအကို', 'အကိုညီ', 'ညီကို']:
                    items = ["01","10","12","21","23","32","34","43","45","54","56","65","67","76","78","87","89","98","90","09"]
                elif kw in ['ပါဝါ', 'ပါ']:
                    items = ["05","50","16","61","27","72","38","83","49","94"]
                elif kw in ['နက္ခတ်', 'န']:
                    items = ["07","70","18","81","24","42","35","53","69","96"]
                else:
                
