import re
import os
import json
import threading
from itertools import permutations
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters, ContextTypes

BOT_TOKEN = "9155255909:AAG9OBZkKd87JrRtHCVSp5RFo4QIT04pMXs"
FORWARD_CHAT_ID = -1005778848050
LEDGER_FILE = "ledger.json"

web_app = Flask(__name__)

@web_app.route('/')
def home():
    return "U Aung 2D 3D Bot (V9) is running 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    web_app.run(host="0.0.0.0", port=port)

if os.path.exists("forward_id.txt"):
    with open("forward_id.txt", "r") as f:
        try:
            FORWARD_CHAT_ID = int(f.read().strip())
        except:
            pass

def load_ledger():
    if os.path.exists(LEDGER_FILE):
        try:
            with open(LEDGER_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    return {"total_money": 0, "total_bets": 0, "users": {}, "groups": {}}

def save_ledger(data):
    with open(LEDGER_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)

async def set_forward_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global FORWARD_CHAT_ID
    FORWARD_CHAT_ID = update.effective_chat.id
    with open("forward_id.txt", "w") as f:
        f.write(str(FORWARD_CHAT_ID))
    await update.message.reply_text(f"✅ ဤ Group (`{FORWARD_CHAT_ID}`) ကို စာရင်းပြန်ပို့မည့် Group အဖြစ် သတ်မှတ်ပြီးပါပြီ။", parse_mode="Markdown")

async def get_chat_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    await update.message.reply_text(f"ဒီ Group ရဲ့ ID အစစ်မှာ:\n`{chat_id}`", parse_mode="Markdown")

async def show_total_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_ledger()
    if data["total_money"] == 0:
        await update.message.reply_text("📊 လက်ရှိ မှတ်တမ်းတင်ထားသော စာရင်း မရှိသေးပါ။")
        return

    msg = (
        f"📊 **စာရင်းချုပ် (Grand Total)**\n"
        f"──────────────\n"
        f"🔢 စုစုပေါင်းကွက်ရေ: **{data['total_bets']:,} ကွက်**\n"
        f"💰 စုစုပေါင်းငွေ: **{data['total_money']:,} ကျပ်**\n"
        f"──────────────\n"
        f"👥 **ထိုးသားအလိုက် စာရင်းချုပ်:**\n"
    )
    for user, amt in data["users"].items():
        msg += f"• {user}: {amt:,} ကျပ်\n"

    if data.get("groups"):
        msg += "\n🏠 **Group အလိုက် စာရင်းချုပ်:**\n"
        for grp, amt in data["groups"].items():
            msg += f"• {grp}: {amt:,} ကျပ်\n"

    msg += "\n_(စာရင်းအသစ်ပြန်စလိုပါက /clear ဟု ရိုက်ပါ)_"
    await update.message.reply_text(msg, parse_mode="Markdown")

async def clear_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    save_ledger({"total_money": 0, "total_bets": 0, "users": {}, "groups": {}})
    await update.message.reply_text("🗑️ စာရင်းချုပ် မှတ်တမ်းအဟောင်းများကို ရှင်းလင်းပြီးပါပြီ (သုညမှ ပြန်စပါမည်)။")

def parse_line_bet(line: str):
    raw = line.strip()
    if not raw:
        return 0, 0

    # အချိန်/စာရင်းချုပ် စာကြောင်းများ (Am, Pm, T., P.) ပါလျှင် ကျော်မည်
    if re.search(r'(?i)\b(?:am|pm)\b|T\.\s*\d+|P\.\s*\d+', raw):
        return 0, 0

    # ၁။ ကပ် / အကပ်
    m_kat = re.search(r'(\d+)\s*[/\\]\s*(\d+)\s*(?:အကပ်|ကပ်)\s*(r|R)?\s*(\d+)', raw)
    if m_kat:
        d1 = set(m_kat.group(1))
        d2 = set(m_kat.group(2))
        is_r = bool(m_kat.group(3))
        amt = int(m_kat.group(4))
        bets = len(d1) * len(d2) * (2 if is_r else 1)
        return bets * amt, bets

    # ၂။ ခွေ + ပူး ဈေးခွဲထိုးခြင်း
    m_kway_puu = re.search(r'(\d+)\s*(?:ခွေ|ခ)\s*(\d+)\s*(?:အပူး|ပူး)\s*(\d+)', raw)
    if m_kway_puu:
        digits = set(m_kway_puu.group(1))
        amt_kway = int(m_kway_puu.group(2))
        amt_puu = int(m_kway_puu.group(3))
        n = len(digits)
        kway_bets = n * (n - 1)
        puu_bets = n
        return (kway_bets * amt_kway) + (puu_bets * amt_puu), kway_bets + puu_bets

    # ၃။ ခွေပူး / ခပ / ခပူး / အခွေပူး
    m_khapuu = re.search(r'(\d+)\s*(?:ခွေပူး|ခပူး|အခွေပူး|ခပ)\s*(\d+)', raw)
    if m_khapuu:
        digits = set(m_khapuu.group(1))
        amt = int(m_khapuu.group(2))
        n = len(digits)
        bets = n * n
        return bets * amt, bets

    # ၄။ ရိုးရိုး အခွေ / ခ
    m_kway = re.search(r'(\d+)\s*(?:အခွေ|ခွေ|ခ)\s*(\d+)', raw)
    if m_kway:
        digits = set(m_kway.group(1))
        amt = int(m_kway.group(2))
        n = len(digits)
        bets = n * (n - 1)
        return bets * amt, bets

    clean = re.sub(r'[/\\=\-.,]+', ' ', raw).strip()

    # ၅။ စုံစုံ / မမ / စုံမ / မစုံ / စစ / စမ / မစ
    special_25 = re.findall(r'(စုံစုံ|စုံမ|မစုံ|စစ|မမ|စမ|မစ)', clean)
    if special_25:
        nums = re.findall(r'\d+', clean)
        if nums:
            amt = int(nums[-1])
            is_r = bool(re.search(r'[rR]', clean))
            bets = len(special_25) * 25 * (2 if is_r else 1)
            return bets * amt, bets

    # ၆။ ပတ်ပူး / ပါပူး
    m_patpuu = re.search(r'([\d\s]+?)\s*(?:ပတ်ပူး|အပတ်ပူး|ပါပူး|အပါပူး)\s*(\d+)', clean)
    if m_patpuu:
        digits = set(re.sub(r'\s+', '', m_patpuu.group(1)))
        amt = int(m_patpuu.group(2))
        bets = len(digits) * 20
        return bets * amt, bets

    # ၇။ အပါ / ပတ်သီး / ပတ် / ထိပ် / နောက် / ပိတ် / ဘရိတ် / bk / By / ဘ
    m_pos = re.search(r'([\d\s]+?)\s*(?:အပါ|ပါ|ပတ်သီး|ပတ်|အပတ်|ထိပ်|နောက်|ပိတ်|ဘရိတ်|bk|BK|Bk|by|BY|By|ဘ|b|B)\s*(\d+)', clean)
    if m_pos:
        digits = set(re.sub(r'\s+', '', m_pos.group(1)))
        amt = int(m_pos.group(2))
        if any(w in clean for w in ['အပါ', 'ပတ်', 'အပတ်']) or (re.search(r'\d\s*ပါ\s*\d+', clean)):
            per_digit = 19
        else:
            per_digit = 10
        bets = len(digits) * per_digit
        return bets * amt, bets

    # ၈။ အပူး/နက္ခတ်200, ညီအကို / အကိုညီ / ညီကို / ညီအကိုR / ပါဝါ / နက္ခတ် / အပူး / ပါ / န / ပ / ပူး
    special_10_list = re.findall(r'(?:^|\s)(ညီအကို|အကိုညီ|ညီကို|ပါဝါ|နက္ခတ်|အပူး|ပူး|ပါ|န|ပ)(?=\s|\d|[rR]|$)', clean)
    if special_10_list:
        nums = re.findall(r'\d+', clean)
        if nums:
            amt = int(nums[-1])
            total_bets = sum(20 if kw in ['ညီအကို', 'အကိုညီ', 'ညီကို'] else 10 for kw in special_10_list)
            return total_bets * amt, total_bets

    # ၉။ ရိုးရိုး 2D / 3D နှင့် R အကြီး/အသေး
    is_r = bool(re.search(r'[rR]', clean))
    nums = re.findall(r'\d+', clean)
    if len(nums) >= 2:
        amt = int(nums[-1])
        bet_nums = [n for n in nums[:-1] if len(n) in [2, 3]]
        if bet_nums and amt >= 50:
            total_bets = 0
            for bn in bet_nums:
                if is_r:
                    perms = set(''.join(p) for p in permutations(bn))
                    total_bets += len(perms)
                else:
                    total_bets += 1
            return total_bets * amt, total_bets

    return 0, 0

def calculate_full_message(text: str):
    total_money = 0
    total_bets = 0
    for line in text.split('\n'):
        money, bets = parse_line_bet(line)
        total_money += money
        total_bets += bets
    return total_money, total_bets

async def handle_bet_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    text = update.message.text
    sender = update.message.from_user.full_name
    chat_title = update.effective_chat.title or "Private"
    total_money, total_bets = calculate_full_message(text)

    if total_money > 0:
        # စာရင်းချုပ်ထဲသို့ အလိုအလျောက် ပေါင်းထည့်သိမ်းဆည်းခြင်း
        data = load_ledger()
        data["total_money"] += total_money
        data["total_bets"] += total_bets
        data["users"][sender] = data["users"].get(sender, 0) + total_money
        data["groups"][chat_title] = data["groups"].get(chat_title, 0) + total_money
        save_ledger(data)

        reply_text = (
            f"✅ **စာရင်းလက်ခံရရှိပါသည်**\n"
            f"👤 ထိုးသား: {sender}\n"
            f"🔢 စုစုပေါင်းကွက်ရေ: {total_bets} ကွက်\n"
            f"💰 စုစုပေါင်းကျသင့်ငွေ: **{total_money:,} ကျပ်**"
        )
        await update.message.reply_text(reply_text, parse_mode="Markdown")

        if update.effective_chat.id != FORWARD_CHAT_ID:
            forward_text = (
                f"📥 **စာရင်းအသစ် ({sender} - {chat_title})**\n"
                f"──────────────\n"
                f"{text}\n"
                f"──────────────\n"
                f"🔢 ကွက်ရေ: {total_bets} ကွက်\n"
                f"💰 **Total: {total_money:,} ကျပ်**\n"
                f"📊 လက်ရှိစုစုပေါင်း: {data['total_money']:,} ကျပ်"
            )
            try:
                await context.bot.send_message(
                    chat_id=FORWARD_CHAT_ID,
                    text=forward_text,
                    parse_mode="Markdown"
                )
            except Exception as e:
                print(f"Forward Error: {e}")

if __name__ == '__main__':
    threading.Thread(target=run_web, daemon=True).start()
    print("U Aung 2D 3D Bot (V9) စတင်အလုပ်လုပ်နေပါပြီ...")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("id", get_chat_id))
    app.add_handler(CommandHandler("setforward", set_forward_group))
    app.add_handler(CommandHandler("total", show_total_summary))
    app.add_handler(CommandHandler("clear", clear_summary))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_bet_message))
    app.run_polling(drop_pending_updates=True)
    
