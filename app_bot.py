import asyncio
import logging
import os
import sqlite3
from datetime import datetime
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, WebAppInfo, MenuButtonWebApp
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x}
SHOP_NAME = os.getenv("SHOP_NAME", "Velto.Shop")
HUMO_CARD = os.getenv("HUMO_CARD", "Укажите номер HUMO")
UZCARD_CARD = os.getenv("UZCARD_CARD", "Укажите номер Uzcard")
PAYMENT_HOLDER = os.getenv("PAYMENT_HOLDER", "Укажите имя получателя")
DB_PATH = os.getenv("DB_PATH", "velto_shop.db")

if not TOKEN:
    raise RuntimeError("Укажите BOT_TOKEN в файле .env")

logging.basicConfig(level=logging.INFO)
bot = Bot(TOKEN)
dp = Dispatcher()

LANG = {
    "ru": {
        "welcome": f"Добро пожаловать в <b>{SHOP_NAME}</b>!\nВыберите действие:",
        "catalog": "🛍 Каталог", "cart": "🛒 Корзина", "orders": "📦 Мои заказы",
        "language": "🌐 Язык", "support": "💬 Поддержка",
        "empty": "Пока товаров нет. Загляните позже.",
        "choose_size": "Выберите размер:", "added": "Добавлено в корзину ✅",
        "cart_empty": "Корзина пуста.", "checkout": "Оформить заказ",
        "clear": "Очистить корзину", "name": "Напишите ваше имя:",
        "phone": "Отправьте номер телефона кнопкой ниже или напишите его:",
        "address": "Напишите адрес доставки:",
        "payment": "Переведите оплату на одну из карт и отправьте сюда фото/скриншот чека. Заказ подтвердится после проверки администратором.",
        "receipt": "📸 Отправьте фото чека (или напишите «позже»):",
        "order_done": "Заказ принят! Номер: #{id}. Мы свяжемся с вами после проверки оплаты.",
        "my_orders": "Ваши заказы:", "no_orders": "У вас пока нет заказов.",
        "support_text": "Напишите администратору магазина.",
        "choose_lang": "Выберите язык:", "lang_saved": "Язык изменён.",
        "cancel": "Отменить", "cancelled": "Действие отменено.",
        "admin_only": "Эта команда доступна только администратору.",
        "admin": "⚙️ Админ-панель", "add": "➕ Добавить товар",
        "orders_admin": "📋 Последние заказы", "products_admin": "📦 Товары",
        "admin_help": "Команды администратора:\n/addproduct — добавить товар\n/orders — последние заказы\n/products — список товаров\n/del ID — удалить товар",
        "add_format": "Отправьте товар одной строкой:\nНазвание RU | Название UZ | Цена в сумах | Размеры через запятую | Остаток | Фото file_id (или -)\nПример: Худи | Xudi | 150000 | S,M,L,XL | 8 | -",
        "product_added": "Товар добавлен. ID: {id}",
        "bad_format": "Не удалось прочитать данные. Проверьте формат и попробуйте снова.",
        "deleted": "Товар удалён (если такой ID существовал).",
        "no_products": "Товаров пока нет.",
        "admin_orders_empty": "Заказов пока нет.",
        "status": "Статус: {status}",
        "new_order_admin": "🛎 <b>Новый заказ #{id}</b>\nПокупатель: {name}\nТелефон: {phone}\nАдрес: {address}\nСумма: {total} сум\nОплата: перевод на карту",
        "receipt_received": "Чек получен. Заказ ожидает проверки.",
        "status_pending": "Ожидает проверки оплаты",
        "status_paid": "Оплата подтверждена",
        "status_sent": "Отправлен",
        "status_cancelled": "Отменён",
        "admin_status": "Обновить статус",
        "unknown": "Не понял запрос. Используйте кнопки меню.",
    },
    "uz": {
        "welcome": f"<b>{SHOP_NAME}</b> do‘koniga xush kelibsiz!\nKerakli bo‘limni tanlang:",
        "catalog": "🛍 Katalog", "cart": "🛒 Savatcha", "orders": "📦 Buyurtmalarim",
        "language": "🌐 Til", "support": "💬 Yordam",
        "empty": "Hozircha mahsulotlar yo‘q. Keyinroq qayting.",
        "choose_size": "O‘lchamni tanlang:", "added": "Savatchaga qo‘shildi ✅",
        "cart_empty": "Savatcha bo‘sh.", "checkout": "Buyurtma berish",
        "clear": "Savatchani tozalash", "name": "Ismingizni yozing:",
        "phone": "Telefon raqamingizni tugma orqali yuboring yoki yozing:",
        "address": "Yetkazib berish manzilini yozing:",
        "payment": "To‘lovni kartalardan biriga o‘tkazing va chek rasmini yuboring. Buyurtma administrator tekshirgach tasdiqlanadi.",
        "receipt": "📸 To‘lov chekini yuboring (yoki «keyinroq» deb yozing):",
        "order_done": "Buyurtma qabul qilindi! Raqam: #{id}. To‘lov tekshirilgach siz bilan bog‘lanamiz.",
        "my_orders": "Buyurtmalaringiz:", "no_orders": "Hozircha buyurtmalaringiz yo‘q.",
        "support_text": "Do‘kon administratoriga yozing.",
        "choose_lang": "Tilni tanlang:", "lang_saved": "Til o‘zgartirildi.",
        "cancel": "Bekor qilish", "cancelled": "Amal bekor qilindi.",
        "admin_only": "Bu buyruq faqat administrator uchun.",
        "admin": "⚙️ Admin panel", "add": "➕ Mahsulot qo‘shish",
        "orders_admin": "📋 Oxirgi buyurtmalar", "products_admin": "📦 Mahsulotlar",
        "admin_help": "Admin buyruqlari:\n/addproduct — mahsulot qo‘shish\n/orders — buyurtmalar\n/products — mahsulotlar\n/del ID — mahsulotni o‘chirish",
        "add_format": "Mahsulotni bitta qatorda yuboring:\nRU nomi | UZ nomi | Narxi so‘mda | O‘lchamlar vergul bilan | Qoldiq | Foto file_id (yoki -)\nMisol: Hoodie | Xudi | 150000 | S,M,L,XL | 8 | -",
        "product_added": "Mahsulot qo‘shildi. ID: {id}",
        "bad_format": "Ma’lumotlarni o‘qib bo‘lmadi. Formatni tekshiring.",
        "deleted": "Mahsulot o‘chirildi (agar ID mavjud bo‘lsa).",
        "no_products": "Hozircha mahsulotlar yo‘q.",
        "admin_orders_empty": "Hozircha buyurtmalar yo‘q.",
        "status": "Holati: {status}",
        "new_order_admin": "🛎 <b>Yangi buyurtma #{id}</b>\nXaridor: {name}\nTelefon: {phone}\nManzil: {address}\nJami: {total} so‘m\nTo‘lov: karta orqali",
        "receipt_received": "Chek qabul qilindi. Buyurtma tekshiruvni kutmoqda.",
        "status_pending": "To‘lov tekshirilmoqda",
        "status_paid": "To‘lov tasdiqlandi",
        "status_sent": "Jo‘natildi",
        "status_cancelled": "Bekor qilindi",
        "admin_status": "Holatni o‘zgartirish",
        "unknown": "So‘rov tushunarsiz. Menyu tugmalaridan foydalaning.",
    }
}

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY, lang TEXT NOT NULL DEFAULT 'ru')""")
        c.execute("""CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name_ru TEXT, name_uz TEXT,
            price INTEGER, sizes TEXT, stock INTEGER, photo_id TEXT, active INTEGER DEFAULT 1)""")
        c.execute("""CREATE TABLE IF NOT EXISTS cart(
            user_id INTEGER, product_id INTEGER, size TEXT, qty INTEGER,
            PRIMARY KEY(user_id, product_id, size))""")
        c.execute("""CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, customer_name TEXT,
            phone TEXT, address TEXT, total INTEGER, items TEXT, status TEXT,
            receipt_id TEXT, created_at TEXT)""")

def get_lang(uid):
    with db() as c:
        r = c.execute("SELECT lang FROM users WHERE user_id=?", (uid,)).fetchone()
        if not r:
            c.execute("INSERT OR IGNORE INTO users(user_id,lang) VALUES(?, 'ru')", (uid,))
            return "ru"
        return r["lang"]

def tr(uid, key, **kwargs):
    return LANG[get_lang(uid)].get(key, key).format(**kwargs)

def main_menu(uid):
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text=tr(uid,"catalog")), KeyboardButton(text=tr(uid,"cart"))],
        [KeyboardButton(text=tr(uid,"orders")), KeyboardButton(text=tr(uid,"language"))],
        [KeyboardButton(text=tr(uid,"support"))],
    ], resize_keyboard=True)

def is_admin(uid):
    return uid in ADMIN_IDS

class Checkout(StatesGroup):
    name = State()
    phone = State()
    address = State()
    receipt = State()

class AddProduct(StatesGroup):
    photo = State()
    name_ru = State()
    name_uz = State()
    price = State()
    sizes = State()
    stock = State()

def money(n):
    return f"{n:,}".replace(",", " ")

@dp.message(CommandStart())
async def start(m: Message):
    get_lang(m.from_user.id)
    url=os.getenv("WEBAPP_URL", "").strip()
    if url.startswith("https://"):
        kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🛍 Открыть магазин / Do‘konni ochish", web_app=WebAppInfo(url=url))]])
        await m.answer(tr(m.from_user.id,"welcome"), reply_markup=kb, parse_mode="HTML")
    else:
        await m.answer(tr(m.from_user.id,"welcome"), reply_markup=main_menu(m.from_user.id), parse_mode="HTML")

@dp.message(Command("reply"))
async def admin_reply(m: Message):
    if not is_admin(m.from_user.id):
        return await m.answer(tr(m.from_user.id,"admin_only"))
    parts=(m.text or "").split(maxsplit=2)
    if len(parts)<3 or not parts[1].isdigit():
        return await m.answer("Формат: /reply TELEGRAM_USER_ID текст ответа")
    try:
        await bot.send_message(int(parts[1]), "💬 Ответ поддержки Velto.Shop\n\n"+parts[2])
        await m.answer("Ответ отправлен.")
    except Exception as e:
        await m.answer(f"Не удалось отправить: {e}")

@dp.message(Command("admin"))
async def admin_panel(m: Message):
    if not is_admin(m.from_user.id):
        return await m.answer(tr(m.from_user.id,"admin_only"))
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=tr(m.from_user.id,"add"), callback_data="admin_add")],
        [InlineKeyboardButton(text=tr(m.from_user.id,"orders_admin"), callback_data="admin_orders")],
        [InlineKeyboardButton(text=tr(m.from_user.id,"products_admin"), callback_data="admin_products")],
    ])
    await m.answer(tr(m.from_user.id,"admin_help"), reply_markup=kb)

async def begin_add_product(target, state: FSMContext):
    await state.clear()
    await state.set_state(AddProduct.photo)
    await target.answer("📸 Отправьте фотографию товара.\n\nЧтобы отменить добавление, отправьте /cancel.")

@dp.callback_query(F.data == "admin_add")
async def admin_add(c: CallbackQuery, state: FSMContext):
    if not is_admin(c.from_user.id): return await c.answer("No access", show_alert=True)
    await begin_add_product(c.message, state)
    await c.answer()

@dp.message(Command("cancel"))
async def cancel_action(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Добавление товара / действие отменено.", reply_markup=main_menu(m.from_user.id))

@dp.message(Command("addproduct"))
async def addproduct_cmd(m: Message, state: FSMContext):
    if not is_admin(m.from_user.id): return await m.answer(tr(m.from_user.id,"admin_only"))
    await begin_add_product(m, state)

@dp.message(AddProduct.photo, F.photo)
async def add_product_photo(m: Message, state: FSMContext):
    if not is_admin(m.from_user.id): return
    await state.update_data(photo_id=m.photo[-1].file_id)
    await state.set_state(AddProduct.name_ru)
    await m.answer("✅ Фото получено!\n\nВведите название товара на русском:")

@dp.message(AddProduct.photo)
async def add_product_photo_invalid(m: Message):
    if is_admin(m.from_user.id):
        await m.answer("Пожалуйста, отправьте именно фотографию (не файл и не текст). Для отмены: /cancel")

@dp.message(AddProduct.name_ru)
async def add_product_name_ru(m: Message, state: FSMContext):
    if not is_admin(m.from_user.id): return
    value=(m.text or "").strip()
    if not value: return await m.answer("Введите название текстом:")
    await state.update_data(name_ru=value)
    await state.set_state(AddProduct.name_uz)
    await m.answer("Введите название товара на узбекском:")

@dp.message(AddProduct.name_uz)
async def add_product_name_uz(m: Message, state: FSMContext):
    if not is_admin(m.from_user.id): return
    value=(m.text or "").strip()
    if not value: return await m.answer("Введите название текстом:")
    await state.update_data(name_uz=value)
    await state.set_state(AddProduct.price)
    await m.answer("Введите цену в сумах только цифрами. Например: 169990")

@dp.message(AddProduct.price)
async def add_product_price(m: Message, state: FSMContext):
    if not is_admin(m.from_user.id): return
    try:
        price=int((m.text or "").replace(" ", "").replace(",", ""))
        if price <= 0: raise ValueError()
    except ValueError:
        return await m.answer("Цена должна быть положительным числом. Например: 169990")
    await state.update_data(price=price)
    await state.set_state(AddProduct.sizes)
    await m.answer("Введите размеры через запятую. Например: S,M,L,XL,2XL")

@dp.message(AddProduct.sizes)
async def add_product_sizes(m: Message, state: FSMContext):
    if not is_admin(m.from_user.id): return
    sizes=",".join(x.strip().upper() for x in (m.text or "").split(",") if x.strip())
    if not sizes: return await m.answer("Введите хотя бы один размер, например: S,M,L,XL")
    await state.update_data(sizes=sizes)
    await state.set_state(AddProduct.stock)
    await m.answer("Сколько единиц товара есть в наличии? Введите число:")

@dp.message(AddProduct.stock)
async def add_product_stock(m: Message, state: FSMContext):
    if not is_admin(m.from_user.id): return
    try:
        stock=int((m.text or "").strip())
        if stock < 0: raise ValueError()
    except ValueError:
        return await m.answer("Остаток должен быть целым числом, например: 9")
    await state.update_data(stock=stock)
    data=await state.get_data()
    with db() as c:
        cur=c.execute("INSERT INTO products(name_ru,name_uz,price,sizes,stock,photo_id) VALUES(?,?,?,?,?,?)",
            (data["name_ru"],data["name_uz"],data["price"],data["sizes"],stock,data["photo_id"]))
        pid=cur.lastrowid
    await state.clear()
    await m.answer(f"✅ Товар успешно добавлен! ID: {pid}\n📦 {data['name_ru']}\n💰 {money(data['price'])} сум\n📏 {data['sizes']}\nОстаток: {stock}", reply_markup=main_menu(m.from_user.id))

@dp.message(Command("del"))
async def delete_product(m: Message):
    if not is_admin(m.from_user.id): return await m.answer(tr(m.from_user.id,"admin_only"))
    try:
        pid = int(m.text.split(maxsplit=1)[1])
        with db() as c: c.execute("UPDATE products SET active=0 WHERE id=?", (pid,))
        await m.answer(tr(m.from_user.id,"deleted"))
    except Exception:
        await m.answer("Использование: /del ID")

@dp.message(Command("products"))
async def products_admin(m: Message):
    if not is_admin(m.from_user.id): return await m.answer(tr(m.from_user.id,"admin_only"))
    with db() as c: rows = c.execute("SELECT * FROM products WHERE active=1 ORDER BY id DESC").fetchall()
    if not rows: return await m.answer(tr(m.from_user.id,"no_products"))
    for p in rows:
        await m.answer(f"#{p['id']} {p['name_ru']} / {p['name_uz']} — {money(p['price'])} сум; остаток: {p['stock']}")

@dp.callback_query(F.data == "admin_products")
async def admin_products_cb(c: CallbackQuery):
    if not is_admin(c.from_user.id): return await c.answer("No access", show_alert=True)
    with db() as con: rows = con.execute("SELECT * FROM products WHERE active=1 ORDER BY id DESC").fetchall()
    if not rows: await c.message.answer(tr(c.from_user.id,"no_products"))
    else:
        for p in rows:
            await c.message.answer(f"#{p['id']} {p['name_ru']} / {p['name_uz']} — {money(p['price'])} сум; stock: {p['stock']}")
    await c.answer()

@dp.callback_query(F.data == "admin_orders")
async def admin_orders_cb(c: CallbackQuery):
    if not is_admin(c.from_user.id): return await c.answer("No access", show_alert=True)
    with db() as con: rows = con.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 15").fetchall()
    if not rows: await c.message.answer(tr(c.from_user.id,"admin_orders_empty"))
    for o in rows:
        kb = InlineKeyboardBuilder()
        for status, label in [("paid","✅ Оплачено"),("sent","🚚 Отправлен"),("cancelled","❌ Отменён")]:
            kb.button(text=label, callback_data=f"status:{o['id']}:{status}")
        kb.adjust(1)
        await c.message.answer(
            f"#{o['id']} | {escape(o['customer_name'])} | {money(o['total'])} сум\n"
            f"{escape(o['phone'])}\n{escape(o['address'])}\nСтатус: {o['status']}",
            reply_markup=kb.as_markup()
        )
    await c.answer()

@dp.callback_query(F.data.startswith("status:"))
async def change_status(c: CallbackQuery):
    if not is_admin(c.from_user.id): return await c.answer("No access", show_alert=True)
    _, oid, status = c.data.split(":")
    with db() as con:
        order = con.execute("SELECT user_id FROM orders WHERE id=?", (int(oid),)).fetchone()
        con.execute("UPDATE orders SET status=? WHERE id=?", (status,int(oid)))
    if order:
        lang = get_lang(order["user_id"])
        status_key = {"paid":"status_paid","sent":"status_sent","cancelled":"status_cancelled"}[status]
        await bot.send_message(order["user_id"], tr(order["user_id"],"status",status=tr(order["user_id"],status_key)))
    await c.message.edit_reply_markup(reply_markup=None)
    await c.answer("Updated")

@dp.message(Command("orders"))
async def orders_admin_cmd(m: Message):
    if not is_admin(m.from_user.id): return await m.answer(tr(m.from_user.id,"admin_only"))
    with db() as con: rows = con.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 15").fetchall()
    if not rows: return await m.answer(tr(m.from_user.id,"admin_orders_empty"))
    for o in rows:
        await m.answer(f"#{o['id']} {o['customer_name']} — {money(o['total'])} сум — {o['status']}")

async def show_catalog(m: Message):
    uid=m.from_user.id
    with db() as con: rows=con.execute("SELECT * FROM products WHERE active=1 AND stock>0 ORDER BY id DESC").fetchall()
    if not rows: return await m.answer(tr(uid,"empty"))
    for p in rows:
        name=p["name_ru"] if get_lang(uid)=="ru" else p["name_uz"]
        kb=InlineKeyboardBuilder()
        for size in p["sizes"].split(","):
            size=size.strip()
            if size: kb.button(text=size,callback_data=f"add:{p['id']}:{size}")
        kb.adjust(4)
        caption=f"<b>{escape(name)}</b>\n{money(p['price'])} сум\nОстаток: {p['stock']}\n{tr(uid,'choose_size')}"
        if p["photo_id"]:
            await m.answer_photo(p["photo_id"],caption=caption,reply_markup=kb.as_markup(),parse_mode="HTML")
        else:
            await m.answer(caption,reply_markup=kb.as_markup(),parse_mode="HTML")

@dp.callback_query(F.data.startswith("add:"))
async def add_to_cart(c: CallbackQuery):
    _,pid,size=c.data.split(":",2); uid=c.from_user.id
    with db() as con:
        p=con.execute("SELECT stock FROM products WHERE id=? AND active=1",(int(pid),)).fetchone()
        if not p or p["stock"]<1: return await c.answer("Нет в наличии",show_alert=True)
        con.execute("""INSERT INTO cart(user_id,product_id,size,qty) VALUES(?,?,?,1)
          ON CONFLICT(user_id,product_id,size) DO UPDATE SET qty=qty+1""",(uid,int(pid),size))
    await c.answer(tr(uid,"added"),show_alert=True)

async def cart_text(uid):
    with db() as con:
        rows=con.execute("""SELECT cart.product_id,cart.size,cart.qty,products.name_ru,products.name_uz,products.price
        FROM cart JOIN products ON products.id=cart.product_id WHERE cart.user_id=?""",(uid,)).fetchall()
    if not rows: return None,0
    lines=[]; total=0
    for r in rows:
        name=r["name_ru"] if get_lang(uid)=="ru" else r["name_uz"]
        sub=r["price"]*r["qty"]; total+=sub
        lines.append(f"• {escape(name)} / {r['size']} × {r['qty']} — {money(sub)} сум")
    return "\n".join(lines)+f"\n\n<b>Итого: {money(total)} сум</b>",total

async def show_cart(m: Message):
    uid=m.from_user.id; txt,total=await cart_text(uid)
    if not txt: return await m.answer(tr(uid,"cart_empty"))
    kb=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=tr(uid,"checkout"),callback_data="checkout")],
        [InlineKeyboardButton(text=tr(uid,"clear"),callback_data="clear_cart")]
    ])
    await m.answer(txt,reply_markup=kb,parse_mode="HTML")

@dp.callback_query(F.data=="clear_cart")
async def clear_cart(c: CallbackQuery):
    with db() as con: con.execute("DELETE FROM cart WHERE user_id=?",(c.from_user.id,))
    await c.message.answer(tr(c.from_user.id,"cart_empty"))
    await c.answer()

@dp.callback_query(F.data=="checkout")
async def checkout(c: CallbackQuery,state: FSMContext):
    txt,total=await cart_text(c.from_user.id)
    if not txt: return await c.answer(tr(c.from_user.id,"cart_empty"),show_alert=True)
    await state.set_state(Checkout.name)
    await c.message.answer(tr(c.from_user.id,"name"),reply_markup=ReplyKeyboardRemove())
    await c.answer()

@dp.message(Checkout.name)
async def checkout_name(m: Message,state: FSMContext):
    await state.update_data(customer_name=m.text.strip())
    await state.set_state(Checkout.phone)
    kb=ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="📱 Отправить контакт",request_contact=True)]],resize_keyboard=True)
    await m.answer(tr(m.from_user.id,"phone"),reply_markup=kb)

@dp.message(Checkout.phone)
async def checkout_phone(m: Message,state: FSMContext):
    phone=m.contact.phone_number if m.contact else m.text.strip()
    await state.update_data(phone=phone)
    await state.set_state(Checkout.address)
    await m.answer(tr(m.from_user.id,"address"),reply_markup=ReplyKeyboardRemove())

@dp.message(Checkout.address)
async def checkout_address(m: Message,state: FSMContext):
    await state.update_data(address=m.text.strip())
    uid=m.from_user.id
    txt,total=await cart_text(uid)
    if not txt:
        await state.clear(); return await m.answer(tr(uid,"cart_empty"),reply_markup=main_menu(uid))
    data=await state.get_data()
    with db() as con:
        rows=con.execute("""SELECT cart.product_id,cart.size,cart.qty,products.name_ru,products.price
        FROM cart JOIN products ON products.id=cart.product_id WHERE cart.user_id=?""",(uid,)).fetchall()
        for r in rows:
            if r["qty"] > 0:
                con.execute("UPDATE products SET stock=MAX(0,stock-?) WHERE id=?",(r["qty"],r["product_id"]))
        cur=con.execute("""INSERT INTO orders(user_id,customer_name,phone,address,total,items,status,created_at)
        VALUES(?,?,?,?,?,?,?,?)""",(uid,data["customer_name"],data["phone"],data["address"],total,txt,"pending",datetime.utcnow().isoformat()))
        oid=cur.lastrowid
        con.execute("DELETE FROM cart WHERE user_id=?",(uid,))
    await state.update_data(order_id=oid,total=total)
    await state.set_state(Checkout.receipt)
    cards=f"💳 HUMO: <code>{escape(HUMO_CARD)}</code>\n💳 Uzcard: <code>{escape(UZCARD_CARD)}</code>\nПолучатель: {escape(PAYMENT_HOLDER)}"
    await m.answer(cards+"\n\n"+tr(uid,"payment")+"\n\n"+tr(uid,"receipt"),parse_mode="HTML")
    for aid in ADMIN_IDS:
        try:
            await bot.send_message(aid,tr(uid,"new_order_admin",id=oid,name=escape(data["customer_name"]),phone=escape(data["phone"]),address=escape(data["address"]),total=money(total)),parse_mode="HTML")
        except Exception: pass

@dp.message(Checkout.receipt)
async def receive_receipt(m: Message,state: FSMContext):
    uid=m.from_user.id; data=await state.get_data(); oid=data["order_id"]
    receipt=m.photo[-1].file_id if m.photo else None
    with db() as con: con.execute("UPDATE orders SET receipt_id=? WHERE id=?",(receipt,oid))
    if receipt:
        for aid in ADMIN_IDS:
            try: await bot.send_photo(aid,receipt,caption=f"Чек по заказу #{oid} от пользователя {uid}")
            except Exception: pass
    await m.answer(tr(uid,"order_done",id=oid),reply_markup=main_menu(uid))
    await state.clear()

@dp.message()
async def text_router(m: Message):
    uid=m.from_user.id; t=m.text or ""
    if t in (tr(uid,"catalog"),"🛍 Каталог","🛍 Katalog"): return await show_catalog(m)
    if t in (tr(uid,"cart"),"🛒 Корзина","🛒 Savatcha"): return await show_cart(m)
    if t in (tr(uid,"orders"),"📦 Мои заказы","📦 Buyurtmalarim"):
        with db() as con: rows=con.execute("SELECT id,total,status,created_at FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 10",(uid,)).fetchall()
        if not rows: return await m.answer(tr(uid,"no_orders"))
        return await m.answer(tr(uid,"my_orders")+"\n"+"\n".join(f"#{r['id']} — {money(r['total'])} сум — {r['status']}" for r in rows))
    if t in (tr(uid,"language"),"🌐 Язык","🌐 Til"):
        kb=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🇷🇺 Русский",callback_data="lang:ru"),InlineKeyboardButton(text="🇺🇿 O‘zbekcha",callback_data="lang:uz")]])
        return await m.answer(tr(uid,"choose_lang"),reply_markup=kb)
    if t in (tr(uid,"support"),"💬 Поддержка","💬 Yordam"):
        return await m.answer(tr(uid,"support_text"))
    await m.answer(tr(uid,"unknown"),reply_markup=main_menu(uid))

@dp.callback_query(F.data.startswith("lang:"))
async def set_language(c: CallbackQuery):
    lang=c.data.split(":")[1]
    with db() as con: con.execute("INSERT INTO users(user_id,lang) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET lang=excluded.lang",(c.from_user.id,lang))
    await c.message.answer(tr(c.from_user.id,"lang_saved"),reply_markup=main_menu(c.from_user.id))
    await c.answer()

async def main():
    init_db()
    from miniapp import start_web_server
    runner = await start_web_server()
    url=os.getenv("WEBAPP_URL", "").strip()
    if url.startswith("https://"):
        try:
            await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Velto.Shop", web_app=WebAppInfo(url=url)))
        except Exception as e: logging.warning("Menu button setup failed: %s", e)
    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()

if __name__ == "__main__":
    asyncio.run(main())
