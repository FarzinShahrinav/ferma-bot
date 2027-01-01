import asyncio
import sqlite3
import math
import logging
import os
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# ================= НАСТРОЙКИ БОССА =================
BOT_TOKEN =  "9204333640:AAFj7IWnhHcB3l05RYkl_Dpw6HdvXRjg2fc"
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
DB_NAME = "agroboss_2027.db"
# ===================================================

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler(timezone="Asia/Dushanbe")

conn = sqlite3.connect(DB_NAME)
cur = conn.cursor()

def init_db():
    cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, val TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS workers (user_id INTEGER PRIMARY KEY, name TEXT, lang TEXT DEFAULT 'ru', card TEXT DEFAULT '', ref_code TEXT, ref_discount REAL DEFAULT 0, status TEXT DEFAULT 'active', app_photo TEXT DEFAULT '')")
    cur.execute("CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY, name TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS stock (item TEXT PRIMARY KEY, qty REAL)")
    cur.execute("CREATE TABLE IF NOT EXISTS egg_batches (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, trays INTEGER, broken INTEGER, photo_id TEXT, created_at TEXT, expire_date TEXT, is_promo INTEGER DEFAULT 0)")
    cur.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, client_id INTEGER, worker_id INTEGER, trays INTEGER, total_price REAL, phone TEXT, address TEXT, status TEXT DEFAULT 'new', created_at TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS shop_debts (id INTEGER PRIMARY KEY AUTOINCREMENT, shop_name TEXT, boxes INTEGER, trays INTEGER, amount REAL, status TEXT DEFAULT 'debt', video_id TEXT DEFAULT '', closed_by INTEGER DEFAULT 0, created_at TEXT, closed_at TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS finance (id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT, category TEXT, amount REAL, month_str TEXT, date_str TEXT, is_reserve INTEGER DEFAULT 0)")
    cur.execute("CREATE TABLE IF NOT EXISTS fines (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, amount REAL, reason TEXT, status TEXT DEFAULT 'pending', date_str TEXT, month_str TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS warnings (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, reason TEXT, month_str TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS work_bonuses (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, title TEXT, amount REAL, status TEXT DEFAULT 'done', month_str TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS shifts (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, date TEXT, start_time TEXT, end_time TEXT, last_activity TEXT, warned INTEGER DEFAULT 0, step1 INTEGER DEFAULT 0, step2 INTEGER DEFAULT 0, step3 INTEGER DEFAULT 0, step4 INTEGER DEFAULT 0, status TEXT DEFAULT 'open')")
    cur.execute("CREATE TABLE IF NOT EXISTS deliveries (id INTEGER PRIMARY KEY AUTOINCREMENT, address TEXT, trays REAL, egg_price REAL, bonus REAL, worker_id INTEGER DEFAULT 0, status TEXT DEFAULT 'new', date TEXT)")

    today_str = datetime.now().strftime("%Y-%m-%d")
    defaults = {
        'females_count': '0', 'males_count': '0', 'flock_start_date': today_str,
        'price_1_tray': '15', 'price_2_trays': '29', 'price_shop_tray': '12',
        'promo_discount_pct': '20', 'expiry_days': '30', 'alert_before_days': '12',
        'pin_p1': '1111', 'pin_p2': '2222', 'pin_p3': '854290',
        'secret_word': 'шахринав777', 'panic_word': 'тревога000', 'restore_word': 'вернуть777',
        'p3_unlock_at': '', 'panic_mode': '0', 'trusted_id': '0', 'alert_channel': '0',
        'dream_safe': '0', 'reserve_balance': '0', 'reserve_pct': '30',
        'sos_letter': 'Все данные бизнеса, касса и пароли переданы тебе и семье. Спасибо за всё!'
    }
    for k, v in defaults.items():
        cur.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (k, v))
    for item in ['eggs_trays', 'broken_eggs', 'dead_birds', 'full_bags', 'empty_bags', 'empty_trays', 'empty_boxes', 'meat_kg', 'edible_offal_kg']:
        cur.execute("INSERT OR IGNORE INTO stock VALUES (?, 0)", (item,))
    conn.commit()

init_db()

def get_set(k, default=""):
    cur.execute("SELECT val FROM settings WHERE key = ?", (k,))
    r = cur.fetchone()
    return r[0] if r else default

def set_val(k, v):
    cur.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (k, str(v)))
    conn.commit()

def get_lang(uid):
    cur.execute("SELECT lang FROM workers WHERE user_id = ?", (uid,))
    r = cur.fetchone()
    return r[0] if r else "ru"

def is_boss_or_manager(uid):
    if uid == BOSS_ID: return True
    cur.execute("SELECT 1 FROM admins WHERE user_id = ?", (uid,))
    return cur.fetchone() is not None

def is_worker(uid):
    cur.execute("SELECT name, status FROM workers WHERE user_id = ?", (uid,))
    r = cur.fetchone()
    return r[0] if (r and r[1] == 'active') else None

# ================= 4 ЯЗЫКА + КНОПКИ ПЕРЕВОДА НА МЕСТЕ =================
UI = {
    "ru": {
        "choose_page": "🏢 **AGROBOSS SHAHRINA**\nВыберите раздел (страницу) для входа:",
        "p1_btn": "1️⃣ Витрина и Заказ яиц",
        "p2_btn": "2️⃣ Рабочий кабинет",
        "p3_btn": "3️⃣ Личный кабинет",
        "ask_pin": "🔑 Введите PIN-код для доступа к разделу:",
        "wrong_pin": "⛔ Неверный PIN-код!",
        "p3_fake": "⏳ **Извините, здесь пока что ничего нет.**\nРаздел находится в разработке. Попробуйте зайти позже...",
        "shop_card": "🥚 **ПЕРЕПЕЛИНЫЕ ЯЙЦА (Лоток 20 шт.)**\n🔥 Акция: 1 лоток = **{p1} сом.** | 2 лотка = **{p2} сом.**\n📦 В наличии: **{stock} лотков**\n\n🛒 Ваш выбор: **{qty} лотков** ({eggs} шт.)\n💰 Итого к оплате: **{total} сомони**",
        "order_ok": "✅ **Заказ №{oid} оформлен!** Ожидайте звонка курьера.",
        "cancel_ok": "❌ Заказ №{oid} отменён. Лотки возвращены на склад.",
        "w_menu": "👷 **РАБОЧИЙ КАБИНЕТ (Страница 2)**\nСоблюдайте дисциплину и снимайте кружочки с термометром!",
        "help_ans": "🤖 **Авто-поддержка:**\n1. Смена открывается по GPS у сарая + кружочек с термометром.\n2. Яйца сдаются с фото наклейки (дата и время).\n3. Долги магазинов закрываются только через видео.",
        "p3_menu": "👑 **ГЛАВНЫЙ ПУЛЬТ УПРАВЛЕНИЯ (Страница 3)**\nПолный контроль бизнеса, финансов и персонала:"
    },
    "tj": {
        "choose_page": "🏢 **AGROBOSS SHAHRINA**\nСаҳифаро барои воридшавӣ интихоб кунед:",
        "p1_btn": "1️⃣ Харидани тухм (Витрина)",
        "p2_btn": "2️⃣ Кабинети корӣ",
        "p3_btn": "3️⃣ Кабинети шахсӣ",
        "ask_pin": "🔑 PIN-кодро барои воридшавӣ нависед:",
        "wrong_pin": "⛔ PIN-код нодуруст аст!",
        "p3_fake": "⏳ **Бубахшед, дар ин ҷо ҳоло чизе нест.**\nБахш дар ҳоли таҳия аст. Баъдтар дароед...",
        "shop_card": "🥚 **ТУХМИ БЕДОНА (Лоток 20 дона)**\n🔥 Аксия: 1 лоток = **{p1} сом.** | 2 лоток = **{p2} сом.**\n📦 Дар анбор: **{stock} лоток**\n\n🛒 Интихоби шумо: **{qty} лоток** ({eggs} дона)\n💰 Ҳамагӣ: **{total} сомонӣ**",
        "order_ok": "✅ **Фармоиш №{oid} қабул шуд!** Занги курерро интизор шавед.",
        "cancel_ok": "❌ Фармоиш №{oid} бекор шуд. Тухмҳо ба анбор баргаштанд.",
        "w_menu": "👷 **КАБИНЕТИ КОРӢ (Саҳифаи 2)**\nИнтизомро риоя кунед ва дар кружок термометрро нишон диҳед!",
        "help_ans": "🤖 **Ёрдамчӣ:**\n1. Смена бо GPS ва кружок бо термометр кушода мешавад.\n2. Тухмҳо бо акси наклейка супорида мешаванд.\n3. Қарзи мағозаҳо танҳо бо видео пӯшида мешавад.",
        "p3_menu": "👑 **ИДОРАКУНИИ АСОСӢ (Саҳифаи 3)**\nНазорати пурраи тиҷорат ва молия:"
    },
    "uz": {
        "choose_page": "🏢 **AGROBOSS SHAHRINA**\nKirish uchun bo'limni (sahifani) tanlang:",
        "p1_btn": "1️⃣ Tuxum sotib olish",
        "p2_btn": "2️⃣ Ishchi kabineti",
        "p3_btn": "3️⃣ Shaxsiy kabinet",
        "ask_pin": "🔑 Kirish uchun PIN-kodni kiriting:",
        "wrong_pin": "⛔ PIN-kod noto'g'ri!",
        "p3_fake": "⏳ **Kechirasiz, bu yerda hozircha hech narsa yo'q.**\nBo'lim tayyorlanmoqda. Keyinroq kiring...",
        "shop_card": "🥚 **BEDANA TUXUMI (Lotok 20 dona)**\n🔥 Aksiya: 1 lotok = **{p1} som.** | 2 lotok = **{p2} som.**\n📦 Omborda: **{stock} lotok**\n\n🛒 Tanlovingiz: **{qty} lotok** ({eggs} dona)\n💰 Jami to'lov: **{total} somoniy**",
        "order_ok": "✅ **Buyurtma №{oid} rasmiylashtirildi!** Kuryer qo'ng'irog'ini kuting.",
        "cancel_ok": "❌ Buyurtma №{oid} bekor qilindi. Lotoklar omborga qaytarildi.",
        "w_menu": "👷 **ISHCHI KABINETI (2-sahifa)**\nIntizomga rioya qiling va krujokda termometrni ko'rsating!",
        "help_ans": "🤖 **Yordamchi:**\n1. Smena GPS va termometrli krujok bilan ochiladi.\n2. Tuxumlar sana yozilgan rasm bilan topshiriladi.\n3. Do'kon qarzlari faqat video orqali yopiladi.",
        "p3_menu": "👑 **ASOSIY BOSHQARUV (3-sahifa)**\nBiznes va moliya ustidan to'liq nazorat:"
    },
    "en": {
        "choose_page": "🏢 **AGROBOSS SHAHRINA**\nSelect a page to enter:",
        "p1_btn": "1️⃣ Egg Store & Order",
        "p2_btn": "2️⃣ Worker Terminal",
        "p3_btn": "3️⃣ Private Panel",
        "ask_pin": "🔑 Enter PIN code to access:",
        "wrong_pin": "⛔ Wrong PIN code!",
        "p3_fake": "⏳ **Sorry, there is nothing here yet.**\nSection is under construction. Try later...",
        "shop_card": "🥚 **QUAIL EGGS (Tray 20 pcs)**\n🔥 Promo: 1 tray = **{p1} som.** | 2 trays = **{p2} som.**\n📦 In stock: **{stock} trays**\n\n🛒 Selected: **{qty} trays** ({eggs} pcs)\n💰 Total: **{total} somoni**",
        "order_ok": "✅ **Order #{oid} placed!** Courier will call you soon.",
        "cancel_ok": "❌ Order #{oid} cancelled. Trays returned to stock.",
        "w_menu": "👷 **WORKER TERMINAL (Page 2)**\nFollow discipline and show thermometer in video notes!",
        "help_ans": "🤖 **Auto-Support:**\n1. Open shift via GPS + thermometer video note.\n2. Submit eggs with date sticker photo.\n3. Close shop debts via video confirmation only.",
        "p3_menu": "👑 **MASTER CONTROL PANEL (Page 3)**\nFull control over business, finances & staff:"
    }
}

def lang_row(context_tag):
    return [
        InlineKeyboardButton(text="🇷🇺 RU", callback_data=f"tr_{context_tag}_ru"),
        InlineKeyboardButton(text="🇹🇯 TJ", callback_data=f"tr_{context_tag}_tj"),
        InlineKeyboardButton(text="🇺🇿 UZ", callback_data=f"tr_{context_tag}_uz"),
        InlineKeyboardButton(text="🇬🇧 EN", callback_data=f"tr_{context_tag}_en")
    ]

def calc_shop_price(qty):
    p1 = float(get_set('price_1_tray', '15'))
    p2 = float(get_set('price_2_trays', '29'))
    pairs = qty // 2
    rem = qty % 2
    return round(pairs * p2 + rem * p1, 2)

def calc_distance(lat1, lon1, lat2, lon2):
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin(math.radians(lat2-lat1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(lon2-lon1)/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

async def send_alarm(text):
    ch = get_set('alert_channel', '0')
    msg = f"🚨 **СИГНАЛИЗАЦИЯ AGROBOSS!**\n{text}"
    await bot.send_message(BOSS_ID, msg, parse_mode="Markdown")
    if ch != '0':
        try:
            await bot.send_message(int(ch), msg, parse_mode="Markdown")
        except Exception:
            pass

class AppState(StatesGroup):
    wait_pin = State()
    order_phone = State()
    order_addr = State()
    # Рабочие состояния (старые + новые)
    w_geo = State()
    w_open_circle = State()
    w_step_circle = State()
    w_egg_trays = State()
    w_egg_broken = State()
    w_egg_sticker_photo = State()
    w_bag_circle = State()
    w_bag_photo = State()
    w_dead_count = State()
    w_dead_photo = State()
    w_meat_kg = State()
    w_offal_kg = State()
    w_close_circle = State()
    w_close_clean_photo = State()
    w_shop_box_name = State()
    w_shop_box_cnt = State()
    w_debt_video = State()
    w_debt_amount = State()
    w_supply_type = State()
    w_supply_qty = State()
    w_supply_cost = State()
    w_apply_photo = State()
    w_sal_circle = State()
    w_sal_photo = State()
    w_card_input = State()
    # Админские состояния (Страница 3)
    a_sal_worker = State()
    a_sal_base = State()
    a_sal_bonus_pct = State()
    a_fine_worker = State()
    a_fine_amount = State()
    a_fine_reason = State()
    a_safe_add = State()
    a_price_edit = State()
    a_pin_edit = State()
    a_manager_id = State()
    a_trusted_id = State()
    a_edit_record = State()

# ================= СТАРТ, 3 СТРАНИЦЫ, СЕКРЕТНОЕ СЛОВО И РЕЖИМ ПАНИКИ =================
def get_main_pages_kb(lang="ru"):
    t = UI[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t["p1_btn"], callback_data="open_p1")],
        [InlineKeyboardButton(text=t["p2_btn"], callback_data="open_p2")],
        [InlineKeyboardButton(text=t["p3_btn"], callback_data="open_p3")],
        lang_row("main")
    ])

@dp.message(Command("start"))
async def cmd_start(msg: types.Message, state: FSMContext):
    await state.clear()
    uid = msg.from_user.id
    cur.execute("INSERT OR IGNORE INTO workers (user_id, name, ref_code, status) VALUES (?, ?, ?, 'guest')",
                (uid, msg.from_user.full_name, f"FERMA-{uid}"))
    conn.commit()
    lang = get_lang(uid)
    await msg.answer(UI[lang]["choose_page"], reply_markup=get_main_pages_kb(lang), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("tr_"))
async def inline_translate(call: types.CallbackQuery):
    _, ctx, lang = call.data.split("_")
    uid = call.from_user.id
    cur.execute("UPDATE workers SET lang = ? WHERE user_id = ?", (lang, uid))
    conn.commit()
    if ctx == "main":
        await call.message.edit_text(UI[lang]["choose_page"], reply_markup=get_main_pages_kb(lang), parse_mode="Markdown")
    elif ctx == "p2":
        await call.message.edit_text(UI[lang]["w_menu"], reply_markup=get_p2_kb(lang), parse_mode="Markdown")
    elif ctx == "help":
        await call.message.edit_text(UI[lang]["help_ans"], reply_markup=InlineKeyboardMarkup(inline_keyboard=[lang_row("help")]), parse_mode="Markdown")
    await call.answer()

# Секретные слова в чате (мгновенный вход в Страницу 3, Режим паники и Восстановление)
@dp.message(F.text)
async def global_text_listener(msg: types.Message, state: FSMContext):
    txt = msg.text.strip()
    uid = msg.from_user.id
    cur_state = await state.get_state()

    # 1. Мгновенное открытие Страницы 3 по секретному слову
    if txt == get_set("secret_word", "шахринав777") and is_boss_or_manager(uid):
        try: await msg.delete()
        except Exception: pass
        await state.clear()
        await show_page3(msg)
        return

    # 2. РЕЖИМ ПАНИКИ (Тревожное слово)
    if txt == get_set("panic_word", "тревога000"):
        try: await msg.delete()
        except Exception: pass
        set_val("panic_mode", "1")
        tid = int(get_set("trusted_id", "0"))
        if tid != 0:
            cur.execute("SELECT SUM(amount) FROM finance WHERE type='income'")
            inc = cur.fetchone()[0] or 0
            cur.execute("SELECT SUM(amount) FROM finance WHERE type='expense'")
            exp = cur.fetchone()[0] or 0
            cur.execute("SELECT shop_name, amount FROM shop_debts WHERE status='debt'")
            debts = "\n".join([f"• {d[0]}: {d[1]} сом." for d in cur.fetchall()]) or "Нет"
            sos_msg = (
                f"🆘 **ЭКСТРЕННЫЙ СИГНАЛ ОТ ВЛАДЕЛЬЦА!**\n"
                f"📍 Последние координаты фермы: https://google.com{FARM_LAT},{FARM_LON}\n"
                f"🔑 PIN3: `{get_set('pin_p3')}` | Слово восстановления: `{get_set('restore_word')}`\n"
                f"💰 Касса: **{inc - exp} сом.** | Сейф на мечту: **{get_set('dream_safe')} сом.**\n"
                f"🏪 Долги магазинов:\n{debts}\n\n"
                f"✉️ **Письмо:** {get_set('sos_letter')}"
            )
            try:
                await bot.send_message(tid, sos_msg, parse_mode="Markdown")
                if os.path.exists(DB_NAME):
                    await bot.send_document(tid, FSInputFile(DB_NAME), caption="📁 Полная резервная копия базы данных")
            except Exception:
                pass
        await show_page3(msg)
        return

    # 3. ВОССТАНОВЛЕНИЕ ДАННЫХ ПОСЛЕ ПАНИКИ
    if txt == get_set("restore_word", "вернуть777") and is_boss_or_manager(uid):
        try: await msg.delete()
        except Exception: pass
        set_val("panic_mode", "0")
        await msg.answer("✅ **Все данные успешно восстановлены!**", parse_mode="Markdown")
        await show_page3(msg)
        return

    # Обработка ввода PIN-кода
    if cur_state == AppState.wait_pin.state:
        try: await msg.delete()
        except Exception: pass
        data = await state.get_data()
        target = data.get("target_page")
        lang = get_lang(uid)
        if target == "p1" and txt == get_set("pin_p1", "1111"):
            await state.clear()
            await send_shop_card(msg, 1, lang)
        elif target == "p2" and txt == get_set("pin_p2", "2222"):
            await state.clear()
            await msg.answer(UI[lang]["w_menu"], reply_markup=get_p2_kb(lang), parse_mode="Markdown")
        elif target == "p3" and txt == get_set("pin_p3", "854290") and is_boss_or_manager(uid):
            await state.clear()
            # Двойная маскировка: ложная пустота на 15 минут
            unlock_str = get_set("p3_unlock_at", "")
            now = datetime.now()
            if unlock_str:
                ut = datetime.strptime(unlock_str, "%Y-%m-%d %H:%M:%S")
                if now >= ut:
                    set_val("p3_unlock_at", "")
                    await show_page3(msg)
                    return
            else:
                set_val("p3_unlock_at", (now + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"))
            await msg.answer(UI[lang]["p3_fake"], parse_mode="Markdown")
        else:
            await msg.answer(UI[lang]["wrong_pin"])
        return

    # Если активны другие FSM-состояния, передаем управление дальше
    if cur_state:
        await process_fsm_text(msg, state, cur_state, txt)

@dp.callback_query(F.data.in_(["open_p1", "open_p2", "open_p3"]))
async def ask_page_pin(call: types.CallbackQuery, state: FSMContext):
    page = call.data.split("_")[1]
    lang = get_lang(call.from_user.id)
    await state.update_data(target_page=page)
    await state.set_state(AppState.wait_pin)
    await call.message.answer(UI[lang]["ask_pin"])
    await call.answer()

# ================= СТРАНИЦА 1: ВИТРИНА (+ / -), АКЦИЯ 2 ЗА 29, ЗАКАЗ И ОТМЕНА =================
async def send_shop_card(target, qty, lang, edit=False):
    cur.execute("SELECT qty FROM stock WHERE item = 'eggs_trays'")
    stock = int(cur.fetchone()[0] or 0)
    p1 = get_set("price_1_tray", "15")
    p2 = get_set("price_2_trays", "29")
    total = calc_shop_price(qty)
    text = UI[lang]["shop_card"].format(p1=p1, p2=p2, stock=stock, qty=qty, eggs=qty*20, total=total)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="➖", callback_data=f"shop_dec_{qty}"),
            InlineKeyboardButton(text=f"{qty} лот.", callback_data="noop"),
            InlineKeyboardButton(text="➕", callback_data=f"shop_inc_{qty}")
        ],
        [InlineKeyboardButton(text=f"✅ Оформить ({total} сом.)", callback_data=f"shop_buy_{qty}")],
        [InlineKeyboardButton(text="❌ Отменить мой заказ", callback_data="shop_cancel_last")],
        lang_row("main")
    ])
    if edit:
        await target.edit_text(text, reply_markup=kb, parse_mode="Markdown")
    else:
        await target.answer(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("shop_inc_") | F.data.startswith("shop_dec_"))
async def shop_qty_change(call: types.CallbackQuery):
    parts = call.data.split("_")
    act, qty = parts[1], int(parts[2])
    cur.execute("SELECT qty FROM stock WHERE item = 'eggs_trays'")
    stock = int(cur.fetchone()[0] or 0)
    if act == "inc":
        qty = min(max(1, stock), qty + 1)
    else:
        qty = max(1, qty - 1)
    await send_shop_card(call.message, qty, get_lang(call.from_user.id), edit=True)
    await call.answer()

@dp.callback_query(F.data.startswith("shop_buy_"))
async def shop_start_order(call: types.CallbackQuery, state: FSMContext):
    qty = int(call.data.split("_")[2])
    cur.execute("SELECT qty FROM stock WHERE item = 'eggs_trays'")
    stock = int(cur.fetchone()[0] or 0)
    if stock < qty:
        return await call.answer("⛔ Недостаточно лотков на складе!", show_alert=True)
    await state.update_data(order_qty=qty)
    await state.set_state(AppState.order_phone)
    kb = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📲 Отправить мой номер", request_contact=True)]], resize_keyboard=True)
    await call.message.answer("📱 Отправьте ваш **номер телефона** для связи с курьером:", reply_markup=kb, parse_mode="Markdown")
    await call.answer()

@dp.message(AppState.order_phone)
async def order_get_phone(msg: types.Message, state: FSMContext):
    phone = msg.contact.phone_number if msg.contact else msg.text.strip()
    await state.update_data(order_phone=phone)
    await state.set_state(AppState.order_addr)
    await msg.answer("📍 Напишите **адрес доставки** (улица, дом) или отправьте точку на карте:", reply_markup=types.ReplyKeyboardRemove(), parse_mode="Markdown")

@dp.message(AppState.order_addr)
async def order_finish(msg: types.Message, state: FSMContext):
    addr = f"https://google.com{msg.location.latitude},{msg.location.longitude}" if msg.location else msg.text.strip()
    data = await state.get_data()
    qty = data["order_qty"]
    phone = data["order_phone"]
    total = calc_shop_price(qty)
    uid = msg.from_user.id
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    cur.execute("UPDATE stock SET qty = qty - ? WHERE item = 'eggs_trays'", (qty,))
    cur.execute("INSERT INTO orders (client_id, trays, total_price, phone, address, status, created_at) VALUES (?, ?, ?, ?, ?, 'new', ?)",
                (uid, qty, total, phone, addr, now_str))
    oid = cur.lastrowid
    # Начисление в кассу + авто-резерв
    res_pct = float(get_set("reserve_pct", "30")) / 100
    res_part = round(total * res_pct, 2)
    set_val("reserve_balance", round(float(get_set("reserve_balance", "0")) + res_part, 2))
    cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str) VALUES ('income', ?, ?, ?, ?)",
                (f"Заказ клиента №{oid} ({qty} лот.)", total, datetime.now().strftime("%Y-%m"), datetime.now().strftime("%d.%m.%Y")))
    conn.commit()
    await state.clear()

    lang = get_lang(uid)
    await msg.answer(UI[lang]["order_ok"].format(oid=oid), parse_mode="Markdown")
    await bot.send_message(BOSS_ID, f"🛒 **НОВЫЙ ЗАКАЗ №{oid}**\n📞 Тел: `{phone}`\n📍 Адрес: {addr}\n🥚 Лотков: **{qty}** | Сумма: **{total} сом.**", parse_mode="Markdown")

@dp.callback_query(F.data == "shop_cancel_last")
async def cancel_last_order(call: types.CallbackQuery):
    uid = call.from_user.id
    cur.execute("SELECT id, trays, total_price FROM orders WHERE client_id = ? AND status = 'new' ORDER BY id DESC LIMIT 1", (uid,))
    r = cur.fetchone()
    if not r:
        return await call.answer("Нет активных заказов для отмены.", show_alert=True)
    oid, trays, total = r
    cur.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (oid,))
    cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'eggs_trays'", (trays,))
    cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str) VALUES ('expense', ?, ?, ?, ?)",
                (f"Возврат за отмену заказа №{oid}", total, datetime.now().strftime("%Y-%m"), datetime.now().strftime("%d.%m.%Y")))
    conn.commit()
    await call.message.answer(UI[get_lang(uid)]["cancel_ok"].format(oid=oid), parse_mode="Markdown")
    await bot.send_message(BOSS_ID, f"❌ **ОТМЕНА ЗАКАЗА №{oid}**\nЛотки ({trays} шт.) возвращены на склад. Возврат: **{total} сом.**", parse_mode="Markdown")
    await call.answer()

# ================= СТРАНИЦА 2: РАБОЧИЙ ТЕРМИНАЛ (СТАРЫЕ + НОВЫЕ ФУНКЦИИ) =================
def get_p2_kb(lang="ru"):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🟢 Открыть смену (GPS + Кружочек)", callback_data="w_open_shift"),
         InlineKeyboardButton(text="🔴 Закрыть смену", callback_data="w_close_shift")],
        [InlineKeyboardButton(text="1️⃣ Кормушки/Вода", callback_data="w_s1"),
         InlineKeyboardButton(text="2️⃣ Весы корма", callback_data="w_s2"),
         InlineKeyboardButton(text="3️⃣ Уборка", callback_data="w_s3")],
        [InlineKeyboardButton(text="🥚 Сдать сбор яиц + Наклейка", callback_data="w_eggs"),
         InlineKeyboardButton(text="🛍 Пустой мешок корма", callback_data="w_bag")],
        [InlineKeyboardButton(text="🏪 Отгрузка коробки в магазин", callback_data="w_shop_box"),
         InlineKeyboardButton(text="🎥 Закрыть долг магазина", callback_data="w_close_debt")],
        [InlineKeyboardButton(text="📦 Расходники / Свет / Вода / Ремонт", callback_data="w_supplies"),
         InlineKeyboardButton(text="💀 Падеж / 🔪 Забой", callback_data="w_birds_act")],
        [InlineKeyboardButton(text="📝 Заявление на работу", callback_data="w_apply"),
         InlineKeyboardButton(text="🚪 Уволиться", callback_data="w_quit")],
        [InlineKeyboardButton(text="✅ Подтвердить ЗП", callback_data="w_sal_confirm"),
         InlineKeyboardButton(text="🤖 Авто-поддержка", callback_data="w_help")],
        lang_row("p2")
    ])

@dp.callback_query(F.data == "w_help")
async def w_help_show(call: types.CallbackQuery):
    lang = get_lang(call.from_user.id)
    await call.message.answer(UI[lang]["help_ans"], reply_markup=InlineKeyboardMarkup(inline_keyboard=[lang_row("help")]), parse_mode="Markdown")
    await call.answer()

# Открытие смены (GPS 150м + Кружочек с термометром)
@dp.callback_query(F.data == "w_open_shift")
async def w_open_1(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(AppState.w_geo)
    kb = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📍 Отправить геолокацию сарая", request_location=True)]], resize_keyboard=True)
    await call.message.answer("📍 **Шаг 1:** Отправьте геолокацию у сарая:", reply_markup=kb, parse_mode="Markdown")
    await call.answer()

@dp.message(AppState.w_geo, F.location)
async def w_open_2(msg: types.Message, state: FSMContext):
    if msg.forward_date: return
    dist = calc_distance(FARM_LAT, FARM_LON, msg.location.latitude, msg.location.longitude)
    if dist > MAX_DISTANCE_M:
        return await msg.answer(f"⛔ Вы в {int(dist)} м от сарая! Подойдите ближе.", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(AppState.w_open_circle)
    await msg.answer("🎥 **Шаг 2:** Запишите **кружочек**: лицо, имя и **термометр**!", reply_markup=types.ReplyKeyboardRemove(), parse_mode="Markdown")

@dp.message(AppState.w_open_circle, F.video_note)
async def w_open_3(msg: types.Message, state: FSMContext):
    uid = msg.from_user.id
    now = datetime.now()
    cur.execute("INSERT INTO shifts (worker_id, date, start_time, last_activity) VALUES (?, ?, ?, ?)",
                (uid, now.strftime("%Y-%m-%d"), now.strftime("%H:%M"), now.strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    await state.clear()
    await msg.forward(BOSS_ID)
    await msg.answer(f"✅ Смена открыта в **{now.strftime('%H:%M')}**!", reply_markup=get_p2_kb(get_lang(uid)), parse_mode="Markdown")

# Этапы 1, 2, 3 (кружочки)
@dp.callback_query(F.data.in_(["w_s1", "w_s2", "w_s3"]))
async def w_steps_start(call: types.CallbackQuery, state: FSMContext):
    step = call.data.split("_")[1]
    await state.update_data(cur_step=step)
    await state.set_state(AppState.w_step_circle)
    f = int(get_set("females_count", "0"))
    m = int(get_set("males_count", "0"))
    kg = (f * FEED_FEMALE_G + m * FEED_MALE_G) / 1000
    prompts = {
        "s1": "🎥 Запишите **кружочек**: кормушки, вода и свет.",
        "s2": f"🎥 Норма корма: **{kg:.2f} кг** (👩 {f*FEED_FEMALE_G/1000:.2f} + 👨 {m*FEED_MALE_G/1000:.2f}). Запишите **кружочек** с весами и лицом!",
        "s3": "🎥 Запишите **кружочек**: уборка поддонов и чистота пола."
    }
    await call.message.answer(prompts[step], parse_mode="Markdown")
    await call.answer()

@dp.message(AppState.w_step_circle, F.video_note)
async def w_steps_done(msg: types.Message, state: FSMContext):
    data = await state.get_data()
    step = data["cur_step"]
    col = {"s1": "step1", "s2": "step2", "s3": "step3"}[step]
    cur.execute(f"UPDATE shifts SET {col} = 1, last_activity = ? WHERE worker_id = ? AND status = 'open'",
                (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg.from_user.id))
    conn.commit()
    await state.clear()
    await msg.forward(BOSS_ID)
    await msg.answer("✅ Этап принят и отправлен Боссу!")

# Сбор яиц + брак + наклейка с датой и временем + фото
@dp.callback_query(F.data == "w_eggs")
async def w_eggs_1(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(AppState.w_egg_trays)
    await call.message.answer("🥚 Сколько **целых лотков** (по 20 шт.) собрали? Введите число:")
    await call.answer()

@dp.message(AppState.w_egg_trays)
async def w_eggs_2(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Введите целое число:")
    await state.update_data(trays=int(msg.text))
    await state.set_state(AppState.w_egg_broken)
    await msg.answer("🥚💥 Сколько **битых / сломанных яиц** (в штуках)? Если нет — напишите `0`:")

@dp.message(AppState.w_egg_broken)
async def w_eggs_3(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Введите число:")
    data = await state.get_data()
    trays = data["trays"]
    broken = int(msg.text)
    await state.update_data(broken=broken)
    now = datetime.now()
    exp = now + timedelta(days=int(get_set("expiry_days", "30")))
    await state.set_state(AppState.w_egg_sticker_photo)
    await msg.answer(
        f"🏷 **ДЛЯ НАКЛЕЙКИ НА КОРОБКУ/ЛОТКИ:**\n"
        f"Дата сбора: **{now.strftime('%d.%m.%Y')}**\n"
        f"Время: **{now.strftime('%H:%M')}**\n"
        f"Целых: **{trays} лотков** | Срок до: **{exp.strftime('%d.%m.%Y')}**\n\n"
        f"📸 Наклейте стикер с этими данными, **сфотографируйте партию** и отправьте фото сюда:",
        parse_mode="Markdown"
    )

@dp.message(AppState.w_egg_sticker_photo, F.photo)
async def w_eggs_4(msg: types.Message, state: FSMContext):
    data = await state.get_data()
    trays = data["trays"]
    broken = data["broken"]
    photo_id = msg.photo[-1].file_id
    now = datetime.now()
    exp = now + timedelta(days=int(get_set("expiry_days", "30")))

    cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'eggs_trays'", (trays,))
    cur.execute("UPDATE stock SET qty = qty + ? WHERE item = 'broken_eggs'", (broken,))
    cur.execute("UPDATE stock SET qty = MAX(0, qty - ?) WHERE item = 'empty_trays'", (trays,))
    cur.execute("UPDATE shifts SET step4 = 1, last_activity = ? WHERE worker_id = ? AND status = 'open'",
                (now.strftime("%Y-%m-%d %H:%M:%S"), msg.from_user.id))
    cur.execute("INSERT INTO egg_batches (worker_id, trays, broken, photo_id, created_at, expire_date) VALUES (?, ?, ?, ?, ?, ?)",
                (msg.from_user.id, trays, broken, photo_id, now.strftime("%Y-%m-%d %H:%M"), exp.strftime("%Y-%m-%d")))
    bid = cur.lastrowid
    conn.commit()
    await state.clear()

    await bot.send_photo(BOSS_ID, photo_id, caption=f"🥚 **ПАРТИЯ №{bid} ПРИНЯТА**\nЦелых: **{trays} лот.** | Бой: **{broken} шт.**\nВремя: {now.strftime('%d.%m.%Y %H:%M')}", parse_mode="Markdown")
    await msg.answer(f"✅ Партия №{bid} записана на склад!")

# Отгрузка коробки в магазин + электронный чек
@dp.callback_query(F.data == "w_shop_box")
async def w_shop_1(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(AppState.w_shop_box_name)
    await call.message.answer("🏪 Введите **название магазина** для отгрузки:")
    await call.answer()

@dp.message(AppState.w_shop_box_name)
async def w_shop_2(msg: types.Message, state: FSMContext):
    shop = msg.text.strip()
    # Стоп-лист должников
    cur.execute("SELECT SUM(amount) FROM shop_debts WHERE shop_name = ? AND status = 'debt'", (shop,))
    debt = cur.fetchone()[0] or 0
    if debt >= 2000:
        await state.clear()
        await send_alarm(f"Попытка отгрузки в должник-магазин «{shop}» (долг {debt} сом.)!")
        return await msg.answer(f"⛔ **СТОП-ЛИСТ!** У магазина «{shop}» долг **{debt} сомони**. Сначала закройте долг на видео!", parse_mode="Markdown")
    await state.update_data(shop_name=shop)
    await state.set_state(AppState.w_shop_box_cnt)
    await msg.answer("📦 Сколько **больших коробок** (по 40 лотков) отгружаете? Введите число:")

@dp.message(AppState.w_shop_box_cnt)
async def w_shop_3(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Введите число коробок:")
    boxes = int(msg.text)
    trays = boxes * 40
    shop = (await state.get_data())["shop_name"]
    price = float(get_set("price_shop_tray", "12"))
    total = round(trays * price, 2)
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    cur.execute("UPDATE stock SET qty = qty - ? WHERE item = 'eggs_trays'", (trays,))
    cur.execute("UPDATE stock SET qty = MAX(0, qty - ?) WHERE item = 'empty_boxes'", (boxes,))
    cur.execute("INSERT INTO shop_debts (shop_name, boxes, trays, amount, status, created_at) VALUES (?, ?, ?, ?, 'debt', ?)",
                (shop, boxes, trays, total, now_str))
    did = cur.lastrowid
    conn.commit()
    await state.clear()

    receipt = (
        f"🧾 **ЧЕК ДОСТАВКИ В МАГАЗИН №{did}**\n"
        f"🏪 Магазин: **{shop}**\n"
        f"🕘 Время: {now_str}\n"
        f"📦 Отгружено: **{boxes} кор.** ({trays} лотков)\n"
        f"💰 Сумма долга магазина: **{total} сомони**"
    )
    await msg.answer(receipt, parse_mode="Markdown")
    await bot.send_message(BOSS_ID, receipt, parse_mode="Markdown")

# Закрытие долга магазина ТОЛЬКО через видео
@dp.callback_query(F.data == "w_close_debt")
async def w_debt_1(call: types.CallbackQuery, state: FSMContext):
    cur.execute("SELECT id, shop_name, amount FROM shop_debts WHERE status = 'debt'")
    rows = cur.fetchall()
    if not rows:
        return await call.answer("✅ Открытых долгов магазинов нет!", show_alert=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"🏪 {r[1]} — {r[2]} сом.", callback_data=f"paydebt_{r[0]}")] for r in rows])
    await call.message.answer("Выберите магазин, который возвращает долг:", reply_markup=kb)
    await call.answer()

@dp.callback_query(F.data.startswith("paydebt_"))
async def w_debt_2(call: types.CallbackQuery, state: FSMContext):
    did = int(call.data.split("_")[1])
    await state.update_data(debt_id=did)
    await state.set_state(AppState.w_debt_video)
    await call.message.answer("🎥 **ОБЯЗАТЕЛЬНОЕ ВИДЕО!** Запишите видео (или кружочек), где представитель магазина говорит на камеру, что отдает долг и называет сумму:")
    await call.answer()

@dp.message(AppState.w_debt_video, F.video | F.video_note)
async def w_debt_3(msg: types.Message, state: FSMContext):
    vid = msg.video.file_id if msg.video else msg.video_note.file_id
    did = (await state.get_data())["debt_id"]
    cur.execute("SELECT shop_name, amount FROM shop_debts WHERE id = ?", (did,))
    shop, amount = cur.fetchone()
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

    cur.execute("UPDATE shop_debts SET status = 'paid', video_id = ?, closed_by = ?, closed_at = ? WHERE id = ?",
                (vid, msg.from_user.id, now_str, did))
    res_pct = float(get_set("reserve_pct", "30")) / 100
    set_val("reserve_balance", round(float(get_set("reserve_balance", "0")) + amount * res_pct, 2))
    cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str) VALUES ('income', ?, ?, ?, ?)",
                (f"Возврат долга: {shop}", amount, datetime.now().strftime("%Y-%m"), datetime.now().strftime("%d.%m.%Y")))
    conn.commit()
    await state.clear()

    await msg.forward(BOSS_ID)
    await bot.send_message(BOSS_ID, f"✅ **ДОЛГ МАГАЗИНА ПОГАШЕН**\n🏪 Магазин: **{shop}**\n💰 Сумма: **{amount} сомони**\n🕘 Время: {now_str}\n👤 Принял ID: `{msg.from_user.id}`", parse_mode="Markdown")
    await msg.answer(f"✅ Долг магазина «{shop}» ({amount} сом.) закрыт!")

# Расходники, свет, вода, ветаптека, ремонт (списание из Резерва)
@dp.callback_query(F.data == "w_supplies")
async def w_sup_1(call: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Привезли мешки корма", callback_data="sup_full_bags"),
         InlineKeyboardButton(text="➕ Привезли пустые лотки", callback_data="sup_empty_trays")],
        [InlineKeyboardButton(text="➕ Привезли коробки", callback_data="sup_empty_boxes"),
         InlineKeyboardButton(text="💡 Оплата за свет", callback_data="sup_light")],
        [InlineKeyboardButton(text="💧 Оплата за воду", callback_data="sup_water"),
         InlineKeyboardButton(text="💊 Лекарства / Ремонт / Бочка", callback_data="sup_repair")]
    ])
    await call.message.answer("📦 Выберите операцию по расходникам, коммуналке или ремонту:", reply_markup=kb)
    await call.answer()

@dp.callback_query(F.data.startswith("sup_"))
async def w_sup_2(call: types.CallbackQuery, state: FSMContext):
    stype = call.data.replace("sup_", "")
    await state.update_data(stype=stype)
    if stype in ["full_bags", "empty_trays", "empty_boxes"]:
        await state.set_state(AppState.w_supply_qty)
        await call.message.answer("Введите количество (штук/мешков):")
    else:
        await state.update_data(sqty=0)
        await state.set_state(AppState.w_supply_cost)
        await call.message.answer("Введите сумму расхода в сомони:")
    await call.answer()

@dp.message(AppState.w_supply_qty)
async def w_sup_3(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Введите число:")
    await state.update_data(sqty=int(msg.text))
    await state.set_state(AppState.w_supply_cost)
    await msg.answer("Сколько денег (в сомони) потрачено на закупку?")

@dp.message(AppState.w_supply_cost)
async def w_sup_4(msg: types.Message, state: FSMContext):
    try: cost = float(msg.text.replace(",", "."))
    except ValueError: return await msg.answer("Введите сумму цифрами:")
    data = await state.get_data()
    stype, sqty = data["stype"], data["sqty"]
    if sqty > 0:
        cur.execute("UPDATE stock SET qty = qty + ? WHERE item = ?", (sqty, stype))
    # Списываем из резерва
    cur_res = float(get_set("reserve_balance", "0"))
    set_val("reserve_balance", round(max(0, cur_res - cost), 2))
    cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str, is_reserve) VALUES ('expense', ?, ?, ?, ?, 1)",
                (f"Расход ({stype}): {sqty} шт.", cost, datetime.now().strftime("%Y-%m"), datetime.now().strftime("%d.%m.%Y")))
    conn.commit()
    await state.clear()
    await msg.answer(f"✅ Записано! Расход **{cost} сом.** списан из Резерва кассы.", parse_mode="Markdown")

# Заявление при найме + Увольнение (только с 0 долгов и заменой)
@dp.callback_query(F.data == "w_apply")
async def w_apply_1(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(AppState.w_apply_photo)
    await call.message.answer(
        "📝 **ЗАЯВЛЕНИЕ О ПРИЕМЕ НА РАБОТУ**\nПерепишите от руки на лист бумаги, поставьте подпись и отправьте фото сюда:\n\n"
        "_«Я, ФИО, добровольно устраиваюсь в AGROBOSS SHAHRINA, обязуюсь соблюдать дисциплину, вести честный учет, несу материальную ответственность и при увольнении обязуюсь погасить все долги и поставить замену вместо себя. Дата, Подпись.»_",
        parse_mode="Markdown"
    )
    await call.answer()

@dp.message(AppState.w_apply_photo, F.photo)
async def w_apply_2(msg: types.Message, state: FSMContext):
    pid = msg.photo[-1].file_id
    uid = msg.from_user.id
    cur.execute("UPDATE workers SET app_photo = ?, status = 'pending' WHERE user_id = ?", (pid, uid))
    conn.commit()
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Принять на работу", callback_data=f"hire_{uid}")]])
    await bot.send_photo(BOSS_ID, pid, caption=f"📝 **НОВОЕ ЗАЯВЛЕНИЕ НА РАБОТУ**\nКандидат: {msg.from_user.full_name} (`{uid}`)", reply_markup=kb, parse_mode="Markdown")
    await msg.answer("✅ Ваше заявление отправлено Руководителю на проверку!")

@dp.callback_query(F.data.startswith("hire_"))
async def boss_hire(call: types.CallbackQuery):
    uid = int(call.data.split("_")[1])
    cur.execute("UPDATE workers SET status = 'active' WHERE user_id = ?", (uid,))
    conn.commit()
    await bot.send_message(uid, "🎉 Ваше заявление одобрено! Вы приняты на работу.")
    await call.answer("✅ Сотрудник принят!")

@dp.callback_query(F.data == "w_quit")
async def w_quit_check(call: types.CallbackQuery):
    uid = call.from_user.id
    cur.execute("SELECT SUM(amount) FROM fines WHERE worker_id = ? AND status = 'pending'", (uid,))
    fines = cur.fetchone()[0] or 0
    if fines > 0:
        return await call.message.answer(f"⛔ **Увольнение невозможно!** У вас есть непогашенные штрафы/долги на **{fines} сомони**. Сначала погасите долг и приведите замену вместо себя.", parse_mode="Markdown")
    await bot.send_message(BOSS_ID, f"🚪 Сотрудник `{uid}` подал запрос на увольнение (долги: 0 сом.). Требуется регистрация замены.")
    await call.message.answer("📋 Запрос передан Шефу. Приведите нового сотрудника для оформления замены.")
    await call.answer()

# ================= СТРАНИЦА 3: ГЛАВНЫЙ ПУЛЬТ АДМИНА (ВСЁ ОТ НАЧАЛА ДО КОНЦА) =================
async def show_page3(target):
    panic = get_set("panic_mode", "0") == "1"
    if panic:
        text = (
            "👑 **ГЛАВНЫЙ ПУЛЬТ УПРАВЛЕНИЯ (Страница 3)**\n\n"
            "💰 Касса: **0 сомони** (Резерв: 0 сом.)\n"
            "🔐 Сейф «На мечту»: **0 сомони**\n"
            "🥚 Склад яиц: **0 лотков**\n"
            "🏪 Долги магазинов: **0 сомони**"
        )
    else:
        cur.execute("SELECT SUM(amount) FROM finance WHERE type='income'")
        inc = cur.fetchone()[0] or 0
        cur.execute("SELECT SUM(amount) FROM finance WHERE type='expense'")
        exp = cur.fetchone()[0] or 0
        cash = round(inc - exp, 2)
        res = float(get_set("reserve_balance", "0"))
        safe = float(get_set("dream_safe", "0"))
        cur.execute("SELECT qty FROM stock WHERE item='eggs_trays'")
        eggs = int(cur.fetchone()[0] or 0)
        cur.execute("SELECT SUM(amount) FROM shop_debts WHERE status='debt'")
        debts = round(cur.fetchone()[0] or 0, 2)
        text = (
            f"👑 **ГЛАВНЫЙ ПУЛЬТ УПРАВЛЕНИЯ (Страница 3)**\n\n"
            f"💰 Общая касса: **{cash} сомони**\n"
            f"🛡️ Неприкосновенный резерв (корм/свет/вода): **{res} сомони**\n"
            f"💵 Чистая прибыль на руки: **{round(max(0, cash - res), 2)} сомони**\n"
            f"🔐 Сейф «На мечту»: **{safe} сомони**\n"
            f"🥚 Склад яиц: **{eggs} лотков** | 🏪 Долги магазинов: **{debts} сомони**"
        )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Бухгалтерия по месяцам", callback_data="p3_months"),
         InlineKeyboardButton(text="🔐 Сейф «На мечту»", callback_data="p3_safe")],
        [InlineKeyboardButton(text="💳 Зарплата + Премия %", callback_data="p3_salary"),
         InlineKeyboardButton(text="⚠️ Штрафы (Простить / Вычесть)", callback_data="p3_fines")],
        [InlineKeyboardButton(text="🏪 Долги магазинов и Видео", callback_data="p3_debts"),
         InlineKeyboardButton(text="✏️ / 🚮 Исправить ошибки", callback_data="p3_edit_logs")],
        [InlineKeyboardButton(text="⚙️ Цены, PIN-коды и Управляющий", callback_data="p3_settings"),
         InlineKeyboardButton(text="🧹 Сбросить счет с нуля", callback_data="p3_reset_ask")]
    ])
    await target.answer(text, reply_markup=kb, parse_mode="Markdown")

# Бухгалтерия по месяцам (1-й, 2-й, 3-й месяц...)
@dp.callback_query(F.data == "p3_months")
async def p3_months_report(call: types.CallbackQuery):
    if get_set("panic_mode", "0") == "1":
        return await call.answer("Данных за месяцы пока нет.", show_alert=True)
    cur.execute("SELECT DISTINCT month_str FROM finance ORDER BY month_str ASC")
    months = [r[0] for r in cur.fetchall()]
    if not months:
        return await call.answer("Финансовых записей пока нет.", show_alert=True)
    lines = ["📊 **БУХГАЛТЕРИЯ ПО МЕСЯЦАМ:**\n"]
    for idx, m in enumerate(months, 1):
        cur.execute("SELECT SUM(amount) FROM finance WHERE type='income' AND month_str=?", (m,))
        inc = cur.fetchone()[0] or 0
        cur.execute("SELECT SUM(amount) FROM finance WHERE type='expense' AND month_str=?", (m,))
        exp = cur.fetchone()[0] or 0
        lines.append(f"📅 **{idx}-й месяц ({m}):**\n🟢 Доход: +{inc} сом. | 🔴 Расход: -{exp} сом.\n💰 **Чистая прибыль: {round(inc - exp, 2)} сомони**\n")
    await call.message.answer("\n".join(lines), parse_mode="Markdown")
    await call.answer()

# Сейф на мечту
@dp.callback_query(F.data == "p3_safe")
async def p3_safe_open(call: types.CallbackQuery, state: FSMContext):
    safe = "0" if get_set("panic_mode", "0") == "1" else get_set("dream_safe", "0")
    await state.set_state(AppState.a_safe_add)
    await call.message.answer(f"🔐 **ЛИЧНЫЙ СЕЙФ «НА МЕЧТУ»**\nНакоплено: **{safe} сомони**\n\nВведите сумму, чтобы пополнить сейф (или с минусом, чтобы снять):", parse_mode="Markdown")
    await call.answer()

# Зарплата со свободным % премии
@dp.callback_query(F.data == "p3_salary")
async def p3_sal_1(call: types.CallbackQuery, state: FSMContext):
    cur.execute("SELECT user_id, name FROM workers WHERE status = 'active'")
    rows = cur.fetchall()
    if not rows:
        return await call.answer("Нет активных работников.", show_alert=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"👷 {r[1]}", callback_data=f"salw_{r[0]}")] for r in rows])
    await call.message.answer("Выберите работника для расчета зарплаты:", reply_markup=kb)
    await call.answer()

@dp.callback_query(F.data.startswith("salw_"))
async def p3_sal_2(call: types.CallbackQuery, state: FSMContext):
    wid = int(call.data.split("_")[1])
    await state.update_data(sal_wid=wid)
    await state.set
