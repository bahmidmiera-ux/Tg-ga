import os
import datetime
import requests
import sqlite3
import telebot
from telebot import types

# --- রেলওয়ে এনভায়রনমেন্ট ভ্যারিয়েবল থেকে টোকেন নেওয়া ---
API_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
HF_API_TOKEN = os.getenv('HUGGING_FACE_API_TOKEN')
ADMIN_ID = int(os.getenv('ADMIN_TELEGRAM_ID', '0')) # ডিফল্ট ০ যদি সেট না করেন

# Hugging Face API কনফিগারেশন
API_URL = "https://api-inference.huggingface.co/models/cjwbw/damo-text-to-video"
headers = {"Authorization": f"Bearer {HF_API_TOKEN}"}

bot = telebot.TeleBot(API_TOKEN)

# --- ডেটাবেজ সেটআপ ---
# রেলওয়েতে ফাইল সিস্টেমের জন্য আমরা প্রজেক্ট ডিরেক্টরিতেই ডাটাবেজ রাখছি
db_path = 'bot_database.db'
conn = sqlite3.connect(db_path, check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                  (user_id INTEGER PRIMARY KEY, count INTEGER, last_date TEXT, referred_by INTEGER, credits INTEGER)''')
conn.commit()

# --- কিবোর্ড বাটন (Reply Buttons) ---
def main_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("🎬 Create AI Video")
    btn2 = types.KeyboardButton("👥 Referral & Credits")
    btn3 = types.KeyboardButton("📊 My Status")
    markup.row(btn1)
    markup.row(btn2, btn3)
    return markup

def admin_keyboard():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn1 = types.KeyboardButton("📢 Broadcast Message")
    btn2 = types.KeyboardButton("📈 Total Users")
    btn3 = types.KeyboardButton("🔙 Main Menu")
    markup.row(btn1, btn2)
    markup.row(btn3)
    return markup

# --- হেল্পার ফাংশনস ---
def register_user(user_id, referrer_id=None):
    today = str(datetime.date.today())
    cursor.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
    user = cursor.fetchone()
    if not user:
        cursor.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?)", (user_id, 0, today, referrer_id, 2))
        conn.commit()
        if referrer_id:
            cursor.execute("UPDATE users SET credits = credits + 1 WHERE user_id=?", (referrer_id,))
            conn.commit()
            try:
                bot.send_message(referrer_id, "🎉 কেউ আপনার লিংকে জয়েন করেছে! আপনি ১টি ফ্রি ক্রেডিট বোনাস পেয়েছেন।")
            except:
                pass

def check_and_reset_limit(user_id):
    today = str(datetime.date.today())
    cursor.execute("SELECT count, last_date, credits FROM users WHERE user_id=?", (user_id,))
    res = cursor.fetchone()
    
    if res[1] != today:
        cursor.execute("UPDATE users SET count=0, last_date=?, credits=2 WHERE user_id=?", (today, user_id))
        conn.commit()
        return 0, 2
    return res[0], res[2]

# --- কমান্ড হ্যান্ডলার ---
@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    text_args = message.text.split()
    
    if len(text_args) > 1 and text_args[1].isdigit():
        referrer_id = int(text_args[1])
        if referrer_id != user_id:
            register_user(user_id, referrer_id)
    else:
        register_user(user_id)
        
    bot.send_message(message.chat.id, 
                     "👋 স্বাগতম! আমি এআই ভিডিও জেনারেটর বট।\n"
                     "কোনো ঝামেলা ছাড়াই প্রতিদিন ২টি করে এআই ভিডিও ফ্রিতে তৈরি করুন।\n\n"
                     "🤖 **SEO Keywords:** AI video maker, free text to video bot, telegram video creator.", 
                     reply_markup=main_keyboard())

@bot.message_handler(commands=['admin'])
def admin_panel(message):
    if message.from_user.id == ADMIN_ID:
        bot.send_message(message.chat.id, "👨‍💻 এডমিন প্যানেলে স্বাগতম:", reply_markup=admin_keyboard())

# --- বাটন অ্যাকশন হ্যান্ডলার ---
@bot.message_handler(func=lambda message: True)
def handle_buttons(message):
    user_id = message.from_user.id
    register_user(user_id)
    
    if message.text == "🎬 Create AI Video":
        count, credits = check_and_reset_limit(user_id)
        if credits <= 0:
            bot.send_message(message.chat.id, "❌ আপনার আজকের ফ্রি লিমিট শেষ! আরও ক্রেডিট পেতে বন্ধুদের রিফার করুন।")
            return
        
        msg = bot.send_message(message.chat.id, "📝 আপনি কেমন ভিডিও চান? ইংরেজিতে আপনার প্রম্পট/আইডিয়াটি লিখে পাঠান:")
        bot.register_next_step_handler(msg, process_video_generation)
        
    elif message.text == "👥 Referral & Credits":
        bot_info = bot.get_me()
        ref_link = f"https://t.me/{bot_info.username}?start={user_id}"
        bot.send_message(message.chat.id, 
                         f"🔗 **আপনার রিফারেল লিংক:**\n{ref_link}\n\n"
                         f"🎁 এই লিংকে কেউ জয়েন করলে আপনি প্রতিটি রিফারেলে ১টি করে অতিরিক্ত এআই ভিডিও ক্রেডিট পাবেন!")
        
    elif message.text == "📊 My Status":
        count, credits = check_and_reset_limit(user_id)
        bot.send_message(message.chat.id, f"👤 **আপনার প্রোফাইল:**\n\n🎯 আজ ভিডিও বানিয়েছেন: {count} টি\n⚡ অবশিষ্ট ফ্রি ক্রেডিট: {credits} টি")
        
    elif message.text == "📈 Total Users" and user_id == ADMIN_ID:
        cursor.execute("SELECT COUNT(*) FROM users")
        total = cursor.fetchone()[0]
        bot.send_message(message.chat.id, f"📊 বটের মোট রেজিস্টার্ড ইউজার: {total} জন")
        
    elif message.text == "📢 Broadcast Message" and user_id == ADMIN_ID:
        msg = bot.send_message(message.chat.id, "✍️ যে মেসেজটি সবার কাছে পাঠাতে চান তা লিখুন (টেক্সট/ফটো):")
        bot.register_next_step_handler(msg, start_broadcast)
        
    elif message.text == "🔙 Main Menu":
        bot.send_message(message.chat.id, "প্রধান মেনু:", reply_markup=main_keyboard())

# --- ভিডিও জেনারেশন প্রসেস ---
def process_video_generation(message):
    user_id = message.from_user.id
    prompt = message.text
    
    if prompt in ["🎬 Create AI Video", "👥 Referral & Credits", "📊 My Status", "🔙 Main Menu"]:
        bot.send_message(message.chat.id, "❌ বাতিল করা হয়েছে। আবার বাটন চাপুন।")
        return

    bot.send_message(message.chat.id, "⏳ Hugging Face AI সার্ভার থেকে আপনার ভিডিও তৈরি হচ্ছে... ১-২ মিনিট সময় লাগতে পারে।")
    
    try:
        response = requests.post(API_URL, headers=headers, json={"inputs": prompt}, timeout=120)
        
        if response.status_code == 200:
            video_path = f"video_{user_id}.mp4"
            with open(video_path, "wb") as f:
                f.write(response.content)
                
            with open(video_path, "rb") as video:
                bot.send_video(message.chat.id, video, caption=f"🎬 আপনার ভিডিও রেডি!\n🎯 প্রম্পট: {prompt}")
            
            cursor.execute("UPDATE users SET count = count + 1, credits = credits - 1 WHERE user_id=?", (user_id,))
            conn.commit()
            
            # তৈরি শেষে ফাইলটি সার্ভার থেকে ডিলিট করে দেওয়া (স্পেস বাঁচানোর জন্য)
            if os.path.exists(video_path):
                os.remove(video_path)
        else:
            bot.send_message(message.chat.id, "⚠️ ফ্রি এআই সার্ভার এই মুহূর্তে ব্যস্ত আছে। কিছুক্ষণ পর আবার চেষ্টা করুন।")
    except Exception as e:
        bot.send_message(message.chat.id, "⚠️ ভিডিও জেনারেট করতে সমস্যা হয়েছে। আবার চেষ্টা করুন।")
        print(e)

# --- ব্রডকাস্ট ---
def start_broadcast(message):
    cursor.execute("SELECT user_id FROM users")
    all_users = cursor.fetchall()
    bot.send_message(message.chat.id, f"📢 {len(all_users)} জন ইউজারের কাছে মেসেজ পাঠানো শুরু হচ্ছে...")
    
    success = 0
    for user in all_users:
        try:
            bot.copy_message(chat_id=user[0], from_chat_id=message.chat.id, message_id=message.message_id)
            success += 1
        except:
            pass
            
    bot.send_message(message.chat.id, f"✅ ব্রডকাস্ট সম্পন্ন! সফলভাবে পৌঁছেছে: {success} জনের কাছে।")

if __name__ == '__main__':
    print("বটটি সফলভাবে চালু হয়েছে...")
    bot.infinity_polling()