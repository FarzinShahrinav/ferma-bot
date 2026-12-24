import asyncio
import sqlite3
import math
import logging
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# ================= НАСТРОЙКИ БОССА =================
BOT_TOKEN = "9204333640:AAEaLDO75c0e2IGWUMt112D36-wPhC1GfuM"
BOSS_ID = 8229734331
FARM_LAT = 38.536828
FARM_LON = 68.339314
MAX_DISTANCE_M = 150

SHIFT_START_HOUR = 8
LATE_GRACE_MIN = 15
MAX_WARNINGS = 2
FINE_MINOR = 25
FINE_MAJOR = 110
SPOT_CHECK_MIN = 5

FEED_FEMALE_G = 33
FEED_MALE_G = 28
CYCLE_DAYS = 270
INCUBATOR_ALERT_DAYS = 45
BAG_WEIGHT_KG = 40
BASE_SALARY = 1000
PROFIT_PERCENT = 0.15
ALERT_BAGS = 4
IDLE_LIMIT_MIN = 90
# ===================================================

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler(timezone="Asia/Dushanbe")

TEXTS = {
    "ru": {
        "welcome": "👋 Рабочий кабинет открыт! Соблюдай дисциплину (2 предупреждения -> штраф), показывай термометр в кружочках!",
        "btn_open": "🟢 Открыть смену (слот)",
        "btn_close": "🔴 Закрыть смену (слот)",
        "btn_spot": "⚡ Сдать внезапную проверку",
        "btn_feed_help": "🌾 Сдать помощь с кормом",
        "btn_s1": "1️⃣ Кормушки, вода и свет",
        "btn_s2": "2️⃣ Взвесить корм на весах",
        "btn_s3": "3️⃣ Уборка и чистота сарая",
        "btn_s4": "4️⃣ Сбор яиц и проверка лотков",
        "btn_bag": "🛍 Закончился мешок корма",
        "btn_meat": "🔪 Забой на мясо",
        "btn_dead": "💀 Падеж (умерла птица)",
        "btn_broken": "🥚💥 Брак яйца",
        "btn_deliv": "📦 Сдать доставку",
        "btn_sal": "✅ Подтвердить получение ЗП",
        "btn_lang": "🌐 Сменить язык / Til / Забон",
        "btn_geo": "📍 Отправить геолокацию",
        "ask_geo": "📍 **Шаг 1:** Отправь геолокацию сарая:",
        "far_away": "⛔ Ты в {dist} м от сарая! Подойди ближе.",
        "ask_open_circle": "🎥 **Шаг 2:** Запиши **кружочек**: лицо, имя и **термометр**!",
        "shift_opened": "✅ Смена открыта в **{t}**!",
        "spot_alert": "🚨 **ПРОВЕРКА ОТ БОССА!** За 5 минут (до **{dead}**) нажми «⚡ Сдать внезапную проверку» и сними кружочек (лицо + термометр + вода)!",
        "spot_ask": "🎥 Срочно запиши **кружочек**: лицо, термометр и вода в поилках!",
        "spot_ok": "✅ **Проверка пройдена вовремя!**",
        "s1_ask": "🎥 **Кружочек**: кормушки, вода и свет.",
        "s2_ask": "🎥 Норма: **{kg:.2f} кг** (👩 {f_kg:.2f} + 👨 {m_kg:.2f}). Запиши **кружочек** с весами и лицом!",
        "s3_ask": "🎥 **Кружочек**: уборка поддонов и пола.",
        "s4_ask": "🎥 **Кружочек**: покажи собранные лотки.",
        "s4_num": "📦 Сколько целых лотков собрал?",
        "bag_1": "🎥 **Шаг 1/2:** **Кружочек** с пустым мешком и лицом:",
        "bag_2": "📸 **Шаг 2/2:** **Фото** мешка в стопке пустых:",
        "bag_done": "✅ Мешок списан!",
        "broken_1": "📸 **Фото** сломанных яиц отдельно:",
        "broken_2": "Сколько штук?",
        "close_missing": "⛔ Не сданы кружочки:\n",
        "close_ask": "🎥 Финальный **кружочек**: термометр и закрытый сарай.",
        "close_done": "🏁 Смена закрыта в **{t}**!",
        "idle_warn": "⚠️ **БОСС:** Больше 1,5 часов нет отчетов на смене!",
        "sal_ask_1": "🎥 **Шаг 1/2:** **Кружочек**: скажи, что получил ЗП (назови дату и час):",
        "sal_ask_2": "📸 **Шаг 2/2:** **Фото** твоей подписи в блокноте Шефа:",
        "sal_done": "✅ Отправлено Шефу!"
    },
    "tj": {
        "welcome": "👋 Кабинети корӣ кушода шуд! Интизомро риоя кун, дар кружок термометрро нишон деҳ!",
        "btn_open": "🟢 Кушодани смена (слот)",
        "btn_close": "🔴 Пӯшидани смена (слот)",
        "btn_spot": "⚡ Супоридани санҷиши ногаҳонӣ",
        "btn_feed_help": "🌾 Супоридани кӯмак бо хӯрок",
        "btn_s1": "1️⃣ Хӯрокдонҳо, об ва чароғ",
        "btn_s2": "2️⃣ Баркашидани хӯрок дар тарозу",
        "btn_s3": "3️⃣ Тоза кардани сарой",
        "btn_s4": "4️⃣ Ҷамъоварии тухм ва лотокҳо",
        "btn_bag": "🛍 Халтаи хӯрок тамом шуд",
        "btn_meat": "🔪 Забҳ барои гӯшт",
        "btn_dead": "💀 Талафот (бедона мурд)",
        "btn_broken": "🥚💥 Тухми шикаста",
        "btn_deliv": "📦 Супоридани доставка",
        "btn_sal": "✅ Тасдиқи гирифтани маош",
        "btn_lang": "🌐 Иваз кардани забон / Язык",
        "btn_geo": "📍 Фиристодани геолокатсия",
        "ask_geo": "📍 **Қадами 1:** Геолокатсияро фирист:",
        "far_away": "⛔ Ту аз сарой дур ҳастӣ ({dist} м)!",
        "ask_open_circle": "🎥 **Қадами 2:** **Кружок**: рӯй, ном ва **термометр**!",
        "shift_opened": "✅ Смена соати **{t}** кушода шуд!",
        "spot_alert": "🚨 **САНҶИШИ БОСС!** Дар 5 дақиқа (то **{dead}**) кружок сабт кун (рӯй + термометр + об)!",
        "spot_ask": "🎥 Зуд **кружок** сабт кун: рӯй, термометр ва об!",
        "spot_ok": "✅ **Санҷиш гузашт!**",
        "s1_ask": "🎥 **Кружок**: хӯрокдонҳо, об ва чароғ.",
        "s2_ask": "🎥 Меъёр: **{kg:.2f} кг** (👩 {f_kg:.2f} + 👨 {m_kg:.2f}). **Кружок** бо тарозу ва рӯй!",
        "s3_ask": "🎥 **Кружок**: тозагии сарой.",
        "s4_ask": "🎥 **Кружок**: лотокҳои тухм.",
        "s4_num": "📦 Чанд лоток ҷамъ шуд?",
        "bag_1": "🎥 **Қадами 1/2:** **Кружок** бо халтаи холӣ ва рӯй:",
        "bag_2": "📸 **Қадами 2/2:** **Акси** халта дар ҷояш:",
        "bag_done": "✅ Сабт шуд!",
        "broken_1": "📸 **Акси** тухмҳои шикаста:",
        "broken_2": "Чанд дона?",
        "close_missing": "⛔ Ин кружокҳо намерасанд:\n",
        "close_ask": "🎥 **Кружоки** охирин: термометр ва саройи баста.",
        "close_done": "🏁 Смена соати **{t}** пӯшида шуд!",
        "idle_warn": "⚠️ **БОСС:** Зиёда аз 1,5 соат ҳисобот нест!",
        "sal_ask_1": "🎥 **Қадами 1/2:** **Кружок**: гирифтани маошро бо сана ва соат гӯй:",
        "sal_ask_2": "📸 **Қадами 2/2:** **Акси** имзо дар дафтари Шеф:",
        "sal_done": "✅ Фиристода шуд!"
    },
    "uz": {
        "welcome": "👋 Ish kabineti ochildi! Intizomga rioya qiling, krujokda termometrni ko'rsating!",
        "btn_open": "🟢 Smenani ochish (slot)",
        "btn_close": "🔴 Smenani yopish (slot)",
        "btn_spot": "⚡ To'satdan tekshiruvni topshirish",
        "btn_feed_help": "🌾 Yem yordamini topshirish",
        "btn_s1": "1️⃣ Oxurlar, suv va chiroq",
        "btn_s2": "2️⃣ Yemni tarozida tortish",
        "btn_s3": "3️⃣ Tozalash va saroy ozodaligi",
        "btn_s4": "4️⃣ Tuxum terish va lotoklar",
        "btn_bag": "🛍 Yem qopi tugadi",
        "btn_meat": "🔪 Go'shtga so'yish",
        "btn_dead": "💀 O'lim (bedana o'ldi)",
        "btn_broken": "🥚💥 Singan tuxum",
        "btn_deliv": "📦 Yetkazib berishni topshirish",
        "btn_sal": "✅ Maosh olganini tasdiqlash",
        "btn_lang": "🌐 Tilni o'zgartirish / Язык",
        "btn_geo": "📍 Geolokatsiya yuborish",
        "ask_geo": "📍 **1-qadam:** Geolokatsiya yuboring:",
        "far_away": "⛔ Saroydan uzoqdasiz ({dist} m)!",
        "ask_open_circle": "🎥 **2-qadam:** **Krujok**: yuz, ism va **termometr**!",
        "shift_opened": "✅ Smena **{t}** da ochildi!",
        "spot_alert": "🚨 **BOSS TEKSHIRUVI!** 5 daqiqada (**{dead}** gacha) krujok yuboring (yuz + termometr + suv)!",
        "spot_ask": "🎥 Zudlik bilan **krujok**: yuz, termometr va suv!",
        "spot_ok": "✅ **Tekshiruv o'tdi!**",
        "s1_ask": "🎥 **Krujok**: oxurlar, suv va chiroq.",
        "s2_ask": "🎥 Me'yor: **{kg:.2f} kg** (👩 {f_kg:.2f} + 👨 {m_kg:.2f}). Tarozi va yuz bilan **krujok**!",
        "s3_ask": "🎥 **Krujok**: saroy tozaligi.",
        "s4_ask": "🎥 **Krujok**: tuxum lotoklari.",
        "s4_num": "📦 Nechta lotok terildi?",
        "bag_1": "🎥 **1/2-qadam:** Bo'sh qop va yuz bilan **krujok**:",
        "bag_2": "📸 **2/2-qadam:** Taxlamdagi qop **rasmi**:",
        "bag_done": "✅ Saqlandi!",
        "broken_1": "📸 Singan tuxumlar **rasmi**:",
        "broken_2": "Nechta?",
        "close_missing": "⛔ Quyidagilar topshirilmagan:\n",
        "close_ask": "🎥 Yakuniy **krujok**: termometr va yopilgan saroy.",
        "close_done": "🏁 Smena **{t}** da yopildi!",
        "idle_warn": "⚠️ **BOSS:** 1,5 soatdan beri hisobot yo'q!",
        "sal_ask_1": "🎥 **1/2-qadam:** **Krujok**: sana va soatni aytib maosh olganingizni tasdiqlang:",
        "sal_ask_2": "📸 **2/2-qadam:** Shef daftaridagi imzo **rasmi**:",
        "sal_done": "✅ Yuborildi!"
    },
    "en": {
        "welcome": "👋 Worker panel open! Follow discipline and show thermometer in video notes!",
        "btn_open": "🟢 Open Shift (Slot)",
        "btn_close": "🔴 Close Shift (Slot)",
        "btn_spot": "⚡ Submit Spot Check",
        "btn_feed_help": "🌾 Submit Feed Help",
        "btn_s1": "1️⃣ Feeders, Water & Light",
        "btn_s2": "2️⃣ Weigh Daily Feed",
        "btn_s3": "3️⃣ Clean Barn & Trays",
        "btn_s4": "4️⃣ Collect Eggs & Check Trays",
        "btn_bag": "🛍 Feed Bag Finished",
        "btn_meat": "🔪 Slaughter for Meat",
        "btn_dead": "💀 Bird Mortality (Dead)",
        "btn_broken": "🥚💥 Broken Egg",
        "btn_deliv": "📦 Complete Delivery",
        "btn_sal": "✅ Confirm Salary Receipt",
        "btn_lang": "🌐 Change Language / Язык",
        "btn_geo": "📍 Send Location",
        "ask_geo": "📍 **Step 1:** Send location:",
        "far_away": "⛔ Too far ({dist} m)!",
        "ask_open_circle": "🎥 **Step 2:** **Video note**: face, name and **thermometer**!",
        "shift_opened": "✅ Shift opened at **{t}**!",
        "spot_alert": "🚨 **SPOT CHECK!** Send video note within 5 min (until **{dead}**): face + thermometer + water!",
        "spot_ask": "🎥 **Video note** now: face, thermometer and water!",
        "spot_ok": "✅ **Passed!**",
        "s1_ask": "🎥 **Video note**: feeders, water, light.",
        "s2_ask": "🎥 Norm: **{kg:.2f} kg** (👩 {f_kg:.2f} + 👨 {m_kg:.2f}). **Video note** with scale & face!",
        "s3_ask": "🎥 **Video note**: clean barn.",
        "s4_ask": "🎥 **Video note**: collected trays.",
        "s4_num": "📦 How many full trays?",
        "bag_1": "🎥 **Step 1/2:** **Video note** with empty bag & face:",
        "bag_2": "📸 **Step 2/2:** **Photo** of stacked bag:",
        "bag_done": "✅ Recorded!",
        "broken_1": "📸 **Photo** of broken eggs:",
        "broken_2": "How many?",
        "close_missing": "⛔ Missing:\n",
        "close_ask": "🎥 Final **video note**: thermometer & locked barn.",
        "close_done": "🏁 Closed at **{t}**!",
        "idle_warn": "⚠️ **BOSS:** No reports for > 1.5 hours!",
        "sal_ask_1": "🎥 **Step 1/2:** **Video note** confirming salary with date & time:",
        "sal_ask_2": "📸 **Step 2/2:** **Photo** of signature in Boss's notebook:",
        "sal_done": "✅ Sent!"
    }
}

conn = sqlite3.connect("ferma_multilang.db")
cur = conn.cursor()
cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, val TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS workers (user_id INTEGER PRIMARY KEY, name TEXT, lang TEXT DEFAULT 'ru')")
cur.execute("CREATE TABLE IF NOT EXISTS stock (item TEXT PRIMARY KEY, qty REAL)")
cur.execute("CREATE TABLE IF NOT EXISTS finance (id INTEGER PRIMARY KEY, type TEXT, category TEXT, amount REAL, date TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS fines (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, amount REAL, reason TEXT, date_str TEXT, time_str TEXT, month_str TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS warnings (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, reason TEXT, month_str TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS work_bonuses (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, title TEXT, amount REAL, status TEXT DEFAULT 'pending', date_str TEXT, month_str TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS spot_checks (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, sent_at TEXT, deadline TEXT, status TEXT DEFAULT 'pending')")
cur.execute("CREATE TABLE IF NOT EXISTS shifts (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, date TEXT, start_time TEXT, end_time TEXT, last_activity TEXT, warned INTEGER DEFAULT 0, step1 INTEGER DEFAULT 0, step2 INTEGER DEFAULT 0, step3 INTEGER DEFAULT 0, step4 INTEGER DEFAULT 0, status TEXT DEFAULT 'open')")
cur.execute("CREATE TABLE IF NOT EXISTS deliveries (id INTEGER PRIMARY KEY AUTOINCREMENT, address TEXT, trays REAL, egg_price REAL, bonus REAL, worker_id INTEGER DEFAULT 0, status TEXT DEFAULT 'new', date TEXT)")

today_str = datetime.now().strftime("%Y-%m-%d")
cur.execute("INSERT OR IGNORE INTO settings VALUES ('females_count', '950')")
cur.execute("INSERT OR IGNORE INTO settings VALUES ('males_count', '50')")
cur.execute("INSERT OR IGNORE INTO settings VALUES ('flock_start_date', ?)", (today_str,))
for item in ['eggs_trays', 'broken_eggs', 'dead_birds', 'full_bags', 'empty_bags', 'meat_kg', 'edible_offal_kg', 'slaughtered_birds']:
    cur.execute("INSERT OR IGNORE INTO stock VALUES (?, 0)", (item,))
conn.commit()

boss_kb = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="📊 Полный Отчет: Деньги, Стадо и Склад")],
    [KeyboardButton(text="🚛 Позвать на разгрузку / замес корма"), KeyboardButton(text="⚡ Внезапная проверка")],
    [KeyboardButton(text="⚠️ Выписать штраф"), KeyboardButton(text="💳 Выплатить зарплату")],
    [KeyboardButton(text="🐔 Стадо и Мясо"), KeyboardButton(text="🥩 Продали мясо / потроха")],
    [KeyboardButton(text="🚚 Заказ на доставку"), KeyboardButton(text="💰 Прямая продажа яиц")],
    [KeyboardButton(text="🌾 Купили корм (мешки)"), KeyboardButton(text="💸 Прочий расход")],
    [KeyboardButton(text="👷 Работники")]
], resize_keyboard=True)

def get_worker_kb(uid):
    t = TEXTS[get_worker_lang(uid)]
    if get_open_shift(uid):
        return ReplyKeyboardMarkup(keyboard=[
            [KeyboardButton(text=t["btn_spot"]), KeyboardButton(text=t["btn_feed_help"])],
            [KeyboardButton(text=t["btn_s1"]), KeyboardButton(text=t["btn_s2"])],
            [KeyboardButton(text=t["btn_s3"]), KeyboardButton(text=t["btn_s4"])],
            [KeyboardButton(text=t["btn_bag"]), KeyboardButton(text=t["btn_meat"])],
            [KeyboardButton(text=t["btn_dead"]), KeyboardButton(text=t["btn_broken"])],
            [KeyboardButton(text=t["btn_deliv"]), KeyboardButton(text=t["btn_sal"])],
            [KeyboardButton(text=t["btn_close"]), KeyboardButton(text=t["btn_lang"])]
        ], resize_keyboard=True)
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text=t["btn_open"])],
        [KeyboardButton(text=t["btn_spot"]), KeyboardButton(text=t["btn_feed_help"])],
        [KeyboardButton(text=t["btn_deliv"]), KeyboardButton(text=t["btn_sal"])],
        [KeyboardButton(text=t["btn_lang"])]
    ], resize_keyboard=True)

def get_geo_kb(uid):
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=TEXTS[get_worker_lang(uid)]["btn_geo"], request_location=True)]], resize_keyboard=True)

lang_inline_kb = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang_ru"), InlineKeyboardButton(text="🇹🇯 Тоҷикӣ", callback_data="lang_tj")],
    [InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang_uz"), InlineKeyboardButton(text="🇬🇧 English", callback_data="lang_en")]
])

class Form(StatesGroup):
    wait_geo = State()
    wait_open_circle = State()
    wait_spot_circle = State()
    wait_step_circle = State()
    wait_trays_count = State()
    feed_help_type = State()
    feed_help_time = State()
    feed_help_bonus = State()
    wait_feed_help_id = State()
    wait_feed_help_circle = State()
    wait_bag_circle = State()
    wait_bag_photo = State()
    wait_dead_gender = State()
    wait_dead_count = State()
    wait_dead_circle = State()
    wait_dead_photo = State()
    wait_meat_gender = State()
    wait_meat_birds = State()
    wait_meat_circle = State()
    wait_meat_kg = State()
    wait_offal_circle = State()
    wait_offal_kg = State()
    wait_waste_photo = State()
    wait_broken_photo = State()
    wait_broken_count = State()
    wait_close_circle = State()
    deliv_id = State()
    deliv_geo = State()
    deliv_circle = State()
    deliv_invoice = State()
    wait_sal_circle = State()
    wait_sal_sign_photo = State()
    fine_worker = State()
    fine_type = State()
    fine_reason = State()
    pay_worker = State()
    pay_method = State()
    pay_card_receipt = State()
    new_worker_id = State()
    new_worker_name = State()
    del_worker_id = State()
    edit_females = State()
    edit_males = State()
    new_flock_date = State()
    meat_sell_type = State()
    meat_sell_kg = State()
    meat_sell_price = State()
    ord_addr = State()
    ord_trays = State()
    ord_price = State()
    ord_bonus = State()
    sale_trays = State()
    sale_price = State()
    feed_bags = State()
    feed_cost = State()
    exp_cat = State()
    exp_amount = State()

def is_worker(uid):
    cur.execute("SELECT name FROM workers WHERE user_id = ?", (uid,))
    r = cur.fetchone()
    return r[0] if r else None

def get_worker_lang(uid):
    cur.execute("SELECT lang FROM workers WHERE user_id = ?", (uid,))
    r = cur.fetchone()
    return r[0] if (r and r[0] in TEXTS) else "ru"

def get_open_shift(uid):
    cur.execute("SELECT * FROM shifts WHERE worker_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1", (uid,))
    return cur.fetchone()

def update_activity(uid):
    cur.execute("UPDATE shifts SET last_activity = ?, warned = 0 WHERE worker_id = ? AND status = 'open'", (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), uid))
    conn.commit()

def add_fine_record(uid, amount, reason):
    now = datetime.now()
    cur.execute("INSERT INTO fines (worker_id, amount, reason, date_str, time_str, month_str) VALUES (?, ?, ?, ?, ?, ?)",
                (uid, amount, reason, now.strftime("%d.%m.%Y"), now.strftime("%H:%M"), now.strftime("%Y-%m")))
    conn.commit()

def handle_minor_violation(uid, reason_text):
    m_pref = datetime.now().strftime("%Y-%m")
    cur.execute("SELECT COUNT(*) FROM warnings WHERE worker_id = ? AND month_str = ?", (uid, m_pref))
    w_cnt = cur.fetchone()[0]
    if w_cnt < MAX_WARNINGS:
        cur.execute("INSERT INTO warnings (worker_id, reason, month_str) VALUES (?, ?, ?)", (uid, reason_text, m_pref))
        conn.commit()
        return False, f"⚠️ **ПРЕДУПРЕЖДЕНИЕ ({w_cnt+1}/{MAX_WARNINGS})!** {reason_text}. Далее штраф -{FINE_MINOR} сом.!"
    add_fine_record(uid, FINE_MINOR, f"{reason_text} (после {MAX_WARNINGS} предупреждений)")
    return True, f"🚨 **ШТРАФ -{FINE_MINOR} СОМОНИ!** {reason_text}."

def get_flock_counts():
    cur.execute("SELECT val FROM settings WHERE key = 'females_count'")
    f = int(float(cur.fetchone()[0]))
    cur.execute("SELECT val FROM settings WHERE key = 'males_count'")
    m = int(float(cur.fetchone()[0]))
    return f, m, f + m, (f * FEED_FEMALE_G + m * FEED_MALE_G) / 1000

def get_flock_info():
    cur.execute("SELECT val FROM settings WHERE key = 'flock_start_date'")
    sdt = datetime.strptime(cur.fetchone()[0], "%Y-%m-%d")
    dp_days = (datetime.now() - sdt).days
    return sdt.strftime("%d.%m.%Y"), dp_days, round(dp_days / 30, 1), max(0, CYCLE_DAYS - dp_days), (sdt + timedelta(days=CYCLE_DAYS)).strftime("%d.%m.%Y")

def calc_distance(lat1, lon1, lat2, lon2):
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin(math.radians(lat2-lat1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(lon2-lon1)/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def get_worker_salary_details(uid):
    mp = datetime.now().strftime("%Y-%m")
    cur.execute("SELECT SUM(amount) FROM finance WHERE type = 'income' AND date LIKE ?", (f"{mp}%",))
    inc = cur.fetchone()[0] or 0
    cur.execute("SELECT SUM(amount) FROM finance WHERE type = 'expense' AND date LIKE ?", (f"{mp}%",))
    exp = cur.fetchone()[0] or 0
    bp = BASE_SALARY + (max(0, inc - exp) * PROFIT_PERCENT)
    cur.execute("SELECT SUM(bonus) FROM deliveries WHERE worker_id = ? AND status = 'done' AND date LIKE ?", (uid, f"{mp}%"))
    db = cur.fetchone()[0] or 0
    cur.execute("SELECT SUM(amount) FROM work_bonuses WHERE worker_id = ? AND status = 'done' AND month_str = ?", (uid, mp))
    fb = cur.fetchone()[0] or 0
    cur.execute("SELECT amount, reason, date_str, time_str FROM fines WHERE worker_id = ? AND month_str = ?", (uid, mp))
    fl = cur.fetchall()
    tf = sum(x[0] for x in fl)
    return bp, db, fb, fl, tf, max(0, bp + db + fb - tf)

@dp.message(Command("start"))
async def cmd_start(msg: types.Message, state: FSMContext):
    await state.clear()
    if msg.from_user.id == BOSS_ID:
        await msg.answer("👑 Панель Шефа активна!", reply_markup=boss_kb)
    elif is_worker(msg.from_user.id):
        await msg.answer("🌐 Выбери язык / Забон / Til / Language:", reply_markup=lang_inline_kb)
    else:
        await msg.answer(f"⛔ Твой ID: `{msg.from_user.id}`", parse_mode="Markdown")

@dp.message(F.text.in_([TEXTS[l]["btn_lang"] for l in TEXTS]))
async def ch_lang(msg: types.Message):
    if is_worker(msg.from_user.id): await msg.answer("🌐 Language:", reply_markup=lang_inline_kb)

@dp.callback_query(F.data.startswith("lang_"))
async def set_lang(call: types.CallbackQuery):
    uid = call.from_user.id
    if is_worker(uid):
        lang = call.data.split("_")[1]
        cur.execute("UPDATE workers SET lang = ? WHERE user_id = ?", (lang, uid))
        conn.commit()
        await call.message.answer(TEXTS[lang]["welcome"], reply_markup=get_worker_kb(uid))
    await call.answer()

@dp.message(F.text.in_([TEXTS[l]["btn_open"] for l in TEXTS]))
async def os1(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    if not is_worker(uid): return
    t = TEXTS[get_worker_lang(uid)]
    if get_open_shift(uid): return await msg.answer(t["welcome"], reply_markup=get_worker_kb(uid))
    await msg.answer(t["ask_geo"], reply_markup=get_geo_kb(uid), parse_mode="Markdown")
    await state.set_state(Form.wait_geo)

@dp.message(Form.wait_geo, F.location)
async def os2(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    t = TEXTS[get_worker_lang(uid)]
    if msg.forward_date: return
    dist = calc_distance(FARM_LAT, FARM_LON, msg.location.latitude, msg.location.longitude)
    if dist > MAX_DISTANCE_M: return await msg.answer(t["far_away"].format(dist=int(dist)), reply_markup=get_worker_kb(uid))
    await msg.forward(BOSS_ID)
    await msg.answer(t["ask_open_circle"], reply_markup=types.ReplyKeyboardRemove(), parse_mode="Markdown")
    await state.set_state(Form.wait_open_circle)

@dp.message(Form.wait_open_circle, F.video_note)
async def os3(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    t = TEXTS[get_worker_lang(uid)]
    now = datetime.now()
    nt = now.strftime("%H:%M")
    alert = ""
    if now > now.replace(hour=SHIFT_START_HOUR, minute=LATE_GRACE_MIN, second=0) and now.hour < 14:
        _, n = handle_minor_violation(uid, f"Опоздание на смену ({nt})")
        alert = f"\n{n}"
    cur.execute("INSERT INTO shifts (worker_id, date, start_time, last_activity) VALUES (?, ?, ?, ?)", (uid, now.strftime("%Y-%m-%d"), nt, now.strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    await msg.answer(t["shift_opened"].format(t=nt) + alert, reply_markup=get_worker_kb(uid), parse_mode="Markdown")
    await state.clear()
    await bot.send_message(BOSS_ID, f"🟢 **СМЕНА ОТКРЫТА** ({is_worker(uid)}) в **{nt}**{alert}", parse_mode="Markdown")
    await msg.forward(BOSS_ID)

@dp.message(F.text == "⚡ Внезапная проверка", F.from_user.id == BOSS_ID)
async def sc_boss(msg: types.Message):
    cur.execute("SELECT user_id, lang FROM workers")
    ws = cur.fetchall()
    if not ws: return await msg.answer("Нет работников.")
    now = datetime.now()
    dl = now + timedelta(minutes=SPOT_CHECK_MIN)
    ds = dl.strftime("%H:%M:%S")
    for wid, wl in ws:
        cur.execute("INSERT INTO spot_checks (worker_id, sent_at, deadline) VALUES (?, ?, ?)", (wid, now.strftime("%Y-%m-%d %H:%M:%S"), dl.strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        try: await bot.send_message(wid, TEXTS[wl if wl in TEXTS else "ru"]["spot_alert"].format(dead=ds), parse_mode="Markdown")
        except Exception: pass
    await msg.answer(f"⚡ Проверка отправлена (до {ds}).")

@dp.message(F.text.in_([TEXTS[l]["btn_spot"] for l in TEXTS]))
async def sc_w1(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    if not is_worker(uid): return
    cur.execute("SELECT id, deadline FROM spot_checks WHERE worker_id = ? AND status = 'pending' ORDER BY id DESC LIMIT 1", (uid,))
    r = cur.fetchone()
    if not r: return await msg.answer("—")
    await state.update_data(cid=r[0], dl=r[1])
    await msg.answer(TEXTS[get_worker_lang(uid)]["spot_ask"], parse_mode="Markdown")
    await state.set_state(Form.wait_spot_circle)

@dp.message(Form.wait_spot_circle, F.video_note)
async def sc_w2(msg: types.Message, state: FSMContext):
    d = await state.get_data()
    uid = msg.from_user.id
    t = TEXTS[get_worker_lang(uid)]
    now = datetime.now()
    if now <= datetime.strptime(d['dl'], "%Y-%m-%d %H:%M:%S"):
        cur.execute("UPDATE spot_checks SET status = 'passed' WHERE id = ?", (d['cid'],))
        conn.commit()
        update_activity(uid)
        await msg.answer(t["spot_ok"], reply_markup=get_worker_kb(uid), parse_mode="Markdown")
        await bot.send_message(BOSS_ID, f"✅ **ПРОВЕРКА ПРОЙДЕНА** ({is_worker(uid)})")
        await msg.forward(BOSS_ID)
    else:
        cur.execute("UPDATE spot_checks SET status = 'failed' WHERE id = ?", (d['cid'],))
        _, n = handle_minor_violation(uid, f"Опоздал на 5-мин проверку ({now.strftime('%H:%M')})")
        await msg.answer(n, reply_markup=get_worker_kb(uid), parse_mode="Markdown")
        await bot.send_message(BOSS_ID, f"🚨 **ПРОВЕРКА ПРОВАЛЕНА ({is_worker(uid)}):** {n}")
        await msg.forward(BOSS_ID)
    await state.clear()

@dp.message(F.text.in_([TEXTS[l][k] for l in TEXTS for k in ["btn_s1", "btn_s2", "btn_s3", "btn_s4"]]))
async def st1(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    if not is_worker(uid): return
    t = TEXTS[get_worker_lang(uid)]
    sh = get_open_shift(uid)
    if not sh: return await msg.answer(t["btn_open"], reply_markup=get_worker_kb(uid))
    f, m, _, dkg = get_flock_counts()
    mp = {t["btn_s1"]: ("step1", t["s1_ask"]), t["btn_s2"]: ("step2", t["s2_ask"].format(kg=dkg, f_kg=f*FEED_FEMALE_G/1000, m_kg=m*FEED_MALE_G/1000)), t["btn_s3"]: ("step3", t["s3_ask"]), t["btn_s4"]: ("step4", t["s4_ask"])}
    col, pr = mp[msg.text]
    await state.update_data(sid=sh[0], col=col, title=msg.text)
    await msg.answer(pr, parse_mode="Markdown")
    await state.set_state(Form.wait_step_circle)

@dp.message(Form.wait_step_circle, F.video_note)
async def st2(msg: types.Message, state: FSMContext):
    d = await state.get_data()
    uid = msg.from_user.id
    cur.execute(f"UPDATE shifts SET {d['col']} = 1 WHERE id = ?", (d['sid'],))
    conn.commit()
    update_activity(uid)
    await bot.send_message(BOSS_ID, f"✅ **{d['title']}** ({is_worker(uid)})", parse_mode="Markdown")
    await msg.forward(BOSS_ID)
    if d['col'] == "step4":
        await msg.answer(TEXTS[get_worker_lang(uid)]["s4_num"])
        await state.set_state(Form.wait_trays_count)
    else:
        await msg.answer("✅", reply_markup=get_worker_kb(uid))
        await state.clear()

@dp.message(Form.wait_trays_count)
async def st3(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    try:
        tr = float(msg.text.replace(",", "."))
        cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'eggs_trays'", (tr,))
        conn.commit()
        update_activity(uid)
        await msg.answer(f"✅ +{tr:.0f}", reply_markup=get_worker_kb(uid))
        await bot.send_message(BOSS_ID, f"🥚 **+{tr:.0f} лотков** на склад ({is_worker(uid)})", parse_mode="Markdown")
        await state.clear()
    except ValueError: pass

@dp.message(F.text.in_([TEXTS[l]["btn_bag"] for l in TEXTS]))
async def bg1(msg: types.Message, state: FSMContext):
    if is_worker(msg.from_user.id):
        await msg.answer(TEXTS[get_worker_lang(msg.from_user.id)]["bag_1"], parse_mode="Markdown")
        await state.set_state(Form.wait_bag_circle)

@dp.message(Form.wait_bag_circle, F.video_note)
async def bg2(msg: types.Message, state: FSMContext):
    await msg.forward(BOSS_ID)
    update_activity(msg.from_user.id)
    await msg.answer(TEXTS[get_worker_lang(msg.from_user.id)]["bag_2"], parse_mode="Markdown")
    await state.set_state(Form.wait_bag_photo)

@dp.message(Form.wait_bag_photo, F.photo)
async def bg3(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    cur.execute("UPDATE stock SET qty = MAX(0, qty - 1) WHERE item = 'full_bags'")
    cur.execute("UPDATE stock SET qty = qty + 1 WHERE item = 'empty_bags'")
    conn.commit()
    update_activity(uid)
    cur.execute("SELECT qty FROM stock WHERE item = 'full_bags'")
    fl = int(cur.fetchone()[0])
    cur.execute("SELECT qty FROM stock WHERE item = 'empty_bags'")
    el = int(cur.fetchone()[0])
    await msg.answer(TEXTS[get_worker_lang(uid)]["bag_done"], reply_markup=get_worker_kb(uid))
    await state.clear()
    await bot.send_photo(BOSS_ID, msg.photo[-1].file_id, caption=f"🛍 **МЕШОК (-1/+1)** ({is_worker(uid)})\nПолных: **{fl}** | Пустых: **{el}**", parse_mode="Markdown")

@dp.message(F.text.in_([TEXTS[l]["btn_meat"] for l in TEXTS]))
async def mt1(msg: types.Message, state: FSMContext):
    if is_worker(msg.from_user.id):
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="👩 Девочек", callback_data="kf"), InlineKeyboardButton(text="👨 Мальчиков", callback_data="km")]])
        await msg.answer("Пол / Gender:", reply_markup=kb)
        await state.set_state(Form.wait_meat_gender)

@dp.callback_query(Form.wait_meat_gender)
async def mt2(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(g="females" if call.data == "kf" else "males")
    await call.message.answer("Сколько штук? / How many birds?:")
    await state.set_state(Form.wait_meat_birds)
    await call.answer()

@dp.message(Form.wait_meat_birds)
async def mt3(msg: types.Message, state: FSMContext):
    if msg.text.isdigit():
        await state.update_data(k=int(msg.text))
        await msg.answer("🎥 **Кружочек**: ЧИСТЫЕ ТУШКИ на весах (видно цифры и лицо):")
        await state.set_state(Form.wait_meat_circle)

@dp.message(Form.wait_meat_circle, F.video_note)
async def mt4(msg: types.Message, state: FSMContext):
    await msg.forward(BOSS_ID)
    await msg.answer("⚖️ Вес тушек (кг):")
    await state.set_state(Form.wait_meat_kg)

@dp.message(Form.wait_meat_kg)
async def mt5(msg: types.Message, state: FSMContext):
    try:
        await state.update_data(mkg=float(msg.text.replace(",", ".")))
        await msg.answer("🎥 **Кружочек**: СЪЕДОБНЫЕ ПОТРОХА (печень, сердце, желудки) на весах:")
        await state.set_state(Form.wait_offal_circle)
    except ValueError: pass

@dp.message(Form.wait_offal_circle, F.video_note)
async def mt6(msg: types.Message, state: FSMContext):
    await msg.forward(BOSS_ID)
    await msg.answer("⚖️ Вес потрохов (кг):")
    await state.set_state(Form.wait_offal_kg)

@dp.message(Form.wait_offal_kg)
async def mt7(msg: types.Message, state: FSMContext):
    try:
        await state.update_data(okg=float(msg.text.replace(",", ".")))
        await msg.answer("📸 **Фото**: НЕСЪЕДОБНЫЕ ОТХОДЫ (кишки, перо, головы) убраны отдельно:")
        await state.set_state(Form.wait_waste_photo)
    except ValueError: pass

@dp.message(Form.wait_waste_photo, F.photo)
async def mt8(msg: types.Message, state: FSMContext):
    d = await state.get_data()
    uid = msg.from_user.id
    key = "females_count" if d['g'] == "females" else "males_count"
    cur.execute(f"UPDATE settings SET val = CAST(MAX(0, CAST(val AS INTEGER) - ?) AS TEXT) WHERE key = ?", (d['k'], key))
    cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'slaughtered_birds'", (d['k'],))
    cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'meat_kg'", (d['mkg'],))
    cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'edible_offal_kg'", (d['okg'],))
    conn.commit()
    update_activity(uid)
    await msg.answer("✅ Забой записан!", reply_markup=get_worker_kb(uid))
    await state.clear()
    await bot.send_photo(BOSS_ID, msg.photo[-1].file_id, caption=f"🔪 **ЗАБОЙ** ({is_worker(uid)}): -{d['k']} шт. | Тушки: **+{d['mkg']:.2f} кг** | Потроха: **+{d['okg']:.2f} кг**", parse_mode="Markdown")

@dp.message(F.text.in_([TEXTS[l]["btn_dead"] for l in TEXTS]))
async def dd1(msg: types.Message, state: FSMContext):
    if is_worker(msg.from_user.id):
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="👩 Девочка", callback_data="df"), InlineKeyboardButton(text="👨 Мальчик", callback_data="dm")]])
        await msg.answer("Пол / Gender:", reply_markup=kb)
        await state.set_state(Form.wait_dead_gender)

@dp.callback_query(Form.wait_dead_gender)
async def dd2(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(g="females" if call.data == "df" else "males")
    await call.message.answer("Сколько штук? / How many?:")
    await state.set_state(Form.wait_dead_count)
    await call.answer()

@dp.message(Form.wait_dead_count)
async def dd3(msg: types.Message, state: FSMContext):
    if msg.text.isdigit():
        await state.update_data(c=int(msg.text))
        await msg.answer("🎥 **Кружочек** с мертвой птицей и лицом:")
        await state.set_state(Form.wait_dead_circle)

@dp.message(Form.wait_dead_circle, F.video_note)
async def dd4(msg: types.Message, state: FSMContext):
    await msg.forward(BOSS_ID)
    await msg.answer("📸 **Фото** утилизации:")
    await state.set_state(Form.wait_dead_photo)

@dp.message(Form.wait_dead_photo, F.photo)
async def dd5(msg: types.Message, state: FSMContext):
    d = await state.get_data()
    uid = msg.from_user.id
    key = "females_count" if d['g'] == "females" else "males_count"
    cur.execute(f"UPDATE settings SET val = CAST(MAX(0, CAST(val AS INTEGER) - ?) AS TEXT) WHERE key = ?", (d['c'], key))
    cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'dead_birds'", (d['c'],))
    conn.commit()
    update_activity(uid)
    await msg.answer("✅ Падеж записан.", reply_markup=get_worker_kb(uid))
    await state.clear()
    await bot.send_photo(BOSS_ID, msg.photo[-1].file_id, caption=f"💀 **ПАДЕЖ** ({is_worker(uid)}): -{d['c']} шт.", parse_mode="Markdown")

@dp.message(F.text.in_([TEXTS[l]["btn_broken"] for l in TEXTS]))
async def br1(msg: types.Message, state: FSMContext):
    if is_worker(msg.from_user.id):
        await msg.answer(TEXTS[get_worker_lang(msg.from_user.id)]["broken_1"], parse_mode="Markdown")
        await state.set_state(Form.wait_broken_photo)

@dp.message(Form.wait_broken_photo, F.photo)
async def br2(msg: types.Message, state: FSMContext):
    await state.update_data(pid=msg.photo[-1].file_id)
    await msg.answer(TEXTS[get_worker_lang(msg.from_user.id)]["broken_2"])
    await state.set_state(Form.wait_broken_count)

@dp.message(Form.wait_broken_count)
async def br3(msg: types.Message, state: FSMContext):
    if msg.text.isdigit():
        d = await state.get_data()
        uid = msg.from_user.id
        cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'broken_eggs'", (int(msg.text),))
        conn.commit()
        update_activity(uid)
        await msg.answer("✅", reply_markup=get_worker_kb(uid))
        await bot.send_photo(BOSS_ID, d['pid'], caption=f"⚠️ **БРАК ЯИЦ: {msg.text} шт.** ({is_worker(uid)})", parse_mode="Markdown")
        await state.clear()

@dp.message(F.text.in_([TEXTS[l]["btn_close"] for l in TEXTS]))
async def cl1(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    if not is_worker(uid): return
    t = TEXTS[get_worker_lang(uid)]
    sh = get_open_shift(uid)
    if not sh: return
    ms = [t[k] for idx, k in [(7, "btn_s1"), (8, "btn_s2"), (9, "btn_s3"), (10, "btn_s4")] if not sh[idx]]
    if ms: return await msg.answer(t["close_missing"] + "\n".join(ms))
    await state.update_data(sid=sh[0], st=sh[3])
    await msg.answer(t["close_ask"], parse_mode="Markdown")
    await state.set_state(Form.wait_close_circle)

@dp.message(Form.wait_close_circle, F.video_note)
async def cl2(msg: types.Message, state: FSMContext):
    d = await state.get_data()
    uid = msg.from_user.id
    et = datetime.now().strftime("%H:%M")
    cur.execute("UPDATE shifts SET end_time = ?, status = 'closed' WHERE id = ?", (et, d['sid']))
    conn.commit()
    await msg.answer(TEXTS[get_worker_lang(uid)]["close_done"].format(t=et), reply_markup=get_worker_kb(uid), parse_mode="Markdown")
    await state.clear()
    await bot.send_message(BOSS_ID, f"🔴 **СМЕНА ЗАКРЫТА** ({is_worker(uid)}): {d['st']} — {et}", parse_mode="Markdown")
    await msg.forward(BOSS_ID)

@dp.message(F.text == "🚛 Позвать на разгрузку / замес корма", F.from_user.id == BOSS_ID)
async def fh1(msg: types.Message, state: FSMContext):
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🚛 Разгрузка машины", callback_data="fhu")], [InlineKeyboardButton(text="🥣 Замес своего корма", callback_data="fhm")]])
    await msg.answer("Задача:", reply_markup=kb)
    await state.set_state(Form.feed_help_type)

@dp.callback_query(Form.feed_help_type)
async def fh2(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(u=(call.data == "fhu"))
    if call.data == "fhu":
        await call.message.answer("Через сколько минут машина?")
        await state.set_state(Form.feed_help_time)
    else:
        await state.update_data(tm="сейчас")
        await call.message.answer("Доплата (сомони):")
        await state.set_state(Form.feed_help_bonus)
    await call.answer()

@dp.message(Form.feed_help_time)
async def fh3(msg: types.Message, state: FSMContext):
    await state.update_data(tm=msg.text)
    await msg.answer("Доплата (сомони):")
    await state.set_state(Form.feed_help_bonus)

@dp.message(Form.feed_help_bonus)
async def fh4(msg: types.Message, state: FSMContext):
    try:
        b = float(msg.text.replace(",", "."))
        d = await state.get_data()
        now = datetime.now()
        cur.execute("SELECT user_id FROM workers")
        for (wid,) in cur.fetchall():
            tl = f"Разгрузка ({d['tm']})" if d['u'] else "Замес корма"
            cur.execute("INSERT INTO work_bonuses (worker_id, title, amount, date_str, month_str) VALUES (?, ?, ?, ?, ?)", (wid, tl, b, now.strftime("%d.%m.%Y"), now.strftime("%Y-%m")))
            conn.commit()
            try: await bot.send_message(wid, f"🌾 **{tl}** | **+{b:.0f} сомони**", parse_mode="Markdown")
            except Exception: pass
        await msg.answer("✅ Отправлено.", reply_markup=boss_kb)
        await state.clear()
    except ValueError: pass

@dp.message(F.text.in_([TEXTS[l]["btn_feed_help"] for l in TEXTS]))
async def wfh1(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    if not is_worker(uid): return
    cur.execute("SELECT id, title, amount FROM work_bonuses WHERE worker_id = ? AND status = 'pending'", (uid,))
    rs = cur.fetchall()
    if not rs: return await msg.answer("—")
    await msg.answer("\n".join([f"**{r[0]}** — {r[1]} (+{r[2]:.0f})" for r in rs]), parse_mode="Markdown")
    await state.set_state(Form.wait_feed_help_id)

@dp.message(Form.wait_feed_help_id)
async def wfh2(msg: types.Message, state: FSMContext):
    if msg.text.isdigit():
        cur.execute("SELECT title, amount FROM work_bonuses WHERE id = ? AND worker_id = ? AND status = 'pending'", (int(msg.text), msg.from_user.id))
        r = cur.fetchone()
        if r:
            await state.update_data(bid=int(msg.text), tl=r[0], am=r[1])
            await msg.answer("🎥 Видео-кружочек:")
            await state.set_state(Form.wait_feed_help_circle)

@dp.message(Form.wait_feed_help_circle, F.video_note)
async def wfh3(msg: types.Message, state: FSMContext):
    d = await state.get_data()
    uid = msg.from_user.id
    cur.execute("UPDATE work_bonuses SET status = 'done' WHERE id = ?", (d['bid'],))
    conn.commit()
    update_activity(uid)
    await msg.answer(f"✅ +{d['am']:.0f} сомони!", reply_markup=get_worker_kb(uid))
    await state.clear()
    await bot.send_message(BOSS_ID, f"🌾 **{is_worker(uid)}** сдал: {d['tl']} (**+{d['am']:.0f} сом.**)", parse_mode="Markdown")
    await msg.forward(BOSS_ID)

@dp.message(F.text.in_([TEXTS[l]["btn_sal"] for l in TEXTS]))
async def cs1(msg: types.Message, state: FSMContext):
    if is_worker(msg.from_user.id):
        await msg.answer(TEXTS[get_worker_lang(msg.from_user.id)]["sal_ask_1"], parse_mode="Markdown")
        await state.set_state(Form.wait_sal_circle)

@dp.message(Form.wait_sal_circle, F.video_note)
async def cs2(msg: types.Message, state: FSMContext):
    await msg.forward(BOSS_ID)
    await msg.answer(TEXTS[get_worker_lang(msg.from_user.id)]["sal_ask_2"], parse_mode="Markdown")
    await state.set_state(Form.wait_sal_sign_photo)

@dp.message(Form.wait_sal_sign_photo, F.photo)
async def cs3(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    await msg.answer(TEXTS[get_worker_lang(uid)]["sal_done"], reply_markup=get_worker_kb(uid))
    await state.clear()
    await bot.send_photo(BOSS_ID, msg.photo[-1].file_id, caption=f"✍️ **ПОДТВЕРЖДЕНИЕ ЗП** ({is_worker(uid)})", parse_mode="Markdown")

@dp.message(F.text == "👷 Работники", F.from_user.id == BOSS_ID)
async def bw(msg: types.Message):
    cur.execute("SELECT user_id, name, lang FROM workers")
    rs = cur.fetchall()
    tx = "👷 **КОМАНДА:**\n" + ("\n".join([f"• **{r[1]}** (`{r[0]}`) [{r[2]}]" for r in rs]) if rs else "Пусто.")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ Добавить", callback_data="aw"), InlineKeyboardButton(text="❌ Удалить", callback_data="dw")]])
    await msg.answer(tx, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "aw")
async def aw1(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("ID работника:")
    await state.set_state(Form.new_worker_id)
    await c.answer()

@dp.message(Form.new_worker_id)
async def aw2(m: types.Message, state: FSMContext):
    if m.text.isdigit():
        await state.update_data(w=int(m.text))
        await m.answer("Имя:")
        await state.set_state(Form.new_worker_name)

@dp.message(Form.new_worker_name)
async def aw3(m: types.Message, state: FSMContext):
    d = await state.get_data()
    cur.execute("INSERT OR REPLACE INTO workers (user_id, name, lang) VALUES (?, ?, 'ru')", (d['w'], m.text))
    conn.commit()
    await m.answer("✅ Добавлен!", reply_markup=boss_kb)
    await state.clear()

@dp.callback_query(F.data == "dw")
async def dw1(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("ID:")
    await state.set_state(Form.del_worker_id)
    await c.answer()

@dp.message(Form.del_worker_id)
async def dw2(m: types.Message, state: FSMContext):
    if m.text.isdigit():
        cur.execute("DELETE FROM workers WHERE user_id = ?", (int(m.text),))
        conn.commit()
        await m.answer("🚫 Удален.", reply_markup=boss_kb)
        await state.clear()

@dp.message(F.text == "⚠️ Выписать штраф", F.from_user.id == BOSS_ID)
async def fn1(m: types.Message, state: FSMContext):
    cur.execute("SELECT user_id, name FROM workers")
    rs = cur.fetchall()
    if rs:
        await m.answer("\n".join([f"`{r[0]}` — {r[1]}" for r in rs]), parse_mode="Markdown")
        await state.set_state(Form.fine_worker)

@dp.message(Form.fine_worker)
async def fn2(m: types.Message, state: FSMContext):
    if m.text.isdigit() and is_worker(int(m.text)):
        await state.update_data(w=int(m.text))
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"⚠️ Мелкое (-{FINE_MINOR})", callback_data="fm")], [InlineKeyboardButton(text=f"🚨 Крупное (-{FINE_MAJOR})", callback_data="fj")]])
        await m.answer("Тип:", reply_markup=kb)
        await state.set_state(Form.fine_type)

@dp.callback_query(Form.fine_type)
async def fn3(c: types.CallbackQuery, state: FSMContext):
    await state.update_data(ft=c.data)
    await c.message.answer("Причина:")
    await state.set_state(Form.fine_reason)
    await c.answer()

@dp.message(Form.fine_reason)
async def fn4(m: types.Message, state: FSMContext):
    d = await state.get_data()
    if d['ft'] == "fm": _, nt = handle_minor_violation(d['w'], m.text)
    else:
        add_fine_record(d['w'], FINE_MAJOR, m.text)
        nt = f"🚨 **ШТРАФ -{FINE_MAJOR} СОМОНИ!** {m.text}"
    await m.answer(nt, reply_markup=boss_kb, parse_mode="Markdown")
    try: await bot.send_message(d['w'], nt, parse_mode="Markdown")
    except Exception: pass
    await state.clear()

@dp.message(F.text == "💳 Выплатить зарплату", F.from_user.id == BOSS_ID)
async def py1(m: types.Message, state: FSMContext):
    cur.execute("SELECT user_id, name FROM workers")
    rs = cur.fetchall()
    if rs:
        await m.answer("\n".join([f"`{r[0]}` — {r[1]}" for r in rs]), parse_mode="Markdown")
        await state.set_state(Form.pay_worker)

@dp.message(Form.pay_worker)
async def py2(m: types.Message, state: FSMContext):
    if m.text.isdigit() and is_worker(int(m.text)):
        uid = int(m.text)
        bp, db, fb, fl, tf, fp = get_worker_salary_details(uid)
        ft = "Нет" if not fl else "\n".join([f"❌ {x[2]} {x[3]}: -{x[0]:.0f} ({x[1]})" for x in fl])
        vd = f"🧾 **ЗП ({is_worker(uid)})**\nОклад+15%: +{bp:.0f}\nКорм: +{fb:.0f}\nДоставки: +{db:.0f}\nШтрафы: -{tf:.0f}\n{ft}\n💵 **ИТОГО: {fp:.0f} сомони**"
        await state.update_data(u=uid, n=is_worker(uid), fp=fp, vd=vd)
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💳 На карту", callback_data="pc")], [InlineKeyboardButton(text="💵 Наличные", callback_data="ph")]])
        await m.answer(vd, reply_markup=kb, parse_mode="Markdown")
        await state.set_state(Form.pay_method)

@dp.callback_query(Form.pay_method, F.data == "pc")
async def pyc1(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("📸 Фото чека:")
    await state.set_state(Form.pay_card_receipt)
    await c.answer()

@dp.message(Form.pay_card_receipt, F.photo)
async def pyc2(m: types.Message, state: FSMContext):
    d = await state.get_data()
    cur.execute("INSERT INTO finance (type, category, amount, date) VALUES ('expense', ?, ?, ?)", (f"ЗП ({d['n']})", d['fp'], datetime.now().strftime("%Y-%m-%d")))
        .conn.commit()
    await m.answer("✅ Отправлено!", reply_markup=boss_kb)
    await state.clear()
    await bot.send_photo(d['u'], m.photo[-1].file_id, caption=f"💳 **ЗП ПЕРЕВЕДЕНА!**\n{d['vd']}", parse_mode="Markdown")

@dp.callback_query(Form.pay_method, F.data == "ph")
async def pyh(c: types.CallbackQuery, state: FSMContext):
    d = await state.get_data()
    cur.execute("INSERT INTO finance (type, category, amount, date) VALUES ('expense', ?, ?, ?)", (f"ЗП ({d['n']})", d['fp'], datetime.now().strftime("%Y-%m-%d")))
    conn.commit()
    await c.message.answer("✅ Отправлено!", reply_markup=boss_kb)
    await state.clear()
    await bot.send_message(d['u'], f"💵 **ЗП НАЛИЧНЫМИ!**\n{d['vd']}", parse_mode="Markdown")
    await c.answer()

@dp.message(F.text == "🐔 Стадо и Мясо", F.from_user.id == BOSS_ID)
async def flk(m: types.Message):
    f, ml, tb, dkg = get_flock_counts()
    _, _, mp, dl, rd = get_flock_info()
    cur.execute("SELECT qty FROM stock WHERE item = 'meat_kg'")
    ms = cur.fetchone()[0]
    cur.execute("SELECT qty FROM stock WHERE item = 'edible_offal_kg'")
    os = cur.fetchone()[0]
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="👩 Девочки", callback_data="sf"), InlineKeyboardButton(text="👨 Мальчики", callback_data="sm")], [InlineKeyboardButton(text="🔄 Новая партия", callback_data="rf")]])
    await m.answer(f"🐔 👩 {f} + 👨 {ml} = **{tb} шт.** ({dkg:.2f} кг/д)\n⏳ {mp} мес. (замена: {rd})\n🥩 Тушки: {ms:.2f} кг | 🫀 Потроха: {os:.2f} кг", reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "sf")
async def sf1(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("Девочек:")
    await state.set_state(Form.edit_females)
    await c.answer()

@dp.message(Form.edit_females)
async def sf2(m: types.Message, state: FSMContext):
    if m.text.isdigit():
        cur.execute("UPDATE settings SET val = ? WHERE key = 'females_count'", (m.text,))
        conn.commit()
        await m.answer("✅", reply_markup=boss_kb)
        await state.clear()

@dp.callback_query(F.data == "sm")
async def sm1(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("Мальчиков:")
    await state.set_state(Form.edit_males)
    await c.answer()

@dp.message(Form.edit_males)
async def sm2(m: types.Message, state: FSMContext):
    if m.text.isdigit():
        cur.execute("UPDATE settings SET val = ? WHERE key = 'males_count'", (m.text,))
        conn.commit()
        await m.answer("✅", reply_markup=boss_kb)
        await state.clear()

@dp.callback_query(F.data == "rf")
async def rf1(c: types.CallbackQuery, state: FSMContext):
    await c.message.answer("`сегодня` или `ГГГГ-ММ-ДД`:")
    await state.set_state(Form.new_flock_date)
    await c.answer()

@dp.message(Form.new_flock_date)
async def rf2(m: types.Message, state: FSMContext):
    d = datetime.now().strftime("%Y-%m-%d") if m.text.lower() == "сегодня" else m.text.strip()
    try:
        datetime.strptime(d, "%Y-%m-%d")
        cur.execute("UPDATE settings SET val = ? WHERE key = 'flock_start_date'", (d,))
        conn.commit()
        await m.answer("✅", reply_markup=boss_kb)
        await state.clear()
    except ValueError: pass

@dp.message(F.text == "🥩 Продали мясо / потроха", F.from_user.id == BOSS_ID)
async def smt1(m: types.Message, state: FSMContext):
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🥩 Тушки", callback_data="meat_kg")], [InlineKeyboardButton(text="🫀 Потроха", callback_data="edible_offal_kg")]])
    await m.answer("Что продали?", reply_markup=kb)
    await state.set_state(Form.meat_sell_type)

@dp.callback_query(Form.meat_sell_type)
async def smt2(c: types.CallbackQuery, state: FSMContext):
    await state.update_data(k=c.data)
    await c.message.answer("Вес (кг):")
    await state.set_state(Form.meat_sell_kg)
    await c.answer()

@dp.message(Form.meat_sell_kg)
async def smt3(m: types.Message, state: FSMContext):
    try:
        await state.update_data(kg=float(m.text.replace(",", ".")))
        await m.answer("Цена за 1 кг (сомони):")
        await state.set_state(Form.meat_sell_price)
    except ValueError: pass

@dp.message(Form.meat_sell_price)
async def smt4(m: types.Message, state: FSMContext):
    try:
        p = float(m.text.replace(",", "."))
        d = await state.get_data()
        tot = d['kg'] * p
        cur.execute("UPDATE stock SET qty = MAX(0, qty - ?) WHERE item = ?", (d['kg'], d['k']))
        cur.execute("INSERT INTO finance (type, category, amount, date) VALUES ('income', 'Продажа мяса', ?, ?)", (tot, datetime.now().strftime("%Y-%m-%d")))
        conn.commit()
        await m.answer(f"💰 +{tot:.0f} сомони!", reply_markup=boss_kb)
        await state.clear()
    except ValueError: pass

@dp.message(F.text == "🚚 Заказ на доставку", F.from_user.id == BOSS_ID)
async def dlv1(m: types.Message, state: FSMContext):
    await m.answer("Адрес доставки:")
    await state.set_state(Form.ord_addr)

@dp.message(Form.ord_addr)
async def dlv2(m: types.Message, state: FSMContext):
    await state.update_data(a=m.text)
    await m.answer("Сколько лотков?")
    await state.set_state(Form.ord_trays)

@dp.message(Form.ord_trays)
async def dlv3(m: types.Message, state: FSMContext):
    try:
        await state.update_data(t=float(m.text.replace(",", ".")))
        await m.answer("Цена за лоток:")
        await state.set_state(Form.ord_price)
    except ValueError: pass

@dp.message(Form.ord_price)
async def dlv4(m: types.Message, state: FSMContext):
    try:
        await state.update_data(p=float(m.text.replace(",", ".")))
        await m.answer("Бонус курьеру (сомони):")
        await state.set_state(Form.ord_bonus)
    except ValueError: pass

@dp.message(Form.ord_bonus)
async def dlv5(m: types.Message, state: FSMContext):
    try:
        b = float(m.text.replace(",", "."))
        d = await state.get_data()
        cur.execute("INSERT INTO deliveries (address, trays, egg_price, bonus, date) VALUES (?, ?, ?, ?, ?)", (d['a'], d['t'], d['p'], b, datetime.now().strftime("%Y-%m-%d")))
        did = cur.lastrowid
        conn.commit()
        await m.answer(f"📣 Доставка №{did} отправлена!", reply_markup=boss_kb)
        await state.clear()
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"✅ Взять (+{b:.0f} сом.)", callback_data=f"td_{did}")]])
        cur.execute("SELECT user_id FROM workers")
        for (w,) in cur.fetchall():
            try: await bot.send_message(w, f"🚚 **ДОСТАВКА №{did}**: {d['a']} ({d['t']:.0f} лотков, бонус +{b:.0f})", reply_markup=kb, parse_mode="Markdown")
            except Exception: pass
    except ValueError: pass

@dp.callback_query(F.data.startswith("td_"))
async def td1(c: types.CallbackQuery):
    did = int(c.data.split("_")[1])
    cur.execute("SELECT status FROM deliveries WHERE id = ?", (did,))
    r = cur.fetchone()
    if r and r[0] == "new":
        cur.execute("UPDATE deliveries SET worker_id = ?, status = 'in_progress' WHERE id = ?", (c.from_user.id, did))
        conn.commit()
        await c.message.edit_text(f"✅ Доставка №{did} твоя!")
        await bot.send_message(BOSS_ID, f"🚚 **{is_worker(c.from_user.id)}** взял доставку №{did}.")
    await c.answer()

@dp.message(F.text.in_([TEXTS[l]["btn_deliv"] for l in TEXTS]))
async def fd1(m: types.Message, state: FSMContext):
    if is_worker(m.from_user.id):
        cur.execute("SELECT id, address FROM deliveries WHERE worker_id = ? AND status = 'in_progress'", (m.from_user.id,))
        rs = cur.fetchall()
        if rs:
            await m.answer("\n".join([f"**{r[0]}** — {r[1]}" for r in rs]), parse_mode="Markdown")
            await state.set_state(Form.deliv_id)

@dp.message(Form.deliv_id)
async def fd2(m: types.Message, state: FSMContext):
    if m.text.isdigit():
        cur.execute("SELECT trays, egg_price, bonus FROM deliveries WHERE id = ? AND worker_id = ? AND status = 'in_progress'", (int(m.text), m.from_user.id))
        r = cur.fetchone()
        if r:
            await state.update_data(did=int(m.text), tr=r[0], pr=r[1], bn=r[2])
            await m.answer("📍 Геолокация у магазина:", reply_markup=get_geo_kb(m.from_user.id))
            await state.set_state(Form.deliv_geo)

@dp.message(Form.deliv_geo, F.location)
async def fd3(m: types.Message, state: FSMContext):
    await m.forward(BOSS_ID)
    await m.answer("🎥 Кружочек у вывески магазина:", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(Form.deliv_circle)

@dp.message(Form.deliv_circle, F.video_note)
async def fd4(m: types.Message, state: FSMContext):
    await m.forward(BOSS_ID)
    await m.answer("📸 Фото накладной:")
    await state.set_state(Form.deliv_invoice)

@dp.message(Form.deliv_invoice, F.photo)
async def fd5(m: types.Message, state: FSMContext):
    d = await state.get_data()
    uid = m.from_user.id
    inc = d['tr'] * d['pr']
    cur.execute("UPDATE deliveries SET status = 'done' WHERE id = ?", (d['did'],))
    cur.execute("UPDATE stock SET qty = qty - ? WHERE item = 'eggs_trays'", (d['tr'],))
    cur.execute("INSERT INTO finance (type, category, amount, date) VALUES ('income', ?, ?, ?)", (f"Доставка №{d['did']}", inc, datetime.now().strftime("%Y-%m-%d")))
    conn.commit()
    await m.answer(f"✅ +{d['bn']:.0f} сомони!", reply_markup=get_worker_kb(uid))
    await state.clear()
    await bot.send_photo(BOSS_ID, m.photo[-1].file_id, caption=f"🏁 **ДОСТАВКА №{d['did']}** ({is_worker(uid)}): +{inc:.0f} сомони", parse_mode="Markdown")

@dp.message(F.text == "🌾 Купили корм (мешки)", F.from_user.id == BOSS_ID)
async def fb1(m: types.Message, state: FSMContext):
    await m.answer("Сколько мешков (по 40 кг)?")
    await state.set_state(Form.feed_bags)

@dp.message(Form.feed_bags)
async def fb2(m: types.Message, state: FSMContext):
    if m.text.isdigit():
        await state.update_data(b=int(m.text))
        await m.answer("Сумма в сомони?")
        await state.set_state(Form.feed_cost)

@dp.message(Form.feed_cost)
async def fb3(m: types.Message, state: FSMContext):
    try:
        c = float(m.text.replace(",", "."))
        d = await state.get_data()
        cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'full_bags'", (d['b'],))
        cur.execute("INSERT INTO finance (type, category, amount, date) VALUES ('expense', ?, ?, ?)", (f"Корм ({d['b']} меш.)", c, datetime.now().strftime("%Y-%m-%d")))
        conn.commit()
        await m.answer("✅", reply_markup=boss_kb)
        await state.clear()
    except ValueError: pass

@dp.message(F.text == "💰 Прямая продажа яиц", F.from_user.id == BOSS_ID)
async def sl1(m: types.Message, state: FSMContext):
    await m.answer("Сколько лотков?")
    await state.set_state(Form.sale_trays)

@dp.message(Form.sale_trays)
async def sl2(m: types.Message, state: FSMContext):
    try:
        await state.update_data(t=float(m.text.replace(",", ".")))
        await m.answer("Цена за лоток:")
        await state.set_state(Form.sale_price)
    except ValueError: pass

@dp.message(Form.sale_price)
async def sl3(m: types.Message, state: FSMContext):
    try:
        p = float(m.text.replace(",", "."))
        d = await state.get_data()
        tot = d['t'] * p
        cur.execute("UPDATE stock SET qty = qty - ? WHERE item = 'eggs_trays'", (d['t'],))
        cur.execute("INSERT INTO finance (type, category, amount, date) VALUES ('income', 'Продажа яиц', ?, ?)", (tot, datetime.now().strftime("%Y-%m-%d")))
        conn.commit()
        await m.answer(f"💰 +{tot:.0f} сомони!", reply_markup=boss_kb)
        await state.clear()
    except ValueError: pass

@dp.message(F.text == "💸 Прочий расход", F.from_user.id == BOSS_ID)
async def ex1(m: types.Message, state: FSMContext):
    await m.answer("На что расход?")
    await state.set_state(Form.exp_cat)

@dp.message(Form.exp_cat)
async def ex2(m: types.Message, state: FSMContext):
    await state.update_data(c=m.text)
    await m.answer("Сумма:")
    await state.set_state(Form.exp_amount)

@dp.message(Form.exp_amount)
async def ex3(m: types.Message, state: FSMContext):
    try:
        a = float(m.text.replace(",", "."))
        d = await state.get_data()
        cur.execute("INSERT INTO finance (type, category, amount, date) VALUES ('expense', ?, ?, ?)", (d['c'], a, datetime.now().strftime("%Y-%m-%d")))
        conn.commit()
        await m.answer("✅", reply_markup=boss_kb)
        await state.clear()
    except ValueError: pass

def generate_boss_report():
    f, ml, tb, dkg = get_flock_counts()
    _, _, mp, _, rd = get_flock_info()
    cur.execute("SELECT qty FROM stock WHERE item = 'eggs_trays'")
    eg = cur.fetchone()[0]
    cur.execute("SELECT qty FROM stock WHERE item = 'full_bags'")
    fb = int(cur.fetchone()[0])
    cur.execute("SELECT qty FROM stock WHERE item = 'empty_bags'")
    eb = int(cur.fetchone()[0])
    cur.execute("SELECT qty FROM stock WHERE item = 'meat_kg'")
    ms = cur.fetchone()[0]
    cur.execute("SELECT qty FROM stock WHERE item = 'edible_offal_kg'")
    os = cur.fetchone()[0]
    mpr = datetime.now().strftime("%Y-%m")
    cur.execute("SELECT SUM(amount) FROM finance WHERE type = 'income' AND date LIKE ?", (f"{mpr}%",))
    inc = cur.fetchone()[0] or 0
    cur.execute("SELECT SUM(amount) FROM finance WHERE type = 'expense' AND date LIKE ?", (f"{mpr}%",))
    exp = cur.fetchone()[0] or 0
    df = int((fb * BAG_WEIGHT_KG) / dkg) if dkg > 0 else 0
    return f"📊 **ОТЧЕТ ШЕФА ({datetime.now().strftime('%d.%m.%Y')})**\n🐔 👩 {f} + 👨 {ml} = **{tb} шт.** ({dkg:.2f} кг/д | замена: {rd})\n📦 Лотки: **{eg:.0f}** | Тушки: **{ms:.2f} кг** | Потроха: **{os:.2f} кг**\n🌾 Мешки: **{fb} полных** ({df} дн.) | **{eb} пустых**\n💵 Выручка: +{inc:.0f} | Расходы: -{exp:.0f} | **Касса: {inc - exp:.0f} сомони**"

@dp.message(F.text == "📊 Полный Отчет: Деньги, Стадо и Склад", F.from_user.id == BOSS_ID)
async def srep(m: types.Message):
    await m.answer(generate_boss_report(), parse_mode="Markdown")

async def bg():
    now = datetime.now()
    cur.execute("SELECT id, worker_id, last_activity FROM shifts WHERE status = 'open' AND warned = 0")
    for s in cur.fetchall():
        if now - datetime.strptime(s[2], "%Y-%m-%d %H:%M:%S") > timedelta(minutes=IDLE_LIMIT_MIN):
            cur.execute("UPDATE shifts SET warned = 1 WHERE id = ?", (s[0],))
            conn.commit()
            try:
                await bot.send_message(s[1], TEXTS[get_worker_lang(s[1])]["idle_warn"])
                await bot.send_message(BOSS_ID, f"💤 **ПРОСТОЙ:** {is_worker(s[1])}")
            except Exception: pass
    cur.execute("SELECT id, worker_id, deadline FROM spot_checks WHERE status = 'pending'")
    for sc in cur.fetchall():
        if now > datetime.strptime(sc[2], "%Y-%m-%d %H:%M:%S"):
            cur.execute("UPDATE spot_checks SET status = 'failed' WHERE id = ?", (sc[0],))
            _, nt = handle_minor_violation(sc[1], "Провалил 5-мин проверку")
            try:
                await bot.send_message(sc[1], nt)
                await bot.send_message(BOSS_ID, f"🚨 **ПРОВЕРКА ПРОВАЛЕНА ({is_worker(sc[1])}):** {nt}")
            except Exception: pass

async def dauto():
    try: await bot.send_message(BOSS_ID, "🌙 **ВЕЧЕРНИЙ ОТЧЕТ:**\n" + generate_boss_report(), parse_mode="Markdown")
    except Exception: pass

async def main():
    scheduler.add_job(bg, "interval", minutes=1)
    scheduler.add_job(dauto, "cron", hour=20, minute=0)
    scheduler.start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
