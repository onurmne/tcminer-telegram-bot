#!/usr/bin/env python3
"""
LTCMiner Telegram Bot
- 4 languages: TR, EN, RU, TH
- Language preference remembered
- Referral link hidden (URL button)
- Auto reminders every 2 days + LTC price card
- Admin panel
- Always returns to main menu after actions
"""

import logging
import os
import threading
import asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
import sqlite3
import io
import requests
from datetime import datetime, timedelta
from typing import Optional, Any
from contextlib import contextmanager

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    JobQueue,
    filters,
)
from PIL import Image, ImageDraw, ImageFont

# ==================== CONFIG ====================
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")  # Set this in Render Environment
ADMIN_ID = 6933618439                       # Senin Telegram ID'n (sayı)

# Referral link — Render Environment'tan oku (kod değiştirmeden link değiştirebilirsin)
# Env yoksa varsayılan eski link kullanılır
REFERRAL_URL = os.environ.get("REFERRAL_URL", "https://h1.nu/1Cd4q").strip()

# Veritabanı:
# - Render'da PostgreSQL ekleyip DATABASE_URL verirsen kalıcı olur (önerilen)
# - Yoksa SQLite kullanılır (Render free'de her redeploy'da silinir!)
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
DB_PATH = "ltcminer_bot.db"
USE_POSTGRES = bool(DATABASE_URL)

# Log ayarı
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ==================== TRANSLATIONS ====================
TEXTS = {
    "tr": {
        "welcome": "Hoş geldiniz!\n\nLütfen dilinizi seçin:",
        "lang_set": "✅ Dil Türkçe olarak ayarlandı.",
        "main_menu": (
            "LTCMiner ile bulutta Litecoin kazmaya başlayın.\n\n"
            "Donanım yok, elektrik faturası yok, gürültü yok.\n"
            "Sadece kayıt ol, planını seç ve bakiyenin her saniye arttığını izle.\n\n"
            "Ne yapmak istersin?"
        ),
        "what_is": (
            "📌 <b>LTCMiner Nedir?</b>\n\n"
            "LTCMiner, Litecoin’i bulutta kazdıran bir platformdur.\n\n"
            "• Fiziksel cihaz almana gerek yok\n"
            "• Elektrik ve soğutma derdi yok\n"
            "• 7/24 çalışır\n"
            "• Bakiyen her saniye güncellenir\n"
            "• İstediğin zaman kendi cüzdanına çekebilirsin\n\n"
            "Kayıt olduktan sonra ücretsiz planla hemen başlayabilir, daha sonra yükseltebilirsin."
        ),
        "plans": (
            "💰 <b>Güncel Planlar</b> (tahmini kazançlar)\n\n"
            "• <b>Cloud Free</b> → 5 MH/s\n"
            "  Fiyat: Ücretsiz\n\n"
            "• <b>Cloud v1</b> → 50 MH/s\n"
            "  Fiyat: $14.99\n"
            "  Tahmini günlük: ≈ $0.99 | Aylık: ≈ $29.99\n"
            "  Süre: 12 ay\n\n"
            "• <b>Cloud v2</b> → 200 MH/s\n"
            "  Fiyat: $49.99\n"
            "  Tahmini günlük: ≈ $4.40 | Aylık: ≈ $132.99\n"
            "  Süre: 12 ay\n\n"
            "• <b>Cloud v3</b> → 1.000 MH/s\n"
            "  Fiyat: $149.99\n"
            "  Tahmini günlük: ≈ $22 | Aylık: ≈ $659.99\n"
            "  Süre: 12 ay\n\n"
            "• <b>Cloud v4 (En Popüler)</b> → 9.000 MH/s\n"
            "  Fiyat: $299.99\n"
            "  Tahmini günlük: ≈ $129.99 | Aylık: ≈ $3.999\n"
            "  Süre: 12 ay | Sınırsız çekim\n\n"
            "• <b>Cloud v5</b> → 90.000 MH/s\n"
            "  Fiyat: $5.999\n"
            "  Tahmini günlük: ≈ $1.999 | Aylık: ≈ $59.999\n"
            "  Süre: 12 ay\n\n"
            "<i>Not: Kazançlar tahmini olup Litecoin fiyatı ve ağ zorluğuna göre değişir.</i>"
        ),
        "benefits": (
            "📊 <b>Neden LTCMiner?</b>\n\n"
            "✅ Donanım maliyeti yok\n"
            "✅ Elektrik faturası yok\n"
            "✅ Gürültü ve ısı sorunu yok\n"
            "✅ Bakiyen saniye saniye artar\n"
            "✅ Çekim kendi cüzdanına yapılır\n"
            "✅ 7/24 çalışan altyapı\n"
            "✅ Ücretsiz planla deneme imkânı\n"
            "✅ Şeffaf tahminler"
        ),
        "faq": (
            "❓ <b>Sık Sorulanlar</b>\n\n"
            "<b>Soru:</b> Gerçekten donanıma ihtiyacım var mı?\n"
            "<b>Cevap:</b> Hayır. Her şey bulutta çalışıyor.\n\n"
            "<b>Soru:</b> Ne zaman çekim yapabilirim?\n"
            "<b>Cevap:</b> Minimum tutara ulaştığında istediğin zaman kendi cüzdanına çekebilirsin.\n\n"
            "<b>Soru:</b> Ücretsiz plan var mı?\n"
            "<b>Cevap:</b> Evet, kayıt olunca hemen başlıyorsun.\n\n"
            "<b>Soru:</b> Kazanç garantili mi?\n"
            "<b>Cevap:</b> Hayır. Tüm rakamlar tahmindir ve piyasa + ağ zorluğuna göre değişir.\n\n"
            "<b>Soru:</b> Güvenli mi?\n"
            "<b>Cevap:</b> Platform kendi altyapısını kullanır. Yine de kripto yatırımlarında dikkatli olun."
        ),
        "registered": "✅ Tebrikler! Kayıt olduğun için teşekkürler.\nArtık hatırlatma mesajı göndermeyeceğim.",
        "already_registered": "Zaten kayıtlı olarak işaretlendin. Hatırlatmalar kapalı.",
        "reminder": (
            "Hâlâ düşünüyor musun?\n\n"
            "LTCMiner’de ücretsiz planla hemen başlayabilirsin.\n"
            "Donanım yok, gürültü yok, bakiyen saniye saniye artıyor.\n\n"
            "Güncel Litecoin fiyatı:"
        ),
        "help": (
            "🤖 <b>Bot Yardım</b>\n\n"
            "Bu bot LTCMiner platformunu tanıtır.\n\n"
            "• Dil seçebilirsin\n"
            "• Planları ve avantajları inceleyebilirsin\n"
            "• Tek tıkla kayıt sayfasına gidebilirsin\n"
            "• Kayıt olduktan sonra “Kayıt Oldum” butonuna basarsan hatırlatmalar durur\n\n"
            "Komutlar:\n"
            "/start - Botu başlat\n"
            "/help - Bu yardım mesajı"
        ),
        "btn_what": "📌 LTCMiner Nedir?",
        "btn_plans": "💰 Planlar",
        "btn_register": "🔗 Kayıt Ol",
        "btn_benefits": "📊 Avantajlar",
        "btn_faq": "❓ Sık Sorulanlar",
        "btn_lang": "🌐 Dil Değiştir",
        "btn_registered": "✅ Kayıt Oldum",
        "btn_back": "🔙 Ana Menü",
    },
    "en": {
        "welcome": "Welcome!\n\nPlease select your language:",
        "lang_set": "✅ Language set to English.",
        "main_menu": (
            "Start mining Litecoin in the cloud with LTCMiner.\n\n"
            "No hardware, no electricity bills, no noise.\n"
            "Just register, choose a plan and watch your balance grow every second.\n\n"
            "What would you like to do?"
        ),
        "what_is": (
            "📌 <b>What is LTCMiner?</b>\n\n"
            "LTCMiner is a platform that lets you mine Litecoin in the cloud.\n\n"
            "• No physical hardware needed\n"
            "• No electricity or cooling costs\n"
            "• Runs 24/7\n"
            "• Balance updates every second\n"
            "• Withdraw to your own wallet anytime\n\n"
            "After registration you can start with the free plan and upgrade later."
        ),
        "plans": (
            "💰 <b>Current Plans</b> (estimated earnings)\n\n"
            "• <b>Cloud Free</b> → 5 MH/s\n"
            "  Price: Free\n\n"
            "• <b>Cloud v1</b> → 50 MH/s\n"
            "  Price: $14.99\n"
            "  Est. daily: ≈ $0.99 | Monthly: ≈ $29.99\n"
            "  Duration: 12 months\n\n"
            "• <b>Cloud v2</b> → 200 MH/s\n"
            "  Price: $49.99\n"
            "  Est. daily: ≈ $4.40 | Monthly: ≈ $132.99\n"
            "  Duration: 12 months\n\n"
            "• <b>Cloud v3</b> → 1,000 MH/s\n"
            "  Price: $149.99\n"
            "  Est. daily: ≈ $22 | Monthly: ≈ $659.99\n"
            "  Duration: 12 months\n\n"
            "• <b>Cloud v4 (Most Popular)</b> → 9,000 MH/s\n"
            "  Price: $299.99\n"
            "  Est. daily: ≈ $129.99 | Monthly: ≈ $3,999\n"
            "  Duration: 12 months | Unlimited withdrawals\n\n"
            "• <b>Cloud v5</b> → 90,000 MH/s\n"
            "  Price: $5,999\n"
            "  Est. daily: ≈ $1,999 | Monthly: ≈ $59,999\n"
            "  Duration: 12 months\n\n"
            "<i>Note: Earnings are estimates and depend on Litecoin price and network difficulty.</i>"
        ),
        "benefits": (
            "📊 <b>Why LTCMiner?</b>\n\n"
            "✅ No hardware cost\n"
            "✅ No electricity bills\n"
            "✅ No noise or heat issues\n"
            "✅ Balance grows every second\n"
            "✅ Withdraw to your own wallet\n"
            "✅ 24/7 infrastructure\n"
            "✅ Free plan to try\n"
            "✅ Transparent estimates"
        ),
        "faq": (
            "❓ <b>Frequently Asked Questions</b>\n\n"
            "<b>Q:</b> Do I really need hardware?\n"
            "<b>A:</b> No. Everything runs in the cloud.\n\n"
            "<b>Q:</b> When can I withdraw?\n"
            "<b>A:</b> Anytime after reaching the minimum amount, to your own wallet.\n\n"
            "<b>Q:</b> Is there a free plan?\n"
            "<b>A:</b> Yes, you start mining right after registration.\n\n"
            "<b>Q:</b> Are earnings guaranteed?\n"
            "<b>A:</b> No. All figures are estimates and depend on market and network difficulty.\n\n"
            "<b>Q:</b> Is it safe?\n"
            "<b>A:</b> The platform uses its own infrastructure. Always be careful with crypto investments."
        ),
        "registered": "✅ Congratulations! Thank you for registering.\nI will no longer send reminder messages.",
        "already_registered": "You are already marked as registered. Reminders are off.",
        "reminder": (
            "Still thinking about it?\n\n"
            "You can start with the free plan on LTCMiner right now.\n"
            "No hardware, no noise, balance grows every second.\n\n"
            "Current Litecoin price:"
        ),
        "help": (
            "🤖 <b>Bot Help</b>\n\n"
            "This bot introduces the LTCMiner platform.\n\n"
            "• You can change language\n"
            "• View plans and benefits\n"
            "• Go to registration page with one click\n"
            "• After registering, press “I Registered” to stop reminders\n\n"
            "Commands:\n"
            "/start - Start the bot\n"
            "/help - This help message"
        ),
        "btn_what": "📌 What is LTCMiner?",
        "btn_plans": "💰 Plans",
        "btn_register": "🔗 Register",
        "btn_benefits": "📊 Benefits",
        "btn_faq": "❓ FAQ",
        "btn_lang": "🌐 Change Language",
        "btn_registered": "✅ I Registered",
        "btn_back": "🔙 Main Menu",
    },
    "ru": {
        "welcome": "Добро пожаловать!\n\nПожалуйста, выберите язык:",
        "lang_set": "✅ Язык установлен на русский.",
        "main_menu": (
            "Начните майнить Litecoin в облаке с LTCMiner.\n\n"
            "Без оборудования, без счетов за электричество, без шума.\n"
            "Просто зарегистрируйтесь, выберите план и наблюдайте, как баланс растёт каждую секунду.\n\n"
            "Что вы хотите сделать?"
        ),
        "what_is": (
            "📌 <b>Что такое LTCMiner?</b>\n\n"
            "LTCMiner — это платформа для облачного майнинга Litecoin.\n\n"
            "• Не нужно покупать оборудование\n"
            "• Нет затрат на электричество и охлаждение\n"
            "• Работает 24/7\n"
            "• Баланс обновляется каждую секунду\n"
            "• Вывод на свой кошелёк в любое время\n\n"
            "После регистрации можно начать с бесплатного плана и позже улучшить."
        ),
        "plans": (
            "💰 <b>Текущие планы</b> (примерный доход)\n\n"
            "• <b>Cloud Free</b> → 5 MH/s\n"
            "  Цена: Бесплатно\n\n"
            "• <b>Cloud v1</b> → 50 MH/s\n"
            "  Цена: $14.99\n"
            "  Примерно в день: ≈ $0.99 | В месяц: ≈ $29.99\n"
            "  Срок: 12 месяцев\n\n"
            "• <b>Cloud v2</b> → 200 MH/s\n"
            "  Цена: $49.99\n"
            "  Примерно в день: ≈ $4.40 | В месяц: ≈ $132.99\n"
            "  Срок: 12 месяцев\n\n"
            "• <b>Cloud v3</b> → 1 000 MH/s\n"
            "  Цена: $149.99\n"
            "  Примерно в день: ≈ $22 | В месяц: ≈ $659.99\n"
            "  Срок: 12 месяцев\n\n"
            "• <b>Cloud v4 (Самый популярный)</b> → 9 000 MH/s\n"
            "  Цена: $299.99\n"
            "  Примерно в день: ≈ $129.99 | В месяц: ≈ $3 999\n"
            "  Срок: 12 месяцев | Безлимитный вывод\n\n"
            "• <b>Cloud v5</b> → 90 000 MH/s\n"
            "  Цена: $5 999\n"
            "  Примерно в день: ≈ $1 999 | В месяц: ≈ $59 999\n"
            "  Срок: 12 месяцев\n\n"
            "<i>Примечание: Доход является оценочным и зависит от цены Litecoin и сложности сети.</i>"
        ),
        "benefits": (
            "📊 <b>Почему LTCMiner?</b>\n\n"
            "✅ Нет затрат на оборудование\n"
            "✅ Нет счетов за электричество\n"
            "✅ Нет шума и перегрева\n"
            "✅ Баланс растёт каждую секунду\n"
            "✅ Вывод на свой кошелёк\n"
            "✅ Инфраструктура 24/7\n"
            "✅ Бесплатный план для пробы\n"
            "✅ Прозрачные оценки"
        ),
        "faq": (
            "❓ <b>Часто задаваемые вопросы</b>\n\n"
            "<b>В:</b> Нужно ли оборудование?\n"
            "<b>О:</b> Нет. Всё работает в облаке.\n\n"
            "<b>В:</b> Когда можно выводить?\n"
            "<b>О:</b> В любое время после достижения минимума на свой кошелёк.\n\n"
            "<b>В:</b> Есть бесплатный план?\n"
            "<b>О:</b> Да, майнинг начинается сразу после регистрации.\n\n"
            "<b>В:</b> Доход гарантирован?\n"
            "<b>О:</b> Нет. Все цифры — оценки и зависят от рынка и сложности сети.\n\n"
            "<b>В:</b> Это безопасно?\n"
            "<b>О:</b> Платформа использует свою инфраструктуру. Будьте осторожны с криптоинвестициями."
        ),
        "registered": "✅ Поздравляем! Спасибо за регистрацию.\nЯ больше не буду отправлять напоминания.",
        "already_registered": "Вы уже отмечены как зарегистрированный. Напоминания отключены.",
        "reminder": (
            "Всё ещё думаете?\n\n"
            "Вы можете начать с бесплатного плана на LTCMiner прямо сейчас.\n"
            "Без оборудования, без шума, баланс растёт каждую секунду.\n\n"
            "Текущая цена Litecoin:"
        ),
        "help": (
            "🤖 <b>Помощь по боту</b>\n\n"
            "Этот бот рассказывает о платформе LTCMiner.\n\n"
            "• Можно сменить язык\n"
            "• Посмотреть планы и преимущества\n"
            "• Перейти на страницу регистрации одним нажатием\n"
            "• После регистрации нажмите «Я зарегистрировался», чтобы остановить напоминания\n\n"
            "Команды:\n"
            "/start - Запустить бота\n"
            "/help - Это сообщение"
        ),
        "btn_what": "📌 Что такое LTCMiner?",
        "btn_plans": "💰 Планы",
        "btn_register": "🔗 Регистрация",
        "btn_benefits": "📊 Преимущества",
        "btn_faq": "❓ FAQ",
        "btn_lang": "🌐 Сменить язык",
        "btn_registered": "✅ Я зарегистрировался",
        "btn_back": "🔙 Главное меню",
    },
    "th": {
        "welcome": "ยินดีต้อนรับ!\n\nกรุณาเลือกภาษา:",
        "lang_set": "✅ ตั้งค่าภาษาเป็นภาษาไทยแล้ว",
        "main_menu": (
            "เริ่มขุด Litecoin บนคลาวด์กับ LTCMiner\n\n"
            "ไม่ต้องใช้อุปกรณ์ ไม่มีค่าไฟ ไม่มีเสียงรบกวน\n"
            "แค่สมัคร เลือกแผน แล้วดูยอดเงินเพิ่มขึ้นทุกวินาที\n\n"
            "คุณต้องการทำอะไร?"
        ),
        "what_is": (
            "📌 <b>LTCMiner คืออะไร?</b>\n\n"
            "LTCMiner คือแพลตฟอร์มขุด Litecoin บนคลาวด์\n\n"
            "• ไม่ต้องซื้ออุปกรณ์\n"
            "• ไม่มีค่าไฟและระบบระบายความร้อน\n"
            "• ทำงาน 24 ชั่วโมง\n"
            "• ยอดอัพเดททุกวินาที\n"
            "• ถอนเข้ากระเป๋าของคุณได้ตลอดเวลา\n\n"
            "หลังจากสมัครสามารถเริ่มด้วยแผนฟรี แล้วค่อยอัพเกรดทีหลังได้"
        ),
        "plans": (
            "💰 <b>แผนปัจจุบัน</b> (รายได้โดยประมาณ)\n\n"
            "• <b>Cloud Free</b> → 5 MH/s\n"
            "  ราคา: ฟรี\n\n"
            "• <b>Cloud v1</b> → 50 MH/s\n"
            "  ราคา: $14.99\n"
            "  โดยประมาณต่อวัน: ≈ $0.99 | ต่อเดือน: ≈ $29.99\n"
            "  ระยะเวลา: 12 เดือน\n\n"
            "• <b>Cloud v2</b> → 200 MH/s\n"
            "  ราคา: $49.99\n"
            "  โดยประมาณต่อวัน: ≈ $4.40 | ต่อเดือน: ≈ $132.99\n"
            "  ระยะเวลา: 12 เดือน\n\n"
            "• <b>Cloud v3</b> → 1,000 MH/s\n"
            "  ราคา: $149.99\n"
            "  โดยประมาณต่อวัน: ≈ $22 | ต่อเดือน: ≈ $659.99\n"
            "  ระยะเวลา: 12 เดือน\n\n"
            "• <b>Cloud v4 (ยอดนิยม)</b> → 9,000 MH/s\n"
            "  ราคา: $299.99\n"
            "  โดยประมาณต่อวัน: ≈ $129.99 | ต่อเดือน: ≈ $3,999\n"
            "  ระยะเวลา: 12 เดือน | ถอนไม่จำกัด\n\n"
            "• <b>Cloud v5</b> → 90,000 MH/s\n"
            "  ราคา: $5,999\n"
            "  โดยประมาณต่อวัน: ≈ $1,999 | ต่อเดือน: ≈ $59,999\n"
            "  ระยะเวลา: 12 เดือน\n\n"
            "<i>หมายเหตุ: รายได้เป็นเพียงประมาณการ และขึ้นอยู่กับราคา Litecoin และความยากของเครือข่าย</i>"
        ),
        "benefits": (
            "📊 <b>ทำไมต้อง LTCMiner?</b>\n\n"
            "✅ ไม่มีค่าใช้จ่ายอุปกรณ์\n"
            "✅ ไม่มีค่าไฟ\n"
            "✅ ไม่มีเสียงรบกวนหรือความร้อน\n"
            "✅ ยอดเงินเพิ่มขึ้นทุกวินาที\n"
            "✅ ถอนเข้ากระเป๋าของคุณเอง\n"
            "✅ โครงสร้างพื้นฐาน 24 ชั่วโมง\n"
            "✅ มีแผนฟรีให้ลอง\n"
            "✅ ประมาณการที่โปร่งใส"
        ),
        "faq": (
            "❓ <b>คำถามที่พบบ่อย</b>\n\n"
            "<b>ถาม:</b> ต้องใช้อุปกรณ์จริงหรือไม่?\n"
            "<b>ตอบ:</b> ไม่ ทุกอย่างทำงานบนคลาวด์\n\n"
            "<b>ถาม:</b> เมื่อไหร่ถอนได้?\n"
            "<b>ตอบ:</b> ได้ตลอดเวลาเมื่อถึงยอดขั้นต่ำ เข้ากระเป๋าของคุณเอง\n\n"
            "<b>ถาม:</b> มีแผนฟรีไหม?\n"
            "<b>ตอบ:</b> มี เริ่มขุดได้ทันทีหลังสมัคร\n\n"
            "<b>ถาม:</b> รายได้การันตีหรือไม่?\n"
            "<b>ตอบ:</b> ไม่ ตัวเลขทั้งหมดเป็นเพียงประมาณการ ขึ้นอยู่กับตลาดและความยากของเครือข่าย\n\n"
            "<b>ถาม:</b> ปลอดภัยหรือไม่?\n"
            "<b>ตอบ:</b> แพลตฟอร์มใช้โครงสร้างของตัวเอง ควรระมัดระวังในการลงทุนคริปโตเสมอ"
        ),
        "registered": "✅ ยินดีด้วย! ขอบคุณที่สมัคร\nฉันจะไม่ส่งข้อความเตือนอีกต่อไป",
        "already_registered": "คุณถูกทำเครื่องหมายว่าสมัครแล้ว การเตือนถูกปิด",
        "reminder": (
            "ยังคิดอยู่หรือเปล่า?\n\n"
            "คุณสามารถเริ่มด้วยแผนฟรีบน LTCMiner ได้เลยตอนนี้\n"
            "ไม่มีอุปกรณ์ ไม่มีเสียง ยอดเงินเพิ่มขึ้นทุกวินาที\n\n"
            "ราคา Litecoin ปัจจุบัน:"
        ),
        "help": (
            "🤖 <b>ช่วยเหลือบอท</b>\n\n"
            "บอทนี้แนะนำแพลตฟอร์ม LTCMiner\n\n"
            "• เปลี่ยนภาษาได้\n"
            "• ดูแผนและข้อดี\n"
            "• ไปหน้าสมัครได้ด้วยคลิกเดียว\n"
            "• หลังสมัครแล้ว กด “สมัครแล้ว” เพื่อหยุดการเตือน\n\n"
            "คำสั่ง:\n"
            "/start - เริ่มบอท\n"
            "/help - ข้อความช่วยเหลือนี้"
        ),
        "btn_what": "📌 LTCMiner คืออะไร?",
        "btn_plans": "💰 แผน",
        "btn_register": "🔗 สมัคร",
        "btn_benefits": "📊 ข้อดี",
        "btn_faq": "❓ คำถามที่พบบ่อย",
        "btn_lang": "🌐 เปลี่ยนภาษา",
        "btn_registered": "✅ สมัครแล้ว",
        "btn_back": "🔙 เมนูหลัก",
    },
}

# ==================== DATABASE ====================
# Postgres (kalıcı) veya SQLite (geçici) desteği

def _pg_connect():
    import psycopg2
    # Render DATABASE_URL bazen postgres:// ile gelir, psycopg2 postgresql:// ister
    url = DATABASE_URL
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return psycopg2.connect(url)

@contextmanager
def db_conn():
    """Bağlantı context manager. Postgres veya SQLite."""
    if USE_POSTGRES:
        conn = _pg_connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(DB_PATH)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

def _placeholder():
    """Postgres %s, SQLite ? kullanır."""
    return "%s" if USE_POSTGRES else "?"

def init_db():
    with db_conn() as conn:
        c = conn.cursor()
        if USE_POSTGRES:
            c.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    language TEXT DEFAULT 'tr',
                    is_registered INTEGER DEFAULT 0,
                    last_reminder TEXT,
                    joined_at TEXT,
                    username TEXT,
                    full_name TEXT
                )
            """)
            logger.info("PostgreSQL veritabanı hazır (kalıcı).")
        else:
            c.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    language TEXT DEFAULT 'tr',
                    is_registered INTEGER DEFAULT 0,
                    last_reminder TEXT,
                    joined_at TEXT,
                    username TEXT,
                    full_name TEXT
                )
            """)
            logger.warning(
                "SQLite kullanılıyor. Render free'de her redeploy'da kullanıcılar SİLİNİR. "
                "Kalıcı olması için Render'da PostgreSQL ekleyip DATABASE_URL env değişkenini ayarla."
            )

def get_user(user_id: int) -> Optional[dict]:
    ph = _placeholder()
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            f"SELECT user_id, language, is_registered, last_reminder, joined_at, username, full_name FROM users WHERE user_id = {ph}",
            (user_id,),
        )
        row = c.fetchone()
    if row:
        return {
            "user_id": row[0],
            "language": row[1],
            "is_registered": bool(row[2]),
            "last_reminder": row[3],
            "joined_at": row[4],
            "username": row[5],
            "full_name": row[6],
        }
    return None

def create_user(user_id: int, username: str = None, full_name: str = None):
    ph = _placeholder()
    with db_conn() as conn:
        c = conn.cursor()
        if USE_POSTGRES:
            c.execute(
                f"INSERT INTO users (user_id, language, is_registered, joined_at, username, full_name) "
                f"VALUES ({ph}, 'tr', 0, {ph}, {ph}, {ph}) ON CONFLICT (user_id) DO NOTHING",
                (user_id, datetime.utcnow().isoformat(), username, full_name),
            )
        else:
            c.execute(
                f"INSERT OR IGNORE INTO users (user_id, language, is_registered, joined_at, username, full_name) "
                f"VALUES ({ph}, 'tr', 0, {ph}, {ph}, {ph})",
                (user_id, datetime.utcnow().isoformat(), username, full_name),
            )

def set_language(user_id: int, lang: str):
    ph = _placeholder()
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(f"UPDATE users SET language = {ph} WHERE user_id = {ph}", (lang, user_id))

def set_registered(user_id: int):
    ph = _placeholder()
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(f"UPDATE users SET is_registered = 1 WHERE user_id = {ph}", (user_id,))

def update_last_reminder(user_id: int):
    ph = _placeholder()
    with db_conn() as conn:
        c = conn.cursor()
        c.execute(
            f"UPDATE users SET last_reminder = {ph} WHERE user_id = {ph}",
            (datetime.utcnow().isoformat(), user_id),
        )

def get_all_unregistered():
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT user_id, language, last_reminder FROM users WHERE is_registered = 0")
        rows = c.fetchall()
    return rows

def get_all_user_ids():
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT user_id FROM users")
        rows = c.fetchall()
    return [row[0] for row in rows]

def get_stats():
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM users")
        total = c.fetchone()[0]
        c.execute("SELECT language, COUNT(*) FROM users GROUP BY language")
        langs = dict(c.fetchall())
        c.execute("SELECT COUNT(*) FROM users WHERE is_registered = 1")
        registered = c.fetchone()[0]
        if USE_POSTGRES:
            c.execute("SELECT COUNT(*) FROM users WHERE joined_at::date = CURRENT_DATE")
        else:
            c.execute("SELECT COUNT(*) FROM users WHERE date(joined_at) = date('now')")
        today = c.fetchone()[0]
    return total, langs, registered, today

# ==================== KEYBOARDS ====================
def lang_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🇹🇷 Türkçe", callback_data="lang_tr"),
            InlineKeyboardButton("🇬🇧 English", callback_data="lang_en"),
        ],
        [
            InlineKeyboardButton("🇷🇺 Русский", callback_data="lang_ru"),
            InlineKeyboardButton("🇹🇭 ไทย", callback_data="lang_th"),
        ],
    ])

def main_menu_keyboard(lang: str, is_registered: bool = False):
    t = TEXTS[lang]
    buttons = [
        [
            InlineKeyboardButton(t["btn_what"], callback_data="menu_what"),
            InlineKeyboardButton(t["btn_plans"], callback_data="menu_plans"),
        ],
        [
            InlineKeyboardButton(t["btn_register"], url=REFERRAL_URL),
            InlineKeyboardButton(t["btn_benefits"], callback_data="menu_benefits"),
        ],
        [
            InlineKeyboardButton(t["btn_faq"], callback_data="menu_faq"),
            InlineKeyboardButton(t["btn_lang"], callback_data="menu_lang"),
        ],
    ]
    if not is_registered:
        buttons.append([InlineKeyboardButton(t["btn_registered"], callback_data="menu_registered")])
    return InlineKeyboardMarkup(buttons)

def back_keyboard(lang: str):
    t = TEXTS[lang]
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(t["btn_back"], callback_data="menu_main")]
    ])

# ==================== LTC PRICE + IMAGE ====================
def get_ltc_price() -> tuple[float, float]:
    """Returns (price_usd, change_24h_percent). On failure returns (0.0, 0.0)."""
    try:
        r = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={
                "ids": "litecoin",
                "vs_currencies": "usd",
                "include_24hr_change": "true",
            },
            headers={
                "User-Agent": "LTCMinerBot/1.0",
                "Accept": "application/json",
            },
            timeout=15,
        )
        if r.status_code != 200:
            logger.error(f"CoinGecko HTTP {r.status_code}: {r.text[:200]}")
            return 0.0, 0.0
        data = r.json().get("litecoin")
        if not data or "usd" not in data:
            logger.error(f"Unexpected CoinGecko response: {r.text[:300]}")
            return 0.0, 0.0
        price = float(data["usd"])
        change = float(data.get("usd_24h_change") or 0)
        return price, change
    except Exception as e:
        logger.error(f"Price fetch error: {e}")
        return 0.0, 0.0

def create_price_card(price: float, change: float) -> bytes:
    """Create a nice LTC price card image and return as bytes"""
    width, height = 600, 320
    img = Image.new("RGB", (width, height), color=(18, 18, 24))
    draw = ImageDraw.Draw(img)

    # Colors
    accent = (100, 180, 255)
    green = (46, 204, 113)
    red = (231, 76, 60)
    white = (255, 255, 255)
    gray = (160, 160, 170)

    # Try to load a font, fallback to default
    try:
        font_large = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 56)
        font_medium = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        font_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
    except:
        font_large = ImageFont.load_default()
        font_medium = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Header
    draw.text((30, 30), "LITECOIN", font=font_medium, fill=accent)
    draw.text((30, 70), "LTC / USD", font=font_small, fill=gray)

    # Price
    price_text = f"${price:,.2f}"
    draw.text((30, 120), price_text, font=font_large, fill=white)

    # 24h change
    change_color = green if change >= 0 else red
    sign = "+" if change >= 0 else ""
    change_text = f"{sign}{change:.2f}% (24h)"
    draw.text((30, 200), change_text, font=font_medium, fill=change_color)

    # Footer
    draw.text((30, 270), "Live price • Powered by CoinGecko", font=font_small, fill=gray)

    # Decorative line
    draw.rectangle([30, 250, 570, 253], fill=accent)

    # Convert to bytes
    bio = io.BytesIO()
    img.save(bio, format="PNG")
    bio.seek(0)
    return bio.getvalue()

# ==================== HANDLERS ====================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    db_user = get_user(user_id)

    if not db_user:
        create_user(user_id, user.username, user.full_name)
        # Notify admin
        try:
            await context.bot.send_message(
                ADMIN_ID,
                f"🆕 Yeni kullanıcı!\n\n"
                f"İsim: {user.full_name}\n"
                f"Username: @{user.username or 'yok'}\n"
                f"ID: `{user_id}`",
                parse_mode="Markdown"
            )
        except Exception:
            pass
        await update.message.reply_text(
            TEXTS["tr"]["welcome"],
            reply_markup=lang_keyboard()
        )
    else:
        lang = db_user["language"]
        await update.message.reply_text(
            TEXTS[lang]["main_menu"],
            reply_markup=main_menu_keyboard(lang, db_user["is_registered"]),
            parse_mode="HTML"
        )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    db_user = get_user(user_id)
    lang = db_user["language"] if db_user else "tr"
    await update.message.reply_text(
        TEXTS[lang]["help"],
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(lang, db_user["is_registered"] if db_user else False)
    )

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id
    db_user = get_user(user_id)

    if not db_user:
        create_user(user_id, query.from_user.username, query.from_user.full_name)
        db_user = get_user(user_id)

    lang = db_user["language"]

    # Language selection
    if data.startswith("lang_"):
        new_lang = data.split("_")[1]
        set_language(user_id, new_lang)
        lang = new_lang
        await query.edit_message_text(
            TEXTS[lang]["lang_set"] + "\n\n" + TEXTS[lang]["main_menu"],
            reply_markup=main_menu_keyboard(lang, db_user["is_registered"]),
            parse_mode="HTML"
        )
        return

    # Main menu
    if data == "menu_main":
        await query.edit_message_text(
            TEXTS[lang]["main_menu"],
            reply_markup=main_menu_keyboard(lang, db_user["is_registered"]),
            parse_mode="HTML"
        )
        return

    # Content pages → then back to main menu option
    if data == "menu_what":
        await query.edit_message_text(
            TEXTS[lang]["what_is"],
            reply_markup=back_keyboard(lang),
            parse_mode="HTML"
        )
        return

    if data == "menu_plans":
        await query.edit_message_text(
            TEXTS[lang]["plans"],
            reply_markup=back_keyboard(lang),
            parse_mode="HTML"
        )
        return

    if data == "menu_benefits":
        await query.edit_message_text(
            TEXTS[lang]["benefits"],
            reply_markup=back_keyboard(lang),
            parse_mode="HTML"
        )
        return

    if data == "menu_faq":
        await query.edit_message_text(
            TEXTS[lang]["faq"],
            reply_markup=back_keyboard(lang),
            parse_mode="HTML"
        )
        return

    if data == "menu_lang":
        await query.edit_message_text(
            TEXTS[lang]["welcome"],
            reply_markup=lang_keyboard()
        )
        return

    if data == "menu_registered":
        if db_user["is_registered"]:
            text = TEXTS[lang]["already_registered"]
        else:
            set_registered(user_id)
            text = TEXTS[lang]["registered"]
        await query.edit_message_text(
            text + "\n\n" + TEXTS[lang]["main_menu"],
            reply_markup=main_menu_keyboard(lang, True),
            parse_mode="HTML"
        )
        return

# ==================== ADMIN ====================
async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    total, langs, registered, today = get_stats()
    db_type = "PostgreSQL (kalıcı ✅)" if USE_POSTGRES else "SQLite (geçici ⚠️ redeploy'da silinir)"
    text = (
        f"📊 <b>Bot İstatistikleri</b>\n\n"
        f"Toplam kullanıcı: <b>{total}</b>\n"
        f"Bugün katılan: <b>{today}</b>\n"
        f"Kayıtlı (hatırlatma kapalı): <b>{registered}</b>\n\n"
        f"<b>Dil dağılımı:</b>\n"
    )
    for lang, count in langs.items():
        text += f"• {lang.upper()}: {count}\n"
    text += (
        f"\n<b>Veritabanı:</b> {db_type}\n"
        f"<b>Referral link:</b>\n<code>{REFERRAL_URL}</code>"
    )
    await update.message.reply_text(text, parse_mode="HTML")

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /broadcast destekleri:
    1) Sadece metin: /broadcast mesaj
    2) Fotoğraf + caption: fotoğraf gönder, caption'a /broadcast mesaj yaz
    3) Bir fotoğrafa yanıt verip /broadcast mesaj yaz
    """
    if update.effective_user.id != ADMIN_ID:
        return

    msg = update.message
    if not msg:
        return

    # --- Metin çıkar ---
    text = ""
    if context.args:
        text = " ".join(context.args).strip()
    elif msg.caption:
        # Caption: "/broadcast ...." veya sadece metin
        cap = msg.caption.strip()
        # /broadcast@BotName veya /broadcast
        for prefix in (f"/broadcast@{context.bot.username}", "/broadcast"):
            if cap.lower().startswith(prefix.lower()):
                text = cap[len(prefix):].strip()
                break
        else:
            text = cap
    elif msg.text and not msg.text.lower().startswith("/broadcast"):
        text = msg.text.strip()

    # --- Fotoğraf çıkar ---
    photo_file_id = None
    if msg.photo:
        photo_file_id = msg.photo[-1].file_id
    elif msg.reply_to_message and msg.reply_to_message.photo:
        photo_file_id = msg.reply_to_message.photo[-1].file_id
        if not text and msg.reply_to_message.caption:
            text = msg.reply_to_message.caption

    if not text and not photo_file_id:
        await msg.reply_text(
            "📢 <b>Broadcast kullanımı:</b>\n\n"
            "1️⃣ Sadece metin:\n"
            "<code>/broadcast Merhaba herkese!</code>\n\n"
            "2️⃣ Fotoğraflı (önerilen):\n"
            "• Fotoğraf seç → Caption (açıklama) kısmına yaz:\n"
            "  <code>/broadcast Kampanya başladı!</code>\n"
            "  sonra gönder\n\n"
            "3️⃣ Yanıtla:\n"
            "• Bir fotoğrafa yanıt ver → <code>/broadcast mesajın</code>\n\n"
            "⚠️ Caption en fazla 1024 karakter olabilir.",
            parse_mode="HTML",
        )
        return

    # Hemen bilgi ver (uzun sürerse kullanıcı bekler)
    status = await msg.reply_text("⏳ Broadcast başlıyor, lütfen bekle...")

    users = get_all_user_ids()
    success = 0
    fail = 0
    errors = []

    for uid in users:
        try:
            if photo_file_id:
                await context.bot.send_photo(
                    chat_id=uid,
                    photo=photo_file_id,
                    caption=text if text else None,
                )
            else:
                await context.bot.send_message(chat_id=uid, text=text)
            success += 1
            await asyncio.sleep(0.05)
        except Exception as e:
            fail += 1
            if len(errors) < 5:
                errors.append(f"{uid}: {type(e).__name__}")

    err_text = ""
    if errors:
        err_text = "\n\nÖrnek hatalar:\n" + "\n".join(errors)

    await status.edit_text(
        f"✅ Broadcast tamamlandı.\n"
        f"Başarılı: {success}\n"
        f"Başarısız: {fail}\n"
        f"{'📷 Fotoğraflı gönderildi' if photo_file_id else '📝 Sadece metin'}"
        f"{err_text}"
    )

# ==================== REMINDER JOB ====================
async def send_reminders(context: ContextTypes.DEFAULT_TYPE):
    users = get_all_unregistered()
    if not users:
        return

    now = datetime.utcnow()

    # Fiyatı sadece 1 kez çek (her kullanıcı için ayrı istek rate-limit'e düşürüyordu → 0 gösteriyordu)
    price, change = get_ltc_price()
    card_bytes = None
    if price > 0:
        try:
            card_bytes = create_price_card(price, change)
        except Exception as e:
            logger.error(f"Price card creation failed: {e}")
    else:
        logger.warning("LTC price could not be fetched (0). Reminders will be sent as text only.")

    for user_id, language, last_reminder in users:
        # Check if 2 days passed
        if last_reminder:
            try:
                last = datetime.fromisoformat(last_reminder)
                if now - last < timedelta(days=2):
                    continue
            except Exception:
                pass

        lang = language if language in TEXTS else "tr"
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(TEXTS[lang]["btn_register"], url=REFERRAL_URL)],
            [InlineKeyboardButton(TEXTS[lang]["btn_registered"], callback_data="menu_registered")],
        ])

        try:
            if card_bytes:
                await context.bot.send_photo(
                    chat_id=user_id,
                    photo=card_bytes,
                    caption=TEXTS[lang]["reminder"],
                    reply_markup=keyboard,
                )
            else:
                # Fiyat alınamadıysa sadece metin gönder
                text = TEXTS[lang]["reminder"]
                if price > 0:
                    text += f"\n\n${price:,.2f} ({change:+.2f}% 24h)"
                await context.bot.send_message(
                    chat_id=user_id,
                    text=text,
                    reply_markup=keyboard,
                )
            update_last_reminder(user_id)
            await asyncio.sleep(0.05)  # flood limit koruması
        except Exception as e:
            logger.error(f"Reminder failed for {user_id}: {e}")

# ==================== HEALTH CHECK (RENDER) ====================

class HealthHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        self.send_health_response(send_body=True)

    def do_HEAD(self):
        self.send_health_response(send_body=False)

    def send_health_response(self, send_body=True):
        if self.path not in ("/", "/health"):
            self.send_response(404)
            self.end_headers()
            return

        body = b"OK - LTCMiner Telegram Bot is running"

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()

        if send_body:
            self.wfile.write(body)

    def log_message(self, format, *args):
        return


def start_health_server():
    port = int(os.environ.get("PORT", "10000"))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()
    
# ==================== MAIN ====================
def main():
    init_db()
    threading.Thread(target=start_health_server, daemon=True).start()

    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is missing. Set it in Render Environment.")

    app = Application.builder().token(BOT_TOKEN).build()

    # Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("stats", stats_command))
    # Metin komutu
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    # Fotoğraf + caption'daki /broadcast (CommandHandler caption'ı YAKALAMAZ!)
    app.add_handler(
        MessageHandler(
            filters.PHOTO & filters.CaptionRegex(r"(?i)^/broadcast(?:@\w+)?"),
            broadcast_command,
        )
    )
    app.add_handler(CallbackQueryHandler(callback_handler))

    # Job: every 6 hours check for reminders (to be precise enough for 2-day interval)
    job_queue: JobQueue = app.job_queue
    job_queue.run_repeating(send_reminders, interval=6 * 60 * 60, first=30)

    print("Bot başlatılıyor...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
