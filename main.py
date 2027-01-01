import asyncio
import sqlite3
import math
import logging
import os
from datetime import datetime, timedelta, timezone
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile

BOT_TOKEN = "9204333640:AAFj7IWnhHcB3105RYkl_Dpw6HdvXRjg2fc"
BOSS_ID = 8229734331
FARM_LAT, FARM_LON, MAX_DIST = 38.536828, 68.339314, 150
DB_NAME = "agroboss_2027.db"
TZ_TJ = timezone(timedelta(hours=5))

def get_now():
    return datetime.now(TZ_TJ).replace(tzinfo=None)

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
conn = sqlite3.connect(DB_NAME)
cur = conn.cursor()

def init_db():
    cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, val TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS workers (user_id INTEGER PRIMARY KEY, name TEXT, lang TEXT DEFAULT 'ru', card TEXT DEFAULT '', status TEXT DEFAULT 'active', app_photo TEXT DEFAULT '')")
    cur.execute("CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY, name TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS stock (item TEXT PRIMARY KEY, qty REAL)")
    cur.execute("CREATE TABLE IF NOT EXISTS egg_batches (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, trays INTEGER, broken INTEGER, photo_id TEXT, created_at TEXT, expire_date TEXT, is_promo INTEGER DEFAULT 0)")
    cur.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, client_id INTEGER, trays INTEGER, total_price REAL, phone TEXT, address TEXT, status TEXT DEFAULT 'new', created_at TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS shop_debts (id INTEGER PRIMARY KEY AUTOINCREMENT, shop_name TEXT, boxes INTEGER, trays INTEGER, amount REAL, status TEXT DEFAULT 'debt', video_id TEXT DEFAULT '', closed_by INTEGER DEFAULT 0, created_at TEXT, closed_at TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS finance (id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT, category TEXT, amount REAL, month_str TEXT, date_str TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS fines (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, amount REAL, reason TEXT, status TEXT DEFAULT 'pending', date_str TEXT, month_str TEXT)")
    cur.execute("CREATE TABLE IF NOT EXISTS shifts (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id INTEGER, date TEXT, start_time TEXT, end_time TEXT, step1 INTEGER DEFAULT 0, step2 INTEGER DEFAULT 0, step3 INTEGER DEFAULT 0, step4 INTEGER DEFAULT 0, status TEXT DEFAULT 'open')")

    defaults = {
        'females_count': '0', 'males_count': '0', 'price_1_tray': '15', 'price_2_trays': '29',
        'price_shop_tray': '12', 'expiry_days': '30', 'alert_before_days': '12',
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

def get_set(k, d=""):
    cur.execute("SELECT val FROM settings WHERE key=?", (k,))
    r = cur.fetchone()
    return r[0] if r else d

def set_val(k, v):
    cur.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (k, str(v)))
    conn.commit()

def get_lang(uid):
    cur.execute("SELECT lang FROM workers WHERE user_id=?", (uid,))
    r = cur.fetchone()
    return r[0] if r else "ru"

def is_boss(uid):
    if uid == BOSS_ID: return True
    cur.execute("SELECT 1 FROM admins WHERE user_id=?", (uid,))
    return cur.fetchone() is not None

UI = {
    "ru": {
        "choose": "🏢 **AGROBOSS SHAHRINA**\nВыберите страницу для входа:",
        "p1": "1️⃣ Витрина и Заказ яиц", "p2": "2️⃣ Рабочий кабинет", "p3": "3️⃣ Личный кабинет",
        "pin": "🔑 Введите PIN-код:", "bad": "⛔ Неверный PIN-код!",
        "fake": "⏳ **Извините, здесь пока что ничего нет.**\nРаздел в разработке. Попробуйте позже...",
        "shop": "🥚 **ПЕРЕПЕЛИНЫЕ ЯЙЦА (Лоток 20 шт.)**\n🔥 Акция: 1 лоток = **{p1} сом.** | 2 лотка = **{p2} сом.**\n📦 В наличии: **{st} лотков**\n\n🛒 Выбор: **{q} лотков** ({e} шт.)\n💰 К оплате: **{tot} сомони**",
        "w_ok": "👷 **РАБОЧИЙ КАБИНЕТ (Страница 2)**\nСоблюдайте дисциплину и снимайте кружочки с термометром!",
        "help": "🤖 **Авто-поддержка:**\n1. Смена открывается по GPS у сарая + кружочек с термометром.\n2. Яйца сдаются с фото наклейки (дата и время).\n3. Долги магазинов закрываются только через видео."
    },
    "tj": {
        "choose": "🏢 **AGROBOSS SHAHRINA**\nСаҳифаро интихоб кунед:",
        "p1": "1️⃣ Харидани тухм", "p2": "2️⃣ Кабинети корӣ", "p3": "3️⃣ Кабинети шахсӣ",
        "pin": "🔑 PIN-кодро нависед:", "bad": "⛔ PIN-код нодуруст аст!",
        "fake": "⏳ **Бубахшед, дар ин ҷо ҳоло чизе нест.**\nБахш дар ҳоли таҳия аст...",
        "shop": "🥚 **ТУХМИ БЕДОНА (Лоток 20 дона)**\n🔥 Аксия: 1 лоток = **{p1} сом.** | 2 лоток = **{p2} сом.**\n📦 Дар анбор: **{st} лоток**\n\n🛒 Интихоб: **{q} лоток** ({e} дона)\n💰 Ҳамагӣ: **{tot} сомонӣ**",
        "w_ok": "👷 **КАБИНЕТИ КОРӢ (Саҳифаи 2)**\nИнтизомро риоя кунед ва дар кружок термометрро нишон диҳед!",
        "help": "🤖 **Ёрдамчӣ:**\n1. Смена бо GPS ва кружок бо термометр кушода мешавад.\n2. Тухмҳо бо акси наклейка супорида мешаванд.\n3. Қарзи мағозаҳо танҳо бо видео пӯшида мешавад."
    },
    "uz": {
        "choose": "🏢 **AGROBOSS SHAHRINA**\nKirish uchun sahifani tanlang:",
        "p1": "1️⃣ Tuxum sotib olish", "p2": "2️⃣ Ishchi kabineti", "p3": "3️⃣ Shaxsiy kabinet",
        "pin": "🔑 PIN-kodni kiriting:", "bad": "⛔ PIN-kod noto'g'ri!",
        "fake": "⏳ **Kechirasiz, bu yerda hozircha hech narsa yo'q.**\nBo'lim tayyorlanmoqda...",
        "shop": "🥚 **BEDANA TUXUMI (Lotok 20 dona)**\n🔥 Aksiya: 1 lotok = **{p1} som.** | 2 lotok = **{p2} som.**\n📦 Omborda: **{st} lotok**\n\n🛒 Tanlov: **{q} lotok** ({e} dona)\n💰 Jami: **{tot} somoniy**",
        "w_ok": "👷 **ISHCHI KABINETI (2-sahifa)**\nIntizomga rioya qiling va krujokda termometrni ko'rsating!",
        "help": "🤖 **Yordamchi:**\n1. Smena GPS va termometrli krujok bilan ochiladi.\n2. Tuxumlar sana yozilgan rasm bilan topshiriladi.\n3. Do'kon qarzlari faqat video orqali yopiladi."
    },
    "en": {
        "choose": "🏢 **AGROBOSS SHAHRINA**\nSelect a page to enter:",
        "p1": "1️⃣ Egg Store", "p2": "2️⃣ Worker Terminal", "p3": "3️⃣ Private Panel",
        "pin": "🔑 Enter PIN code:", "bad": "⛔ Wrong PIN code!",
        "fake": "⏳ **Sorry, nothing here yet.**\nSection is under construction...",
        "shop": "🥚 **QUAIL EGGS (Tray 20 pcs)**\n🔥 Promo: 1 tray = **{p1} som.** | 2 trays = **{p2} som.**\n📦 Stock: **{st} trays**\n\n🛒 Selected: **{q} trays** ({e} pcs)\n💰 Total: **{tot} somoni**",
        "w_ok": "👷 **WORKER TERMINAL (Page 2)**\nFollow discipline and show thermometer in video notes!",
        "help": "🤖 **Auto-Support:**\n1. Open shift via GPS + thermometer video note.\n2. Submit eggs with date sticker photo.\n3. Close shop debts via video only."
    }
}

def lang_row(tag):
    return [InlineKeyboardButton(text=f"{f} {l.upper()}", callback_data=f"tr_{tag}_{l}") for f, l in [("🇷🇺","ru"),("🇹🇯","tj"),("🇺🇿","uz"),("🇬🇧","en")]]

def calc_price(q):
    p1, p2 = float(get_set('price_1_tray','15')), float(get_set('price_2_trays','29'))
    return round((q // 2) * p2 + (q % 2) * p1, 2)

def calc_dist(lat1, lon1, lat2, lon2):
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin(math.radians(lat2-lat1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(lon2-lon1)/2)**2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

class St(StatesGroup):
    pin = State(); ord_ph = State(); ord_ad = State()
    w_geo = State(); w_open = State(); w_step = State()
    w_et = State(); w_eb = State(); w_ep = State()
    w_sn = State(); w_sc = State(); w_dv = State()
    w_sq = State(); w_scost = State(); w_app = State()
    a_sb = State(); a_sp = State(); a_fa = State(); a_fr = State()
    a_safe = State(); a_set = State(); a_ed = State()

def main_kb(lang="ru"):
    t = UI[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t["p1"], callback_data="op_p1")],
        [InlineKeyboardButton(text=t["p2"], callback_data="op_p2")],
        [InlineKeyboardButton(text=t["p3"], callback_data="op_p3")],
        lang_row("main")
    ])

@dp.message(Command("start"))
async def cmd_start(msg: types.Message, state: FSMContext):
    await state.clear()
    uid = msg.from_user.id
    cur.execute("INSERT OR IGNORE INTO workers (user_id, name, status) VALUES (?, ?, 'guest')", (uid, msg.from_user.full_name))
    conn.commit()
    lang = get_lang(uid)
    await msg.answer(UI[lang]["choose"], reply_markup=main_kb(lang), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("tr_"))
async def tr_btn(call: types.CallbackQuery):
    _, ctx, lang = call.data.split("_")
    cur.execute("UPDATE workers SET lang=? WHERE user_id=?", (lang, call.from_user.id))
    conn.commit()
    if ctx == "main": await call.message.edit_text(UI[lang]["choose"], reply_markup=main_kb(lang), parse_mode="Markdown")
    elif ctx == "p2": await call.message.edit_text(UI[lang]["w_ok"], reply_markup=p2_kb(lang), parse_mode="Markdown")
    elif ctx == "help": await call.message.edit_text(UI[lang]["help"], reply_markup=InlineKeyboardMarkup(inline_keyboard=[lang_row("help")]), parse_mode="Markdown")
    await call.answer()

@dp.callback_query(F.data.startswith("op_"))
async def ask_pin(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(tp=call.data.split("_")[1])
    await state.set_state(St.pin)
    await call.message.answer(UI[get_lang(call.from_user.id)]["pin"])
    await call.answer()

@dp.message(F.text)
async def text_router(msg: types.Message, state: FSMContext):
    txt, uid, st = msg.text.strip(), msg.from_user.id, await state.get_state()

    if txt == get_set("secret_word", "шахринав777") and is_boss(uid):
        try: await msg.delete()
        except Exception: pass
        await state.clear()
        return await show_p3(msg)

    if txt == get_set("panic_word", "тревога000"):
        try: await msg.delete()
        except Exception: pass
        set_val("panic_mode", "1")
        tid = int(get_set("trusted_id", "0"))
        if tid:
            cur.execute("SELECT SUM(amount) FROM finance WHERE type='income'")
            inc = cur.fetchone()[0] or 0
            cur.execute("SELECT SUM(amount) FROM finance WHERE type='expense'")
            exp = cur.fetchone()[0] or 0
            sos = f"🆘 **ЭКСТРЕННЫЙ СИГНАЛ!**\n📍 https://google.com{FARM_LAT},{FARM_LON}\n🔑 PIN3: `{get_set('pin_p3')}` | Возврат: `{get_set('restore_word')}`\n💰 Касса: {inc-exp} сом. | Сейф: {get_set('dream_safe')} сом.\n✉️ {get_set('sos_letter')}"
            try:
                await bot.send_message(tid, sos, parse_mode="Markdown")
                if os.path.exists(DB_NAME): await bot.send_document(tid, FSInputFile(DB_NAME))
            except Exception: pass
        return await show_p3(msg)

    if txt == get_set("restore_word", "вернуть777") and is_boss(uid):
        try: await msg.delete()
        except Exception: pass
        set_val("panic_mode", "0")
        await msg.answer("✅ **Данные восстановлены!**", parse_mode="Markdown")
        return await show_p3(msg)

    if st == St.pin.state:
        try: await msg.delete()
        except Exception: pass
        tp = (await state.get_data()).get("tp")
        lang = get_lang(uid)
        if tp == "p1" and txt == get_set("pin_p1", "1111"):
            await state.clear(); return await send_shop(msg, 1, lang)
        elif tp == "p2" and txt == get_set("pin_p2", "2222"):
            await state.clear(); return await msg.answer(UI[lang]["w_ok"], reply_markup=p2_kb(lang), parse_mode="Markdown")
        elif tp == "p3" and txt == get_set("pin_p3", "854290") and is_boss(uid):
            await state.clear()
            u_str, now = get_set("p3_unlock_at", ""), get_now()
            if u_str and now >= datetime.strptime(u_str, "%Y-%m-%d %H:%M:%S"):
                set_val("p3_unlock_at", ""); return await show_p3(msg)
            if not u_str: set_val("p3_unlock_at", (now + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"))
            return await msg.answer(UI[lang]["fake"], parse_mode="Markdown")
        return await msg.answer(UI[lang]["bad"])

    if st: await handle_fsm(msg, state, st, txt)

async def send_shop(target, q, lang, edit=False):
    cur.execute("SELECT qty FROM stock WHERE item='eggs_trays'")
    st = int(cur.fetchone()[0] or 0)
    tot = calc_price(q)
    txt = UI[lang]["shop"].format(p1=get_set('price_1_tray','15'), p2=get_set('price_2_trays','29'), st=st, q=q, e=q*20, tot=tot)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➖", callback_data=f"sh_d_{q}"), InlineKeyboardButton(text=f"{q} лот.", callback_data="no"), InlineKeyboardButton(text="➕", callback_data=f"sh_i_{q}")],
        [InlineKeyboardButton(text=f"✅ Оформить ({tot} сом.)", callback_data=f"sh_b_{q}")],
        [InlineKeyboardButton(text="❌ Отменить мой заказ", callback_data="sh_cancel")],
        lang_row("main")
    ])
    if edit: await target.edit_text(txt, reply_markup=kb, parse_mode="Markdown")
    else: await target.answer(txt, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("sh_i_") | F.data.startswith("sh_d_"))
async def sh_qty(call: types.CallbackQuery):
    _, act, q = call.data.split("_"); q = int(q)
    cur.execute("SELECT qty FROM stock WHERE item='eggs_trays'")
    st = int(cur.fetchone()[0] or 0)
    q = min(max(1, st), q + 1) if act == "i" else max(1, q - 1)
    await send_shop(call.message, q, get_lang(call.from_user.id), True); await call.answer()

@dp.callback_query(F.data.startswith("sh_b_"))
async def sh_buy(call: types.CallbackQuery, state: FSMContext):
    q = int(call.data.split("_")[2])
    cur.execute("SELECT qty FROM stock WHERE item='eggs_trays'")
    if (cur.fetchone()[0] or 0) < q: return await call.answer("⛔ Недостаточно лотков!", show_alert=True)
    await state.update_data(oq=q); await state.set_state(St.ord_ph)
    await call.message.answer("📱 Отправьте **номер телефона**:", reply_markup=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📲 Мой номер", request_contact=True)]], resize_keyboard=True), parse_mode="Markdown")
    await call.answer()

@dp.message(St.ord_ph)
async def sh_ph(msg: types.Message, state: FSMContext):
    await state.update_data(oph=msg.contact.phone_number if msg.contact else msg.text.strip())
    await state.set_state(St.ord_ad)
    await msg.answer("📍 Напишите **адрес доставки** или отправьте геопозицию:", reply_markup=types.ReplyKeyboardRemove(), parse_mode="Markdown")

@dp.message(St.ord_ad)
async def sh_ad(msg: types.Message, state: FSMContext):
    ad = f"https://google.com{msg.location.latitude},{msg.location.longitude}" if msg.location else msg.text.strip()
    d = await state.get_data(); q, ph, tot = d["oq"], d["oph"], calc_price(d["oq"])
    now = get_now()
    cur.execute("UPDATE stock SET qty=qty-? WHERE item='eggs_trays'", (q,))
    cur.execute("INSERT INTO orders (client_id, trays, total_price, phone, address, created_at) VALUES (?,?,?,?,?,?)", (msg.from_user.id, q, tot, ph, ad, now.strftime("%Y-%m-%d %H:%M")))
    oid = cur.lastrowid
    res_p = round(tot * (float(get_set("reserve_pct","30"))/100), 2)
    set_val("reserve_balance", round(float(get_set("reserve_balance","0")) + res_p, 2))
    cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str) VALUES ('income',?,?,?,?)", (f"Заказ №{oid} ({q} лот.)", tot, now.strftime("%Y-%m"), now.strftime("%d.%m.%Y")))
    conn.commit(); await state.clear()
    await msg.answer(f"✅ **Заказ №{oid} принят!** Сумма: {tot} сом.", parse_mode="Markdown")
    await bot.send_message(BOSS_ID, f"🛒 **ЗАКАЗ №{oid}** | 📞 `{ph}` | 📍 {ad} | 🥚 {q} лот. ({tot} сом.)", parse_mode="Markdown")

@dp.callback_query(F.data == "sh_cancel")
async def sh_can(call: types.CallbackQuery):
    cur.execute("SELECT id, trays, total_price FROM orders WHERE client_id=? AND status='new' ORDER BY id DESC LIMIT 1", (call.from_user.id,))
    r = cur.fetchone()
    if not r: return await call.answer("Нет активных заказов.", show_alert=True)
    oid, tr, tot = r; now = get_now()
    cur.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
    cur.execute("UPDATE stock SET qty=qty+? WHERE item='eggs_trays'", (tr,))
    cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str) VALUES ('expense',?,?,?,?)", (f"Отмена заказа №{oid}", tot, now.strftime("%Y-%m"), now.strftime("%d.%m.%Y")))
    conn.commit()
    await call.message.answer(f"❌ Заказ №{oid} отменён, лотки возвращены на склад.")
    await call.answer()

def p2_kb(lang="ru"):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🟢 Открыть смену (GPS+Кружочек)", callback_data="w_open"), InlineKeyboardButton(text="🔴 Закрыть смену", callback_data="w_close")],
        [InlineKeyboardButton(text="1️⃣ Вода/Корм", callback_data="w_s1"), InlineKeyboardButton(text="2️⃣ Весы", callback_data="w_s2"), InlineKeyboardButton(text="3️⃣ Уборка", callback_data="w_s3")],
        [InlineKeyboardButton(text="🥚 Сдать сбор яиц + Наклейка", callback_data="w_eggs"), InlineKeyboardButton(text="🏪 Коробка в магазин", callback_data="w_box")],
        [InlineKeyboardButton(text="🎥 Закрыть долг магазина", callback_data="w_debt"), InlineKeyboardButton(text="📦 Расходники/Свет/Вода", callback_data="w_sup")],
        [InlineKeyboardButton(text="📝 Заявление на работу", callback_data="w_app"), InlineKeyboardButton(text="🤖 Поддержка", callback_data="w_help")],
        lang_row("p2")
    ])

@dp.callback_query(F.data == "w_help")
async def wh(call: types.CallbackQuery):
    await call.message.answer(UI[get_lang(call.from_user.id)]["help"], reply_markup=InlineKeyboardMarkup(inline_keyboard=[lang_row("help")]), parse_mode="Markdown")
    await call.answer()

@dp.callback_query(F.data == "w_open")
async def wo1(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(St.w_geo)
    await call.message.answer("📍 Отправьте геолокацию сарая:", reply_markup=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📍 Геолокация", request_location=True)]], resize_keyboard=True))
    await call.answer()

@dp.message(St.w_geo, F.location)
async def wo2(msg: types.Message, state: FSMContext):
    dist = calc_dist(FARM_LAT, FARM_LON, msg.location.latitude, msg.location.longitude)
    if dist > MAX_DIST: return await msg.answer(f"⛔ Вы в {int(dist)} м от сарая!", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(St.w_open)
    await msg.answer("🎥 Запишите **кружочек**: лицо, имя и **термометр**!", reply_markup=types.ReplyKeyboardRemove(), parse_mode="Markdown")

@dp.message(St.w_open, F.video_note)
async def wo3(msg: types.Message, state: FSMContext):
    now = get_now()
    cur.execute("INSERT INTO shifts (worker_id, date, start_time) VALUES (?,?,?)", (msg.from_user.id, now.strftime("%Y-%m-%d"), now.strftime("%H:%M")))
    conn.commit(); await state.clear(); await msg.forward(BOSS_ID)
    await msg.answer(f"✅ Смена открыта в **{now.strftime('%H:%M')}**!", reply_markup=p2_kb(get_lang(msg.from_user.id)), parse_mode="Markdown")

@dp.callback_query(F.data.in_(["w_s1", "w_s2", "w_s3"]))
async def ws1(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(cs=call.data.split("_")[1]); await state.set_state(St.w_step)
    await call.message.answer("🎥 Запишите **кружочек** выполнения этапа:", parse_mode="Markdown"); await call.answer()

@dp.message(St.w_step, F.video_note)
async def ws2(msg: types.Message, state: FSMContext):
    col = {"s1":"step1","s2":"step2","s3":"step3"}[(await state.get_data())["cs"]]
    cur.execute(f"UPDATE shifts SET {col}=1 WHERE worker_id=? AND status='open'", (msg.from_user.id,))
    conn.commit(); await state.clear(); await msg.forward(BOSS_ID); await msg.answer("✅ Этап принят!")

@dp.callback_query(F.data == "w_close")
async def wc1(call: types.CallbackQuery):
    cur.execute("UPDATE shifts SET status='closed', end_time=? WHERE worker_id=? AND status='open'", (get_now().strftime("%H:%M"), call.from_user.id))
    conn.commit(); await call.message.answer("🏁 Смена закрыта!"); await call.answer()

@dp.callback_query(F.data == "w_eggs")
async def we1(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(St.w_et); await call.message.answer("🥚 Сколько **целых лотков** собрали? Введите число:"); await call.answer()

@dp.message(St.w_et)
async def we2(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Введите число:")
    await state.update_data(tr=int(msg.text)); await state.set_state(St.w_eb)
    await msg.answer("🥚💥 Сколько **битых яиц** (шт.)? Если нет — `0`:")

@dp.message(St.w_eb)
async def we3(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Введите число:")
    await state.update_data(br=int(msg.text)); await state.set_state(St.w_ep)
    now = get_now()
    await msg.answer(f"🏷 Напишите на наклейке: **{now.strftime('%d.%m.%Y %H:%M')}**, наклейте и отправьте **фото партии**:", parse_mode="Markdown")

@dp.message(St.w_ep, F.photo)
async def we4(msg: types.Message, state: FSMContext):
    d = await state.get_data(); tr, br = d["tr"], d["br"]; pid = msg.photo[-1].file_id
    now = get_now(); exp = now + timedelta(days=int(get_set("expiry_days","30")))
    cur.execute("UPDATE stock SET qty=qty+? WHERE item='eggs_trays'", (tr,))
    cur.execute("UPDATE stock SET qty=qty+? WHERE item='broken_eggs'", (br,))
    cur.execute("INSERT INTO egg_batches (worker_id, trays, broken, photo_id, created_at, expire_date) VALUES (?,?,?,?,?,?)", (msg.from_user.id, tr, br, pid, now.strftime("%Y-%m-%d %H:%M"), exp.strftime("%Y-%m-%d")))
    conn.commit(); await state.clear()
    await bot.send_photo(BOSS_ID, pid, caption=f"🥚 Сбор принят: **{tr} лот.** | Бой: **{br} шт.**", parse_mode="Markdown")
    await msg.answer("✅ Партия записана на склад!")

@dp.callback_query(F.data == "w_box")
async def wb1(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(St.w_sn); await call.message.answer("🏪 Введите название магазина:"); await call.answer()

@dp.message(St.w_sn)
async def wb2(msg: types.Message, state: FSMContext):
    await state.update_data(sn=msg.text.strip()); await state.set_state(St.w_sc)
    await msg.answer("📦 Сколько коробок (по 40 лотков)? Введите число:")

@dp.message(St.w_sc)
async def wb3(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Введите число:")
    bx = int(msg.text); tr = bx * 40; sn = (await state.get_data())["sn"]
    tot = round(tr * float(get_set("price_shop_tray","12")), 2)
    now = get_now().strftime("%d.%m.%Y %H:%M")
    cur.execute("UPDATE stock SET qty=qty-? WHERE item='eggs_trays'", (tr,))
    cur.execute("INSERT INTO shop_debts (shop_name, boxes, trays, amount, created_at) VALUES (?,?,?,?,?)", (sn, bx, tr, tot, now))
    conn.commit(); await state.clear()
    txt = f"🧾 **ЧЕК МАГАЗИНУ «{sn}»**\n📦 {bx} кор. ({tr} лот.) | 💰 Долг: **{tot} сом.**"
    await msg.answer(txt, parse_mode="Markdown"); await bot.send_message(BOSS_ID, txt, parse_mode="Markdown")

@dp.callback_query(F.data == "w_debt")
async def wd1(call: types.CallbackQuery):
    cur.execute("SELECT id, shop_name, amount FROM shop_debts WHERE status='debt'")
    rows = cur.fetchall()
    if not rows: return await call.answer("Долгов нет!", show_alert=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=f"🏪 {r[1]} ({r[2]} с.)", callback_data=f"pd_{r[0]}")] for r in rows])
    await call.message.answer("Выберите магазин:", reply_markup=kb); await call.answer()

@dp.callback_query(F.data.startswith("pd_"))
async def wd2(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(did=int(call.data.split("_")[1])); await state.set_state(St.w_dv)
    await call.message.answer("🎥 Запишите **видео/кружочек** с представителем магазина, где он возвращает долг:"); await call.answer()

@dp.message(St.w_dv, F.video | F.video_note)
async def wd3(msg: types.Message, state: FSMContext):
    vid = msg.video.file_id if msg.video else msg.video_note.file_id
    did = (await state.get_data())["did"]
    cur.execute("SELECT shop_name, amount FROM shop_debts WHERE id=?", (did,))
    sn, amt = cur.fetchone(); now = get_now()
    cur.execute("UPDATE shop_debts SET status='paid', video_id=?, closed_by=?, closed_at=? WHERE id=?", (vid, msg.from_user.id, now.strftime("%d.%m.%Y %H:%M"), did))
    set_val("reserve_balance", round(float(get_set("reserve_balance","0")) + amt * (float(get_set("reserve_pct","30"))/100), 2))
    cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str) VALUES ('income',?,?,?,?)", (f"Долг магазина: {sn}", amt, now.strftime("%Y-%m"), now.strftime("%d.%m.%Y")))
    conn.commit(); await state.clear(); await msg.forward(BOSS_ID)
    await msg.answer(f"✅ Долг «{sn}» ({amt} сом.) закрыт!")

@dp.callback_query(F.data == "w_sup")
async def wsup1(call: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Мешки корма", callback_data="sp_full_bags"), InlineKeyboardButton(text="➕ Пустые лотки", callback_data="sp_empty_trays")],
        [InlineKeyboardButton(text="💡 Свет", callback_data="sp_light"), InlineKeyboardButton(text="💧 Вода", callback_data="sp_water"), InlineKeyboardButton(text="💊 Лекарства/Ремонт", callback_data="sp_repair")]
    ])
    await call.message.answer("Выберите расход:", reply_markup=kb); await call.answer()

@dp.callback_query(F.data.startswith("sp_"))
async def wsup2(call: types.CallbackQuery, state: FSMContext):
    st = call.data.replace("sp_", "")
    await state.update_data(spt=st)
    if st in ["full_bags", "empty_trays"]:
        await state.set_state(St.w_sq); await call.message.answer("Введите количество:")
    else:
        await state.update_data(sq=0); await state.set_state(St.w_scost); await call.message.answer("Введите сумму в сомони:")
    await call.answer()

@dp.message(St.w_sq)
async def wsup3(msg: types.Message, state: FSMContext):
    if not msg.text.isdigit(): return await msg.answer("Число:")
    await state.update_data(sq=int(msg.text)); await state.set_state(St.w_scost); await msg.answer("Сумма расхода в сомони:")

@dp.message(St.w_scost)
async def wsup4(msg: types.Message, state: FSMContext):
    try: c = float(msg.text.replace(",", "."))
    except ValueError: return await msg.answer("Сумма цифрами:")
    d = await state.get_data(); now = get_now()
    if d["sq"] > 0: cur.execute("UPDATE stock SET qty=qty+? WHERE item=?", (d["sq"], d["spt"]))
    set_val("reserve_balance", round(max(0, float(get_set("reserve_balance","0")) - c), 2))
    cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str) VALUES ('expense',?,?,?,?)", (f"Расход {d['spt']} ({d['sq']})", c, now.strftime("%Y-%m"), now.strftime("%d.%m.%Y")))
    conn.commit(); await state.clear(); await msg.answer(f"✅ Расход {c} сом. списан из Резерва!")

@dp.callback_query(F.data == "w_app")
async def wa1(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(St.w_app)
    await call.message.answer("📝 Перепишите заявление от руки, подпишите и отправьте фото сюда:"); await call.answer()

@dp.message(St.w_app, F.photo)
async def wa2(msg: types.Message, state: FSMContext):
    pid = msg.photo[-1].file_id; uid = msg.from_user.id
    cur.execute("UPDATE workers SET app_photo=?, status='pending' WHERE user_id=?", (pid, uid)); conn.commit(); await state.clear()
    await bot.send_photo(BOSS_ID, pid, caption=f"📝 Заявление от {msg.from_user.full_name} (`{uid}`)", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Принять", callback_data=f"hr_{uid}")]]), parse_mode="Markdown")
    await msg.answer("✅ Заявление отправлено Боссу!")

@dp.callback_query(F.data.startswith("hr_"))
async def hr_ok(call: types.CallbackQuery):
    uid = int(call.data.split("_")[1])
    cur.execute("UPDATE workers SET status='active' WHERE user_id=?", (uid,)); conn.commit()
    await bot.send_message(uid, "🎉 Вы приняты на работу!"); await call.answer("✅ Принят!")

async def show_p3(target):
    if get_set("panic_mode","0") == "1":
        txt = "👑 **ПУЛЬТ УПРАВЛЕНИЯ (Страница 3)**\n\n💰 Касса: **0 сом.** | Резерв: **0 сом.**\n🔐 Сейф: **0 сом.** | 🥚 Яйца: **0 лот.** | 🏪 Долги: **0 сом.**"
    else:
        cur.execute("SELECT SUM(amount) FROM finance WHERE type='income'"); inc = cur.fetchone()[0] or 0
        cur.execute("SELECT SUM(amount) FROM finance WHERE type='expense'"); exp = cur.fetchone()[0] or 0
        cash = round(inc - exp, 2); res = float(get_set("reserve_balance","0")); safe = float(get_set("dream_safe","0"))
        cur.execute("SELECT qty FROM stock WHERE item='eggs_trays'"); eggs = int(cur.fetchone()[0] or 0)
        cur.execute("SELECT SUM(amount) FROM shop_debts WHERE status='debt'"); debts = round(cur.fetchone()[0] or 0, 2)
        txt = f"👑 **ПУЛЬТ УПРАВЛЕНИЯ (Страница 3)**\n\n💰 Касса: **{cash} сом.** (Резерв: **{res} сом.**)\n💵 Чистая прибыль: **{round(max(0, cash-res), 2)} сом.**\n🔐 Сейф «На мечту»: **{safe} сом.**\n🥚 Склад: **{eggs} лот.** | 🏪 Долги магазинов: **{debts} сом.**"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 По месяцам", callback_data="p3_m"), InlineKeyboardButton(text="🔐 Сейф", callback_data="p3_sf")],
        [InlineKeyboardButton(text="💳 ЗП + % премии", callback_data="p3_sal"), InlineKeyboardButton(text="⚠️ Штрафы", callback_data="p3_fn")],
        [InlineKeyboardButton(text="🏪 Долги/Видео", callback_data="p3_db"), InlineKeyboardButton(text="✏️/🚮 Ошибки", callback_data="p3_ed")],
        [InlineKeyboardButton(text="⚙️ Настройки", callback_data="p3_st"), InlineKeyboardButton(text="🧹 Сброс с нуля", callback_data="p3_rs")]
    ])
    await target.answer(txt, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "p3_m")
async def p3m(call: types.CallbackQuery):
    cur.execute("SELECT DISTINCT month_str FROM finance ORDER BY month_str")
    ms = [r[0] for r in cur.fetchall()]
    if not ms: return await call.answer("Записей нет.", show_alert=True)
    out = ["📊 **БУХГАЛТЕРИЯ ПО МЕСЯЦАМ:**\n"]
    for i, m in enumerate(ms, 1):
        cur.execute("SELECT SUM(amount) FROM finance WHERE type='income' AND month_str=?", (m,)); inc = cur.fetchone()[0] or 0
        cur.execute("SELECT SUM(amount) FROM finance WHERE type='expense' AND month_str=?", (m,)); exp = cur.fetchone()[0] or 0
        out.append(f"📅 **{i}-й месяц ({m}):** +{inc} / -{exp} = **{round(inc-exp,2)} сом.**")
    await call.message.answer("\n".join(out), parse_mode="Markdown"); await call.answer()

@dp.callback_query(F.data == "p3_sf")
async def p3sf(call: types.CallbackQuery, state: FSMContext):
    await state.set_state(St.a_safe)
    await call.message.answer(f"🔐 В сейфе: **{get_set('dream_safe','0')} сом.** Введите сумму (+ пополнение / - снятие):", parse_mode="Markdown"); await call.answer()

@dp.callback_query(F.data == "p3_sal")
async def p3sal(call: types.CallbackQuery):
    cur.execute("SELECT user_id, name FROM workers WHERE status='active'")
    rows = cur.fetchall()
    if not rows: return await call.answer("Нет работников.", show_alert=True)
    await call.message.answer("Выберите работника:", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=r[1], callback_data=f"sw_{r[0]}")] for r in rows]))
    await call.answer()

@dp.callback_query(F.data.startswith("sw_"))
async def p3sal2(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(sw=int(call.data.split("_")[1])); await state.set_state(St.a_sb)
    await call.message.answer("💵 Введите оклад (например `2300`):", parse_mode="Markdown"); await call.answer()

@dp.callback_query(F.data == "p3_fn")
async def p3fn(call: types.CallbackQuery):
    cur.execute("SELECT id, amount FROM fines WHERE status='pending'")
    rows = [[InlineKeyboardButton(text="➕ Выписать штраф", callback_data="fn_add")]]
    for r in cur.fetchall():
        rows.append([InlineKeyboardButton(text=f"✅ Простить {r[1]}с.", callback_data=f"ff_forgive_{r[0]}"), InlineKeyboardButton(text=f"💸 Вычесть {r[1]}с.", callback_data=f"ff_deduct_{r[0]}")])
    await call.message.answer("⚠️ **ШТРАФЫ:**", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="Markdown"); await call.answer()

@dp.callback_query(F.data.startswith("ff_"))
async def p3ff(call: types.CallbackQuery):
    _, act, fid = call.data.split("_")
    cur.execute("UPDATE fines SET status=? WHERE id=?", ("forgiven" if act=="forgive" else "deducted", int(fid)))
    conn.commit(); await call.answer("Готово!", show_alert=True)

@dp.callback_query(F.data == "fn_add")
async def p3fna(call: types.CallbackQuery, state: FSMContext):
    cur.execute("SELECT user_id, name FROM workers WHERE status='active'")
    rows = cur.fetchall()
    if not rows: return await call.answer("Нет работников.", show_alert=True)
    await call.message.answer("Кому штраф?", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=r[1], callback_data=f"fw_{r[0]}")] for r in rows])); await call.answer()

@dp.callback_query(F.data.startswith("fw_"))
async def p3fw(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(fw=int(call.data.split("_")[1])); await state.set_state(St.a_fa)
    await call.message.answer("Сумма штрафа:"); await call.answer()

@dp.callback_query(F.data == "p3_db")
async def p3db(call: types.CallbackQuery):
    cur.execute("SELECT shop_name, amount, status, video_id FROM shop_debts ORDER BY id DESC LIMIT 8")
    rows = cur.fetchall()
    if not rows: return await call.answer("Записей пока нет.", show_alert=True)
    for r in rows:
        t = f"🏪 {r[0]} | {r[1]} сом. | {'🔴 ДОЛГ' if r[2]=='debt' else '✅ ОПЛАЧЕНО'}"
        if r[3]: await bot.send_video(call.from_user.id, r[3], caption=t)
        else: await call.message.answer(t)
    await call.answer()

@dp.callback_query(F.data == "p3_ed")
async def p3ed(call: types.CallbackQuery):
    cur.execute("SELECT id, category, amount FROM finance ORDER BY id DESC LIMIT 6")
    rows = cur.fetchall()
    if not rows: return await call.answer("Записей нет.", show_alert=True)
    kb = [[InlineKeyboardButton(text=f"✏️ {r[1][:15]} ({r[2]}с.)", callback_data=f"ef_{r[0]}"), InlineKeyboardButton(text="🚮", callback_data=f"df_{r[0]}")] for r in rows]
    await call.message.answer("Выберите запись:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb)); await call.answer()

@dp.callback_query(F.data.startswith("df_"))
async def p3df(call: types.CallbackQuery):
    cur.execute("DELETE FROM finance WHERE id=?", (int(call.data.split("_")[1]),)); conn.commit()
    await call.answer("🚮 Удалено!", show_alert=True)

@dp.callback_query(F.data.startswith("ef_"))
async def p3ef(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(ef=int(call.data.split("_")[1])); await state.set_state(St.a_ed)
    await call.message.answer("Новая сумма:"); await call.answer()

@dp.callback_query(F.data == "p3_st")
async def p3st(call: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💵 Цена 1 лот.", callback_data="st_price_1_tray"), InlineKeyboardButton(text="🎁 Цена 2 лот.", callback_data="st_price_2_trays")],
        [InlineKeyboardButton(text="🔑 Новый PIN-3", callback_data="st_pin_p3"), InlineKeyboardButton(text="🤫 Секрет. слово", callback_data="st_secret_word")],
        [InlineKeyboardButton(text="🆘 Доверенный ID", callback_data="st_trusted_id"), InlineKeyboardButton(text="👔 Управляющий ID", callback_data="st_mgr")]
    ])
    await call.message.answer("⚙️ **НАСТРОЙКИ:**", reply_markup=kb, parse_mode="Markdown"); await call.answer()

@dp.callback_query(F.data.startswith("st_"))
async def p3st2(call: types.CallbackQuery, state: FSMContext):
    await state.update_data(sk=call.data.replace("st_","")); await state.set_state(St.a_set)
    await call.message.answer("Введите новое значение:"); await call.answer()

@dp.callback_query(F.data == "p3_rs")
async def p3rs(call: types.CallbackQuery):
    await call.message.answer("Очистить все счета с нуля?", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚠️ ДА, ОЧИСТИТЬ ВСЁ", callback_data="rs_ok")]]))
    await call.answer()

@dp.callback_query(F.data == "rs_ok")
async def p3rs2(call: types.CallbackQuery):
    for t in ["finance","fines","orders","shop_debts","egg_batches","shifts"]: cur.execute(f"DELETE FROM {t}")
    cur.execute("UPDATE stock SET qty=0"); set_val("dream_safe","0"); set_val("reserve_balance","0"); conn.commit()
    await call.message.answer("✅ **Всё очищено в 0!**", parse_mode="Markdown"); await call.answer()

async def handle_fsm(msg: types.Message, state: FSMContext, st: str, txt: str):
    d = await state.get_data(); now = get_now()
    if st == St.a_sb.state:
        await state.update_data(sb=float(txt.replace(",","."))); await state.set_state(St.a_sp)
        await msg.answer("🎁 Введите % премии (например `3` или `0`):", parse_mode="Markdown")
    elif st == St.a_sp.state:
        pct = float(txt.replace(",",".")); wid = d["sw"]; base = d["sb"]; bon = round(base*(pct/100), 2)
        cur.execute("SELECT SUM(amount) FROM fines WHERE worker_id=? AND status='deducted'", (wid,))
        ded = cur.fetchone()[0] or 0; tot = round(max(0, base + bon - ded), 2)
        cur.execute("INSERT INTO finance (type, category, amount, month_str, date_str) VALUES ('expense',?,?,?,?)", (f"ЗП ID {wid} (+{pct}%)", tot, now.strftime("%Y-%m"), now.strftime("%d.%m.%Y")))
        conn.commit(); await state.clear()
        await msg.answer(f"✅ Оклад: {base} + Премия {pct}% ({bon}) - Штрафы ({ded}) = **{tot} сом.**", parse_mode="Markdown")
    elif st == St.a_fa.state:
        await state.update_data(fa=float(txt.replace(",","."))); await state.set_state(St.a_fr); await msg.answer("Причина штрафа:")
    elif st == St.a_fr.state:
        cur.execute("INSERT INTO fines (worker_id, amount, reason, date_str, month_str) VALUES (?,?,?,?,?)", (d["fw"], d["fa"], txt, now.strftime("%d.%m.%Y"), now.strftime("%Y-%m")))
        conn.commit(); await state.clear(); await msg.answer("⚠️ Штраф записан!")
    elif st == St.a_safe.state:
        ns = round(max(0, float(get_set("dream_safe","0")) + float(txt.replace(",","."))), 2)
        set_val("dream_safe", ns); await state.clear(); await msg.answer(f"🔐 Сейф: **{ns} сом.**", parse_mode="Markdown")
    elif st == St.a_ed.state:
        cur.execute("UPDATE finance SET amount=? WHERE id=?", (float(txt.replace(",",".")), d["ef"]))
        conn.commit(); await state.clear(); await msg.answer("✅ Исправлено!")
    elif st == St.a_set.state:
        k = d["sk"]
        if k == "mgr" and txt.isdigit(): cur.execute("INSERT OR IGNORE INTO admins VALUES (?, 'Управляющий')", (int(txt),)); conn.commit()
        else: set_val(k, txt)
        await state.clear(); await msg.answer("✅ Сохранено!")

async def bg_loop():
    lm = -1
    while True:
        try:
            now = get_now()
            if now.minute != lm:
                lm = now.minute
                if now.hour == 7 and now.minute == 40:
                    cur.execute("SELECT user_id FROM workers WHERE status='active'")
                    for (w,) in cur.fetchall():
                        try: await bot.send_message(w, "⏰ Через 20 минут начало смены (08:00)!")
                        except Exception: pass
                if now.hour == 21 and now.minute == 0 and get_set("panic_mode","0") == "0":
                    cur.execute("SELECT SUM(amount) FROM finance WHERE type='income' AND date_str=?", (now.strftime("%d.%m.%Y"),)); inc = cur.fetchone()[0] or 0
                    cur.execute("SELECT SUM(amount) FROM finance WHERE type='expense' AND date_str=?", (now.strftime("%d.%m.%Y"),)); exp = cur.fetchone()[0] or 0
                    await bot.send_message(BOSS_ID, f"🌙 **Отчет {now.strftime('%d.%m.%Y')}:** Доход +{inc} | Расход -{exp}", parse_mode="Markdown")
        except Exception: pass
        await asyncio.sleep(20)

async def main():
    asyncio.create_task(bg_loop())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
