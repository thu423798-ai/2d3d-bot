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
LEDGER_FILE = "ledger_v12.json"

web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "U Aung 2D 3D Bot (V12) is running 24/7!"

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
        for d in digits:
            for i in "0123456789":
                add_bet(f"{d}{i}", amt)
                if d != i:
                    add_bet(f"{i}{d}", amt)
        return bets_map

    # 123ထိပ်200, 123ပိတ်200, 123bk200, 123ပတ်200, 123by200
    m_pos = re.search(r'([\d\s]+?)\s*(?:အပါ|ပါ|ပတ်သီး|ပတ်|အပတ်|ထိပ်|နောက်|ပိတ်|ဘရိတ်|bk|BK|Bk|by|BY|By|ဘ|b|B)\s*(\d+)', clean)
    if m_pos:
        digits = set(re.sub(r'\s+', '', m_pos.group(1)))
        amt = int(m_pos.group(2))
        if any(w in clean for w in ['အပါ', 'ပတ်', 'အပတ်']) or (re.search(r'\d\s*ပါ\s*\d+', clean)):
            for d in digits:
                for i in "0123456789":
                    if i != d:
                        add_bet(f"{d}{i}", amt)
                        add_bet(f"{i}{d}", amt)
                add_bet(f"{d}{d}", amt)
        elif 'ထိပ်' in clean:
            for d in digits:
                for i in "0123456789":
                    add_bet(f"{d}{i}", amt)
        elif any(w in clean for w in ['နောက်', 'ပိတ်']):
            for d in digits:
                for i in "0123456789":
                    add_bet(f"{i}{d}", amt)
        else:
            for d in digits:
                target = int(d)
                for a in range(10):
                    for b in range(10):
                        if (a + b) % 10 == target:
                            add_bet(f"{a}{b}", amt)
        return bets_map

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
                    items = ["00","11","22","33","44","55","66","77","88","99"]
                for it in items:
                    add_bet(it, amt)
            return bets_map

    # ရိုးရိုး 2D / 3D နှင့် R (22.33R200 ကဲ့သို့ အပူး R ပါလျှင်လည်း ၂ ဆ တွက်မည်)
    is_r = bool(re.search(r'[rR]', clean))
    nums = re.findall(r'\d+', clean)
    if len(nums) >= 2:
        amt = int(nums[-1])
        bet_nums = [n for n in nums[:-1] if len(n) in [2, 3]]
        if bet_nums and amt >= 50:
            for bn in bet_nums:
                if is_r:
                    if len(bn) == 2 and bn[0] == bn[1]:
                        # အပူးဂဏန်း (ဥပမာ 22, 33) R ပါလျှင် ၂ ဆ တွက်မည်
                        add_bet(bn, amt * 2)
                    else:
                        perms = set(''.join(p) for p in permutations(bn))
                        for p in perms:
                            add_bet(p, amt)
                else:
                    add_bet(bn, amt)
            return bets_map

    return {}

def expand_line_bets(line: str):
    raw = line.strip()
    if not raw:
        return {}

    # အချိန်/စာရင်းချုပ် စာကြောင်းများ ကျော်မည်
    if re.search(r'(?i)\b(?:am|pm)\b|T\.\s*\d+|P\.\s*\d+', raw):
        return {}

    combined_line = {}
    def merge_map(m):
        for k, v in m.items():
            combined_line[k] = combined_line.get(k, 0) + v

    # ၁။ 10.200R100 သို့မဟုတ် 123.200.r100 ကဲ့သို့ ရှေ့ဂဏန်းတိုက်ရိုက်ဈေး + နောက် R ဈေး တွဲရေးခြင်း
    m_split_r = re.match(r'^(\d{2,3})[.\s]+(\d+)[.\s]*([rR])\s*(\d+)$', raw)
    if m_split_r:
        first_num = m_split_r.group(1)
        first_amt = int(m_split_r.group(2))
        r_amt = int(m_split_r.group(4))
        if first_amt >= 50 and r_amt >= 50:
            merge_map({first_num: first_amt})
            perms = set(''.join(p) for p in permutations(first_num))
            if len(first_num) == 2 and first_num[0] == first_num[1]:
                merge_map({first_num: r_amt * 2})
            else:
                for p in perms:
                    merge_map({p: r_amt})
            return combined_line

    # ၂။ တစ်ကြောင်းတည်း အမျိုးအစားစုံ တွဲရေးထားလျှင် အပိုင်းလိုက် ခွဲထုတ်တွက်ခြင်း
    # ဥပမာ- 123ထိပ်200 45ပိတ်100 10r200
    segments = re.findall(r'[^\s]+(?:\s+(?:3d|3D|အကပ်|ကပ်|အခွေ|ခွေ|ခ|ခွေပူး|ခပူး|ခပ|အပါ|ပါ|ပတ်သီး|ပတ်|ထိပ်|နောက်|ပိတ်|ဘရိတ်|bk|BK|Bk|by|BY|By|ဘ|r|R|\d+))*', raw)
    if len(segments) > 1:
        matched_any = False
        for seg in segments:
            res = expand_single_segment(seg)
            if res:
                merge_map(res)
                matched_any = True
        if matched_any:
            return combined_line

    return expand_single_segment(raw)

def parse_full_message(text: str):
    combined = {}
    for line in text.split('\n'):
        line_map = expand_line_bets(line)
        for num_str, amt in line_map.items():
            combined[num_str] = combined.get(num_str, 0) + amt

    total_2d = sum(amt for k, amt in combined.items() if len(k) == 2)
    total_3d = sum(amt for k, amt in combined.items() if len(k) == 3)
    # 22.33R200 ကဲ့သို့ အပူး R တွက်ချက်မှုတွင် ကွက်ရေ အမှန်ပေါ်စေရန်
    bets_2d = sum(1 for k in combined if len(k) == 2)
    bets_3d = sum(1 for k in combined if len(k) == 3)
    return combined, total_2d, total_3d, bets_2d, bets_3d

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    kb = [["/total", "/clear"], ["/rate 80 10", "/rate3d 500 20"]]
    reply_markup = ReplyKeyboardMarkup(kb, resize_keyboard=True)
    msg = (
        f"👋 **မင်္ဂလာပါ U Aung 2D 3D Bot မှ ကြိုဆိုပါသည်!**\n\n"
        f"⚙️ **2D သတ်မှတ်ချက်:** {data['za_2d']} ဇ | ကော်မရှင် {data['comm_2d']}%\n"
        f"⚙️ **3D သတ်မှတ်ချက်:** {data['za_3d']} ဇ | ကော်မရှင် {data['comm_3d']}%\n\n"
        f"📌 **အသုံးပြုနိုင်သော Command များ:**\n"
        f"• `/rate 80 15` ➔ 2D 80 ဇ၊ ကော်မရှင် 15% ပြောင်းရန်\n"
        f"• `/rate3d 500 20` ➔ 3D 500 ဇ၊ ကော်မရှင် 20% ပြောင်းရန်\n"
        f"• `/win 45` သို့မဟုတ် `/win 123` ➔ ပေါက်ဂဏန်း စစ်ရန်\n"
        f"• `/total` ➔ 2D/3D ကော်မရှင်နှင့် အလျော်အစား စာရင်းချုပ်\n"
        f"• `/clear` ➔ စာရင်းအဟောင်း ရှင်းလင်းရန်"
    )
    await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=reply_markup)

async def set_rate_2d(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("⚠️ ဥပမာ- `/rate 80 15` ဟု ရိုက်ပါ။", parse_mode="Markdown")
        return
    try:
        data = load_data()
        data["za_2d"] = int(context.args[0])
        data["comm_2d"] = float(context.args[1])
        save_data(data)
        await update.message.reply_text(f"✅ 2D ပြင်ဆင်ပြီး: **{data['za_2d']} ဇ | ကော်မရှင် {data['comm_2d']}%**", parse_mode="Markdown")
    except ValueError:
        await update.message.reply_text("⚠️ ဂဏန်းသီးသန့် ရိုက်ထည့်ပေးပါ။")

async def set_rate_3d(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("⚠️ ဥပမာ- `/rate3d 500 20` ဟု ရိုက်ပါ။", parse_mode="Markdown")
        return
    try:
        data = load_data()
        data["za_3d"] = int(context.args[0])
        data["comm_3d"] = float(context.args[1])
        save_data(data)
        await update.message.reply_text(f"✅ 3D ပြင်ဆင်ပြီး: **{data['za_3d']} ဇ | ကော်မရှင် {data['comm_3d']}%**", parse_mode="Markdown")
    except ValueError:
        await update.message.reply_text("⚠️ ဂဏန်းသီးသန့် ရိုက်ထည့်ပေးပါ။")

async def check_winner(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("⚠️ ပေါက်ဂဏန်း ထည့်ပေးပါ။ ဥပမာ- `/win 45` သို့မဟုတ် `/win 123`", parse_mode="Markdown")
        return
    win_num = context.args[0].strip()
    data = load_data()
    data["win_num"] = win_num
    save_data(data)

    za = data["za_3d"] if len(win_num) == 3 else data["za_2d"]
    label = "3D" if len(win_num) == 3 else "2D"
    winners_text = ""
    total_payout = 0

    for user, info in data["users"].items():
        win_amt = info["bets"].get(win_num, 0)
        if win_amt > 0:
            payout = win_amt * za
            total_payout += payout
            winners_text += f"🎉 **{user}**: {win_amt:,} × {za} = **{payout:,} ကျပ်**\n"

    if not winners_text:
        await update.message.reply_text(f"🔍 {label} ပေါက်ဂဏန်း **`{win_num}`** ကို ထိုးထားသူ မရှိပါ။", parse_mode="Markdown")
    else:
        msg = (
            f"🏆 **{label} ပေါက်သီးစာရင်း ({win_num} | {za} ဇ)**\n"
            f"──────────────\n"
            f"{winners_text}"
            f"──────────────\n"
            f"💸 စုစုပေါင်းလျော်ရမည့်ငွေ: **{total_payout:,} ကျပ်**"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

async def show_total_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    if data["total_2d"] == 0 and data["total_3d"] == 0:
        await update.message.reply_text("📊 လက်ရှိ မှတ်တမ်းတင်ထားသော စာရင်း မရှိသေးပါ။")
        return

    za_2d, comm_2d = data["za_2d"], data["comm_2d"] / 100.0
    za_3d, comm_3d = data["za_3d"], data["comm_3d"] / 100.0
    win_num = data.get("win_num")

    grand_after_comm = 0
    grand_payout = 0
    user_lines = ""

    for user, info in data["users"].items():
        b2 = info.get("bet_2d", 0)
        b3 = info.get("bet_3d", 0)
        net_in = int(b2 * (1 - comm_2d)) + int(b3 * (1 - comm_3d))

        u_win_amt = info["bets"].get(win_num, 0) if win_num else 0
        u_za = za_3d if (win_num and len(win_num) == 3) else za_2d
        u_payout = u_win_amt * u_za
        u_final = net_in - u_payout

        grand_after_comm += net_in
        grand_payout += u_payout

        status = f"ရရန် +{u_final:,}" if u_final >= 0 else f"ပေးရန် {u_final:,}"
        win_note = f" | ပေါက် {u_win_amt:,} ({u_payout:,})" if u_win_amt > 0 else ""
        user_lines += f"👤 **{user}**\n   • 2D: {b2:,} | 3D: {b3:,}\n   • ကော်နှုတ်ပြီး: {net_in:,}{win_note}\n   • ရှင်းတမ်း: **{status} ကျပ်**\n"

    net_profit = grand_after_comm - grand_payout
    win_header = f"🎯 ပေါက်ဂဏန်း: **{win_num}**\n" if win_num else "🎯 ပေါက်ဂဏန်း: _မထည့်ရသေး (/win ဂဏန်း)_\n"

    msg = (
        f"📊 **2D / 3D ကော်မရှင်နှင့် အလျော်အစား စာရင်းချုပ်**\n"
        f"{win_header}"
        f"──────────────\n"
        f"💰 2D စုစုပေါင်း: {data['total_2d']:,} ကျပ် (ကော် {data['comm_2d']}%)\n"
        f"🎲 3D စုစုပေါင်း: {data['total_3d']:,} ကျပ် (ကော် {data['comm_3d']}%)\n"
        f"📉 ကော်မရှင်နှုတ်ပြီး စုစုပေါင်း: {grand_after_comm:,} ကျပ်\n"
        f"💸 ပေါက်သီးလျော်ကြေး: {grand_payout:,} ကျပ်\n"
        f"🏦 **အသားတင်ကျန်ငွေ: {net_profit:,} ကျပ်**\n"
        f"──────────────\n"
        f"{user_lines}"
    )
    await update.message.reply_text(msg, parse_mode="Markdown")

async def clear_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    data["total_2d"] = 0
    data["total_3d"] = 0
    data["win_num"] = None
    data["users"] = {}
    save_data(data)
    await update.message.reply_text("🗑️ 2D / 3D စာရင်းဟောင်းများကို ရှင်းလင်းပြီးပါပြီ။")

async def set_forward_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    data["forward_id"] = update.effective_chat.id
    save_data(data)
    await update.message.reply_text(f"✅ ဤ Group (`{data['forward_id']}`) ကို စာရင်းပြန်ပို့မည့် Group အဖြစ် သတ်မှတ်ပြီးပါပြီ။", parse_mode="Markdown")

async def get_chat_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"ဒီ Group ရဲ့ ID အစစ်မှာ:\n`{update.effective_chat.id}`", parse_mode="Markdown")

async def handle_bet_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    text = update.message.text
    sender = update.message.from_user.full_name
    chat_title = update.effective_chat.title or "Private"
    combined_bets, total_2d, total_3d, bets_2d, bets_3d = parse_full_message(text)
    total_money = total_2d + total_3d

    if total_money > 0:
        data = load_data()
        data["total_2d"] += total_2d
        data["total_3d"] += total_3d

        if sender not in data["users"]:
            data["users"][sender] = {"bet_2d": 0, "bet_3d": 0, "bets": {}}
        data["users"][sender]["bet_2d"] += total_2d
        data["users"][sender]["bet_3d"] += total_3d
        for num_str, amt in combined_bets.items():
            data["users"][sender]["bets"][num_str] = data["users"][sender]["bets"].get(num_str, 0) + amt

        save_data(data)

        net_2d = int(total_2d * (1 - data["comm_2d"] / 100.0))
        net_3d = int(total_3d * (1 - data["comm_3d"] / 100.0))
        net_total = net_2d + net_3d

        detail_lines = ""
        if total_2d > 0:
            detail_lines += f"• 2D ({bets_2d} ကွက်): {total_2d:,} ➔ ကော်နှုတ်ပြီး {net_2d:,} ကျပ်\n"
        if total_3d > 0:
            detail_lines += f"• 3D ({bets_3d} ကွက်): {total_3d:,} ➔ ကော်နှုတ်ပြီး {net_3d:,} ကျပ်\n"

        reply_text = (
            f"✅ **စာရင်းလက်ခံရရှိပါသည်**\n"
            f"👤 ထိုးသား: {sender}\n"
            f"{detail_lines}"
            f"💰 စုစုပေါင်းကျသင့်ငွေ: **{net_total:,} ကျပ်** _(မူရင်း {total_money:,})_"
        )
        await update.message.reply_text(reply_text, parse_mode="Markdown")

        fwd_id = data.get("forward_id", FORWARD_CHAT_ID)
        if update.effective_chat.id != fwd_id:
            forward_text = (
                f"📥 **စာရင်းအသစ် ({sender} - {chat_title})**\n"
                f"──────────────\n"
                f"{text}\n"
                f"──────────────\n"
                f"{detail_lines}"
                f"💰 **ကော်နှုတ်ပြီး: {net_total:,} ကျပ်**"
            )
            try:
                await context.bot.send_message(chat_id=fwd_id, text=forward_text, parse_mode="Markdown")
            except Exception as e:
                print(f"Forward Error: {e}")

if __name__ == '__main__':
    threading.Thread(target=run_web, daemon=True).start()
    print("U Aung 2D 3D Bot (V12) စတင်အလုပ်
