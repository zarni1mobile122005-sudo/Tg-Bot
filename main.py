import telebot  
from telebot import types
import subprocess
import os
import sys
import time
import platform
import threading
import psutil  # Real CPU & RAM တိုင်းတာရန်အတွက် (pip install psutil)
import json    # User data များကို မပျောက်ပျက်အောင် သိမ်းရန်
import re      # Script ထဲက module များကို ရှာဖွေရန် regex Engine
from datetime import datetime, timedelta

# --- CONFIGURATION ---
API_TOKEN = '8791233380:AAE-Y2ew7SJquqUwy-DPAH9F-NejJCv1Coo'
ADMIN_USERNAME = '@mgzan201' 
ADMIN_CHAT_ID = "7592705124"  # အထူးအခွင့်အရေးရမည့် Admin Chat ID
bot = telebot.TeleBot(API_TOKEN)

# Directory & File Setup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HOST_DIR = os.path.join(BASE_DIR, "hosted_bots")
DATA_FILE = os.path.join(BASE_DIR, "vortexa_data.json")

if not os.path.exists(HOST_DIR):
    os.makedirs(HOST_DIR)

# --- DATABASE PERSISTENCE ENGINE (JSON) ---
def load_db():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                data["registered_users"] = set(data.get("registered_users", []))
                data["referred_tracker"] = set(data.get("referred_tracker", []))
                return data
        except Exception:
            pass
    return {"registered_users": set(), "user_usernames": {}, "user_time_balance": {}, "referred_tracker": set()}

def save_db():
    try:
        to_save = {
            "registered_users": list(registered_users),
            "user_usernames": user_usernames,
            "user_time_balance": user_time_balance,
            "referred_tracker": list(referred_tracker)
        }
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(to_save, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"DB Save Error: {e}")

# Initial Database Load
db = load_db()
registered_users = db["registered_users"]
user_usernames = db["user_usernames"]
user_time_balance = db["user_time_balance"]
referred_tracker = db["referred_tracker"]

# Global Runtime Trackers (In-Memory Only)
running_processes = {}
start_times = {}
file_names = {}
user_selected_slot = {}

# Active Multi-instance ကောင်တာ အတွက် Helper
def count_active_bots(uid):
    if uid not in running_processes:
        return 0
    return sum(1 for pid in running_processes[uid].values() if pid.poll() is None)

# အချိန်လက်ကျန် ရှိ/မရှိ စစ်ဆေးပေးမည့် Helper
def has_remaining_time(uid):
    if uid == ADMIN_CHAT_ID:
        return True  
    balance = int(user_time_balance.get(uid, 0))
    return balance > 0

# ကျန်ရှိချိန်ကို စာသားအဖြစ် ပြောင်းပေးမည့် Helper
def get_time_balance_string(uid):
    if uid == ADMIN_CHAT_ID:
        return "♾️ Unlimited (Administrator Free)"
    
    balance_minutes = int(user_time_balance.get(uid, 0))
    if balance_minutes <= 0:
        return "❌ 0m (No Time Left - Please invite friends!)"
        
    days = balance_minutes // 1440
    hours = (balance_minutes % 1440) // 60
    minutes = balance_minutes % 60
    
    return f"⏳ {days}d {hours}h {minutes}m remaining (Only decreases when bots are active)"

# Progress Bar ဖန်တီးပေးမည့် Helper Function
def make_progress_bar(percent):
    filled = int(percent / 10)
    bar = "■" * filled + "□" * (10 - filled)
    return f"[{bar}] {percent}%"

# Dashboard စာသား UI ထုတ်ပေးမည့် Helper Function
def generate_dashboard_text(uid, first_name):
    if uid not in user_selected_slot:
        user_selected_slot[uid] = "1"
    current_slot = user_selected_slot[uid]
    
    is_live = False
    if uid in running_processes and current_slot in running_processes[uid]:
        if running_processes[uid][current_slot].poll() is None:
            is_live = True
            
    status_icon = "🟢 ACTIVE" if is_live else "🔴 OFFLINE"
    
    current_file = "No active project"
    if uid in file_names and current_slot in file_names[uid]:
        current_file = file_names[uid][current_slot]
    
    uptime = "0s"
    if is_live and uid in start_times and current_slot in start_times[uid]:
        diff = int(time.time() - start_times[uid][current_slot])
        days = diff // 86400
        hours = (diff % 86400) // 3600
        minutes = (diff % 3600) // 60
        seconds = diff % 60
        uptime = f"{days}d {hours}h {minutes}m {seconds}s"

    active_count = count_active_bots(uid)
    time_left_str = get_time_balance_string(uid)

    try:
        cpu_p = psutil.cpu_percent(interval=None)
        ram_p = psutil.virtual_memory().percent
    except Exception:
        cpu_p, ram_p = 10, 30  
        
    cpu_bar = make_progress_bar(cpu_p)
    ram_bar = make_progress_bar(ram_p)

    dashboard_ui = (
        f"💠 **VORTEXA ULTIMATE CLOUD v12.0** 💠\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"👋 **Welcome Back, {first_name}!**\n"
        f"🆔 **Client ID:** `{uid}`\n"
        f"🎯 **Selected Workspace:** `Slot {current_slot}`\n"
        f"💰 **Runtime Balance:**\n`{time_left_str}`\n\n"
        f"🚀 **LIVE INSTANCE STATUS**\n"
        f"┣ Project: `📄 {current_file}`\n"
        f"┣ Status: {status_icon}\n"
        f"┣ Uptime: `{uptime}`\n"
        f"┗ Total Running Bots: `{active_count} / 3` 🔥\n\n"
        f"🖥 **REALTIME SERVER ALLOCATION**\n"
        f"┣ Node: `Asia-Yangon-MZ1` 🇲🇲\n"
        f"┣ RAM Usage: `{ram_bar}`\n"
        f"┗ CPU Load: `{cpu_bar}`\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"⏰ `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`\n"
    )
    return dashboard_ui

# --- UI COMPONENTS ---
def get_dashboard_markup(uid):
    markup = types.InlineKeyboardMarkup(row_width=3)
    
    slots_btns = []
    for i in range(1, 4):
        slot_str = str(i)
        is_running = False
        if uid in running_processes and slot_str in running_processes[uid]:
            if running_processes[uid][slot_str].poll() is None:
                is_running = True
        
        status_dot = "🟢" if is_running else "⚪"
        slots_btns.append(types.InlineKeyboardButton(f"{status_dot} Slot {i}", callback_data=f"select_slot_{i}"))
    
    markup.add(*slots_btns)
    
    current_slot = user_selected_slot.get(uid, "1")
    is_current_running = False
    if uid in running_processes and current_slot in running_processes[uid]:
        if running_processes[uid][current_slot].poll() is None:
            is_current_running = True
            
    has_file = os.path.exists(os.path.join(HOST_DIR, uid, current_slot, "main.py"))
    
    deploy_btn = types.InlineKeyboardButton(f"📤 Deploy to Slot {current_slot}", callback_data=f"deploy_{current_slot}")
    
    if is_current_running:
        action_btn = types.InlineKeyboardButton(f"🛑 Stop Slot {current_slot}", callback_data=f"stop_{current_slot}")
    else:
        action_btn = types.InlineKeyboardButton(f"🚀 Launch Slot {current_slot}", callback_data=f"launch_{current_slot}") if has_file else None

    if action_btn:
        markup.add(deploy_btn, action_btn)
    else:
        markup.add(deploy_btn)

    markup.add(
        types.InlineKeyboardButton(f"📋 Logs (Slot {current_slot})", callback_data=f"logs_{current_slot}"),
        types.InlineKeyboardButton("🔄 Refresh Data", callback_data="refresh")
    )
    
    markup.add(types.InlineKeyboardButton("🛠 Official Support", url=f"https://t.me/{ADMIN_USERNAME.replace('@', '')}"))
    return markup

def get_reply_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=3, persistent=True)
    markup.add('🖥 Dashboard', '🚀 Deploy Bot', '📊 Server Status')
    markup.add('📁 My Projects', '🔗 Get Invite Link', '🆘 Help Desk')
    return markup

# --- AUTO MODULE INSTALLER CORE FUNCTION ---
def auto_install_dependencies(file_path):
    if not os.path.exists(file_path):
        return
    
    modules_to_install = set()
    stdlib_modules = {
        'os', 'sys', 'time', 'subprocess', 'threading', 'datetime', 'json', 're', 'math', 
        'random', 'platform', 'logging', 'sqlite3', 'hashlib', 'base64', 'asyncio', 'typing'
    }
    
    module_mapping = {
        'telebot': 'pyTelegramBotAPI',
        'PIL': 'Pillow'
    }

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            
        imports = re.findall(r'^\s*import\s+([a-zA-Z0-9_]+)', content, re.MULTILINE)
        from_imports = re.findall(r'^\s*from\s+([a-zA-Z0-9_]+)', content, re.MULTILINE)
        
        all_found = set(imports + from_imports)
        
        for mod in all_found:
            if mod not in stdlib_modules:
                actual_install_name = module_mapping.get(mod, mod)
                modules_to_install.add(actual_install_name)
                
        for module in modules_to_install:
            print(f"[Vortexa Builder] Auto-Installing dependency module: {module}")
            subprocess.run([sys.executable, "-m", "pip", "install", module], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
    except Exception as e:
        print(f"Auto Dependency Installer Error: {e}")

# --- CORE FUNCTIONS ---
@bot.message_handler(commands=['start'])
def dashboard(message):
    uid = str(message.chat.id)
    username = message.from_user.username if message.from_user.username else "No_Username"
    
    # User အချက်အလက်များအား Database စာရင်းသွင်းခြင်း
    registered_users.add(uid)
    user_usernames[uid] = f"@{username}"
    save_db()
    
    # --- REFERRAL LOGIC ENGINE ---
    msg_text = message.text
    if len(msg_text.split()) > 1 and msg_text.split()[1].startswith("ref_"):
        referrer_id = msg_text.split()[1].replace("ref_", "")
        
        # မိမိကိုယ်ကို ပြန်နှိပ်ခြင်းမဟုတ်ဘဲ လက်ရှိ user က တစ်ခါမှ မဖိတ်ရသေးတဲ့ user အသစ်ဖြစ်ရမယ်
        if referrer_id != uid and uid not in referred_tracker:
            referred_tracker.add(uid)  
            
            # ဖိတ်ခေါ်သူ (Referrer) အား မိနစ် ၃၀ တိုးပေးခြင်း (+၃၀ မိနစ် = လူ ၂ ယောက်ဆို ၁ နာရီ အလိုအလျောက်ဖြစ်သွားပါမည်)
            current_bal = int(user_time_balance.get(referrer_id, 0))
            user_time_balance[referrer_id] = current_bal + 30
            save_db()
                
            try:
                bot.send_message(
                    referrer_id, 
                    f"🎉 **New Referral Alert!**\nUser @{username} က သင့်လင့်ခ်မှတစ်ဆင့် Join ခဲ့သည်။\n🎁 သင်သည် **+30 မိနစ်** Runtime လက်ဆောင် ရရှိပါပြီ။\n(မှတ်ချက် - Bot ဖိုင်များ run ထားချိန်မှသာ အချိန်လျော့ပါမည်။)"
                )
            except Exception:
                pass

    if uid not in user_selected_slot:
        user_selected_slot[uid] = "1"
        
    dashboard_ui = generate_dashboard_text(uid, message.from_user.first_name)
    bot.send_message(message.chat.id, dashboard_ui, reply_markup=get_dashboard_markup(uid), parse_mode='Markdown')
    bot.send_message(message.chat.id, "🕹 **Vortexa Cloud Menu Loaded:**", reply_markup=get_reply_keyboard())

def launch_bot(uid, slot):
    if not has_remaining_time(uid):
        return "NO_TIME"
        
    path = os.path.join(HOST_DIR, uid, slot, "main.py")
    log_path = os.path.join(HOST_DIR, uid, slot, "bot.log")
    if not os.path.exists(path):
        return "NO_FILE"
        
    auto_install_dependencies(path)
    
    try:
        if uid in running_processes and slot in running_processes[uid]:
            if running_processes[uid][slot].poll() is None:
                running_processes[uid][slot].kill()
        
        log_file = open(log_path, "a")
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        
        process = subprocess.Popen(
            [sys.executable, path], 
            stderr=log_file, 
            stdout=log_file, 
            text=True,
            env=env
        )
        
        if uid not in running_processes:
            running_processes[uid] = {}
        if uid not in start_times:
            start_times[uid] = {}
            
        running_processes[uid][slot] = process
        start_times[uid][slot] = time.time()
        return "SUCCESS"
    except Exception:
        return "ERROR"

# --- ADMIN COMMANDS ---
@bot.message_handler(commands=['userlist'])
def admin_userlist(message):
    if str(message.chat.id) != ADMIN_CHAT_ID:
        bot.reply_to(message, "❌ You are not authorized to use this admin command.")
        return
    
    if not registered_users:
        bot.send_message(ADMIN_CHAT_ID, "📊 **Registered Users:**\nNo users have registered yet.")
        return
        
    user_list_msg = "📊 **Registered Users List (Ordered):**\n━━━━━━━━━━━━━━━━━━━━━━\n"
    for idx, user_id in enumerate(sorted(registered_users), start=1):
        uname = user_usernames.get(user_id, "@No_Username")
        bal = user_time_balance.get(user_id, 0)
        user_list_msg += f"{idx}. ID: `{user_id}` | Username: {uname} | Balance: `{bal}m`\n"
        
    bot.send_message(ADMIN_CHAT_ID, user_list_msg, parse_mode='Markdown')

@bot.message_handler(commands=['allmessage'])
def admin_broadcast(message):
    if str(message.chat.id) != ADMIN_CHAT_ID:
        bot.reply_to(message, "❌ You are not authorized to use this admin command.")
        return
        
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.reply_to(message, "⚠️ **Usage:** `/allmessage <သင့်စာသား>`")
        return
        
    broadcast_text = parts[1]
    success_count = 0
    
    status_msg = bot.send_message(ADMIN_CHAT_ID, "📢 **Sending broadcast message to all users...**")
    
    for user_id in registered_users:
        try:
            bot.send_message(user_id, f"📢 **[GLOBAL ANNOUNCEMENT FROM ADMIN]**\n\n{broadcast_text}")
            success_count += 1
            time.sleep(0.05)
        except Exception:
            continue
            
    bot.edit_message_text(f"✅ **Broadcast Completed!**\nSuccessfully sent to `{success_count}` users.", ADMIN_CHAT_ID, status_msg.message_id)

# --- CALLBACKS ---
@bot.callback_query_handler(func=lambda call: True)
def callbacks(call):
    uid = str(call.message.chat.id)
    first_name = call.from_user.first_name
    
    if call.data.startswith("select_slot_"):
        slot = call.data.split("_")[-1]
        user_selected_slot[uid] = slot
        bot.answer_callback_query(call.id, f"Switched to Slot {slot}")
        
        new_text = generate_dashboard_text(uid, first_name)
        try:
            bot.edit_message_text(new_text, chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=get_dashboard_markup(uid), parse_mode='Markdown')
        except Exception:
            pass
        return

    if call.data.startswith("stop_"):
        slot = call.data.split("_")[-1]
        if uid in running_processes and slot in running_processes[uid]:
            running_processes[uid][slot].kill()
            bot.answer_callback_query(call.id, f"🛑 Slot {slot} Has Been Stopped.")
            
            new_text = generate_dashboard_text(uid, first_name)
            try:
                bot.edit_message_text(new_text, chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=get_dashboard_markup(uid), parse_mode='Markdown')
            except Exception:
                pass
        return
            
    elif call.data.startswith("launch_"):
        slot = call.data.split("_")[-1]
        result = launch_bot(uid, slot)
        if result == "SUCCESS":
            bot.answer_callback_query(call.id, f"🚀 Launching Slot {slot}...")
            new_text = generate_dashboard_text(uid, first_name)
            try:
                bot.edit_message_text(new_text, chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=get_dashboard_markup(uid), parse_mode='Markdown')
            except Exception:
                pass
        elif result == "NO_TIME":
            bot.answer_callback_query(call.id, "❌ Run failed! No balance.", show_alert=True)
            bot.send_message(call.message.chat.id, "⚠️ **သင့်မှာ Hosting Run ရန် အချိန်မရှိတော့ပါ။** ကျေးူးပြု၍ `/newmeb` မှတစ်ဆင့် သူငယ်ချင်းများကို ဖိတ်ခေါ်ပြီး မိနစ်များ စုဆောင်းပါ။")
        else:
            bot.answer_callback_query(call.id, "❌ Launch failed.")
        return
            
    elif call.data == "refresh":
        bot.answer_callback_query(call.id, "Syncing real-time data...")
        new_text = generate_dashboard_text(uid, first_name)
        try:
            bot.edit_message_text(new_text, chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=get_dashboard_markup(uid), parse_mode='Markdown')
        except Exception:
            pass
        return
        
    elif call.data.startswith("deploy_"):
        slot = call.data.split("_")[-1]
        user_selected_slot[uid] = slot
        bot.answer_callback_query(call.id, f"Ready to deploy on Slot {slot}")
        bot.send_message(call.message.chat.id, f"📤 **Please upload your Python (.py) script for [Slot {slot}].**")
        return
        
    elif call.data.startswith("logs_"):
        slot = call.data.split("_")[-1]
        log_path = os.path.join(HOST_DIR, uid, slot, "bot.log")
        bot.answer_callback_query(call.id, f"Fetching Slot {slot} Logs...")
        if os.path.exists(log_path):
            with open(log_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                last_logs = "".join(lines[-30:]) if lines else "Log is empty but file exists."
            bot.send_message(call.message.chat.id, f"📋 **Live Logs for Slot {slot}:**\n```\n{last_logs}\n```", parse_mode='Markdown')
        else:
            bot.send_message(call.message.chat.id, f"❌ **No log data found for Slot {slot}**.")
        return

# --- TEXT HANDLERS ---
@bot.message_handler(func=lambda m: True)
def handle_text(message):
    uid = str(message.chat.id)
    username = message.from_user.username if message.from_user.username else "No_Username"
    
    registered_users.add(uid)
    user_usernames[uid] = f"@{username}"
    save_db()

    if uid not in user_selected_slot:
        user_selected_slot[uid] = "1"
    
    if message.text in ['🖥 Dashboard', '⚙️ Control Center']:
        dashboard_ui = generate_dashboard_text(uid, message.from_user.first_name)
        bot.send_message(message.chat.id, dashboard_ui, reply_markup=get_dashboard_markup(uid), parse_mode='Markdown')
        bot.send_message(message.chat.id, "🕹 **Workspace Dashboard Refreshed:**", reply_markup=get_reply_keyboard())
    elif message.text == '🚀 Deploy Bot':
        current_slot = user_selected_slot[uid]
        bot.send_message(message.chat.id, f"📤 **Ready for deployment.** Send your file for **[Slot {current_slot}]**.", reply_markup=get_reply_keyboard())
    elif message.text == '📊 Server Status':
        active_global = 0
        for u in running_processes:
            for s in running_processes[u]:
                if running_processes[u][s].poll() is None:
                    active_global += 1
        try:
            cpu_p = psutil.cpu_percent()
            ram_p = psutil.virtual_memory().percent
        except Exception:
            cpu_p, ram_p = 10, 30
            
        bot.send_message(message.chat.id, f"📊 **Network Node:** `Stable` ✅\n👥 **Global Instances:** `{active_global}` live globally.\n🖥 **CPU:** `{cpu_p}%` | **RAM:** `{ram_p}%`", reply_markup=get_reply_keyboard())
    elif message.text == '📁 My Projects':
        status_text = "📂 **Your Workspace Status:**\n\n"
        for i in range(1, 4):
            slot_str = str(i)
            name = "Empty Slot"
            if uid in file_names and slot_str in file_names[uid]:
                name = file_names[uid][slot_str]
                
            is_running = False
            if uid in running_processes and slot_str in running_processes[uid]:
                if running_processes[uid][slot_str].poll() is None:
                    is_running = True
            
            state = "🟢 RUNNING" if is_running else "🔴 STOPPED"
            status_text += f"**Slot {i}:** `{name}` | Status: {state}\n"
            
        bot.send_message(message.chat.id, status_text, reply_markup=get_reply_keyboard(), parse_mode='Markdown')
    elif message.text in ['🔗 Get Invite Link', '/newmeb']:
        bot_info = bot.get_me()
        ref_link = f"https://t.me/{bot_info.username}?start=ref_{uid}"
        
        invitation_msg = (
            f"🔗 **မြန်မာနိုင်ငံ၏ ပထမဆုံးသော အခမဲ့ Multi-Slot Bot Hosting Link**\n\n"
            f"ဤလင့်ခ်ကိုအသုံးပြုပြီး Bot တွင်ဝင်ရောက်အသုံးပြုပါက ဖိတ်ခေါ်သူသည် မိနစ် ၃၀ လုံးလုံး အခမဲ့ hosting သုံးစွဲခွင့်ရရှိမည်ဖြစ်ပါသည်။\n"
            f"👉 {ref_link}\n\n"
            f"👥 **ဆုကြေးအစီအစဉ်:**\n"
            f"• လူတစ်ယောက်ခေါ်လျှင် = `၃၀ မိနစ်` Runtime 🎁\n"
            f"• လူနှစ်ယောက်ခေါ်လျှင် = `၁ နာရီ` Runtime 🎁\n"
            f"• အချိန်သည် သင်တင်ထားသော Bot ဖိုင် Run နေချိန်မှသာ နုတ်ယူပါမည်။"
        )
        bot.send_message(uid, invitation_msg, reply_markup=get_reply_keyboard())
    elif message.text == '🆘 Help Desk':
        bot.send_message(uid, f"🆘 **Support Center:**\nContact {ADMIN_USERNAME} for assistance.", reply_markup=get_reply_keyboard())

# --- DEPLOYMENT ENGINE ---
@bot.message_handler(content_types=['document'])
def deploy_engine(message):
    if message.document.file_name.endswith('.py'):
        uid = str(message.chat.id)
        
        if not has_remaining_time(uid):
            bot.reply_to(message, "❌ **Deployment Denied.** သင့်မှာ runtime အချိန်မကျန်တော့ပါ။ ကျေးဇူးပြု၍ သူငယ်ချင်းများကိုဖိတ်ခေါ်ပြီး အချိန်အရင်ယူပါ။", reply_markup=get_reply_keyboard())
            return
            
        if uid not in user_selected_slot:
            user_selected_slot[uid] = "1"
        current_slot = user_selected_slot[uid]
        
        if uid not in file_names:
            file_names[uid] = {}
        file_names[uid][current_slot] = message.document.file_name
        
        status_msg = bot.reply_to(message, f"⚙️ **Initializing Build Environment for Slot {current_slot}...**")
        
        file_info = bot.get_file(message.document.file_id)
        data = bot.download_file(file_info.file_path)
        
        path = os.path.join(HOST_DIR, uid, current_slot, "main.py")
        log_path = os.path.join(HOST_DIR, uid, current_slot, "bot.log")
        
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        if os.path.exists(log_path):
            os.remove(log_path)
            
        with open(path, 'wb') as f:
            f.write(data)

        result = launch_bot(uid, current_slot)
        if result == "SUCCESS":
            bot.edit_message_text(f"✅ **DEPLOYMENT SUCCESSFUL TO SLOT {current_slot}!**\nInstance node is now live.", message.chat.id, status_msg.message_id)
            bot.send_message(message.chat.id, "🚀 **System Online:**", reply_markup=get_reply_keyboard())
        elif result == "NO_TIME":
            bot.edit_message_text(f"❌ **BOOT ERROR.** Runtime balance မရှိတော့ပါ။", message.chat.id, status_msg.message_id)
            bot.send_message(message.chat.id, "❌ **Boot Cancelled:**", reply_markup=get_reply_keyboard())
        else:
            bot.edit_message_text(f"❌ **BOOT ERROR ON SLOT {current_slot}.** Please check your script code.", message.chat.id, status_msg.message_id)
            bot.send_message(message.chat.id, "❌ **Boot Error:**", reply_markup=get_reply_keyboard())

# --- DYNAMIC TIME KILLER & DEDUCTION BACKGROUND THREAD ---
def time_enforcer_loop():
    while True:
        time.sleep(60) 
        
        for uid in list(user_time_balance.keys()):
            if uid == ADMIN_CHAT_ID:
                continue 
                
            if count_active_bots(uid) > 0:
                current_bal = int(user_time_balance.get(uid, 0))
                if current_bal > 0:
                    user_time_balance[uid] = current_bal - 1
                    save_db() 
                    
                    if user_time_balance[uid] <= 0:
                        user_time_balance[uid] = 0
                        save_db()
                        if uid in running_processes:
                            for slot in list(running_processes[uid].keys()):
                                if running_processes[uid][slot].poll() is None:
                                    running_processes[uid][slot].kill()
                            try:
                                bot.send_message(int(uid), f"⚠️ **Notice:** သင့်ရဲ့ Bot များ Run နေမှုကြောင့် Runtime သက်တမ်း ကုန်ဆုံးသွားသဖြင့် Bot အားလုံးအား ခေတ္တရပ်ဆိုင်းလိုက်ရပါသည်။ ဆက်လက်သုံးစွဲရန် သူငယ်ချင်းများကို ထပ်မံဖိတ်ခေါ်ပေးပါ။", reply_markup=get_reply_keyboard())
                            except Exception:
                                pass
                            del running_processes[uid]

if __name__ == "__main__":
    print(f">>> VORTEXA MULTI-INSTANCE CLOUD v12.0 IS LIVE WITH JSON DATABASE & REAL CPU/RAM ENGINE")
    
    t = threading.Thread(target=time_enforcer_loop, daemon=True)
    t.start()
    
    while True:
        try:
            bot.polling(non_stop=True, interval=1)
        except Exception as e:
            print(f"Main Bot Crash Prevented: {e}")
            time.sleep(5)
