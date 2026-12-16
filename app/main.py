import os
import uuid
import json
import math
import secrets 
import urllib.request
import urllib.parse
from datetime import datetime

from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import (
    FastAPI, Depends, HTTPException, Header,
    UploadFile, File
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, FileResponse

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db import Base, engine, get_db
from app.models import Product, Order, CargoParcel, Setting, PromoCode
from app.schemas import (
    OrderCreate,
    ProductCreate,
    StatusUpdate,
    PromoCodeCreate,
    PaymentStatusUpdate,
    DeliveryWeightUpdate
)
from app.security import get_user, require_admin
from app.config import (
    CARGO_AIR_PER_100G,
    CARGO_AUTO_PER_100G,
    BOT_TOKEN,
    WEBAPP_URL
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)

    from sqlalchemy import inspect, text

    inspector = inspect(engine)

    columns = {
        column["name"]
        for column in inspector.get_columns("orders")
    }

    migrations = {
        "delivery_method": "VARCHAR(20) NOT NULL DEFAULT 'air'",
        "delivery_cost": "INTEGER NOT NULL DEFAULT 0",
        "promo_code": "VARCHAR(80) NOT NULL DEFAULT ''",
        "discount": "INTEGER NOT NULL DEFAULT 0",
        "comment": "TEXT NOT NULL DEFAULT ''",
        "delivery_weight": "INTEGER NOT NULL DEFAULT 0",
        "delivery_payment_status": "VARCHAR(40) NOT NULL DEFAULT 'Ожидает расчёта'",
        "delivery_payment_proof": "TEXT NOT NULL DEFAULT ''"
    }

    with engine.begin() as connection:
        for name, definition in migrations.items():
            if name not in columns:
                connection.execute(
                    text(
                        f"ALTER TABLE orders ADD COLUMN {name} {definition}"
                    )
                )

        product_columns = {
            column["name"]
            for column in inspector.get_columns("products")
        }

        if "colors" not in product_columns:
            connection.execute(
                text(
                    "ALTER TABLE products ADD COLUMN colors TEXT NOT NULL DEFAULT ''"
                )
            )

        if "image_urls" not in product_columns:
            connection.execute(
                text(
                    "ALTER TABLE products ADD COLUMN image_urls TEXT NOT NULL DEFAULT '[]'"
                )
            )
    
        if "color_images" not in product_columns:
            connection.execute(
                text(
                    "ALTER TABLE products ADD COLUMN color_images TEXT NOT NULL DEFAULT '{}'"
                )
            )
    
    yield


app = FastAPI(title="Velto.Shop API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def product_out(p):
    try:
        images = json.loads(p.image_urls or "[]")
        if not isinstance(images, list):
            images = []
    except (TypeError, ValueError):
        images = []

    try:
        color_images = json.loads(p.color_images or "{}")
        if not isinstance(color_images, dict):
            color_images = {}
    except (TypeError, ValueError):
        color_images = {}
        
    # Совместимость со старыми товарами
    if not images and p.image_url:
        images = [p.image_url]

    return {
        "id": p.id,
        "title": p.title,
        "description": p.description,
        "category": p.category,
        "price": p.price,
        "image_url": p.image_url,
        "image_urls": images,
        "color_images": color_images,
        "sizes": p.sizes,
        "colors": p.colors,
        "stock": p.stock
    }

@app.get("/api/health")
def health():
    return {"ok":True,"service":"Velto.Shop"}

@app.get("/api/products")
def products(category: str = "", q: str = "", db: Session = Depends(get_db)):
    query = db.query(Product)
    if category: query = query.filter(Product.category == category)
    if q: query = query.filter(Product.title.ilike(f"%{q}%"))
    return [product_out(p) for p in query.order_by(Product.created_at.desc()).all()]

@app.get("/api/categories")
def categories(db: Session = Depends(get_db)):
    return [x[0] for x in db.query(Product.category).filter(Product.active == True).distinct().all()]


@app.post("/api/promo/validate")
def validate_promo(
    payload: dict,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    code = str(payload.get("code", "")).strip().upper()

    if not code:
        raise HTTPException(400, "Введите промокод")

    promo = db.query(PromoCode).filter(
        func.upper(PromoCode.code) == code
    ).first()

    if promo is None:
        raise HTTPException(400, "Такого промокода нет")

    if not promo.active:
        raise HTTPException(400, "Промокод отключён")

    if promo.max_uses and promo.max_uses > 0:
        if promo.used_count >= promo.max_uses:
            raise HTTPException(400, "Лимит промокода исчерпан")

    if promo.expires_at:
        now = datetime.now()

        if promo.expires_at.tzinfo:
            now = datetime.now(promo.expires_at.tzinfo)

        if promo.expires_at <= now:
            raise HTTPException(
                400, "Срок действия промокода истёк"
            )

    return {
        "valid": True,
        "code": promo.code,
        "discount_type": promo.discount_type,
        "discount_value": float(promo.discount_value)
    }



@app.post("/api/orders")
def create_order(
    payload: OrderCreate,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    if not payload.items:
        raise HTTPException(400, "Корзина пуста")

    lines = []
    subtotal = 0

    for item in payload.items:
        p = db.get(Product, item.product_id)

        if not p or not p.active:
            raise HTTPException(404, "Товар не найден")

        if p.stock < item.quantity:
            raise HTTPException(
                409,
                f"Недостаточно остатка: {p.title}"
            )

        line_total = p.price * item.quantity
        subtotal += line_total

        lines.append({
            "product_id": p.id,
            "title": p.title,
            "price": p.price,
            "quantity": item.quantity,
            "size": item.size,
            "color": item.color
        })

        p.stock -= item.quantity

    discount = 0
    promo_code = payload.promo_code.strip().upper()

    if promo_code:
        promo = db.query(PromoCode).filter(
            func.upper(PromoCode.code) == promo_code
        ).with_for_update().first()

        if not promo or not promo.active:
            raise HTTPException(400, "Промокод недействителен")

        if promo.max_uses > 0 and promo.used_count >= promo.max_uses:
            raise HTTPException(400, "Лимит промокода исчерпан")

        if promo.expires_at and promo.expires_at <= datetime.utcnow():
            raise HTTPException(400, "Срок действия промокода истёк")

        if promo.discount_type == "percent":
            if promo.discount_value > 100:
                raise HTTPException(400, "Некорректная скидка")

            discount = subtotal * promo.discount_value // 100

        elif promo.discount_type == "fixed":
            discount = min(subtotal, promo.discount_value)

        else:
            raise HTTPException(400, "Некорректный тип скидки")

        promo.used_count += 1

    total = subtotal - discount

    order = Order(
        telegram_id=int(user["id"]),
        customer_name=payload.customer_name,
        phone=payload.phone,
        address=payload.address,
        items_json=json.dumps(lines, ensure_ascii=False),
        total=total,
        delivery_method=payload.delivery_method,
        delivery_cost=0,
        promo_code=promo_code,
        discount=discount,
        comment=payload.comment
    )

    db.add(order)
    db.commit()
    db.refresh(order)

    return {
        "id": order.id,
        "subtotal": subtotal,
        "discount": discount,
        "total": total,
        "delivery_method": order.delivery_method,
        "delivery_cost": 0,
        "status": order.status,
        "payment_status": order.payment_status
    }


@app.get("/api/my/orders")
def my_orders(user=Depends(get_user), db: Session = Depends(get_db)):
    rows = db.query(Order).filter(
        Order.telegram_id == int(user["id"])
    ).order_by(Order.created_at.desc()).all()

    return [
        {
            "id": o.id,
            "items": json.loads(o.items_json),
            "total": o.total,
            "status": o.status,
            "payment_status": o.payment_status,
            "delivery_method": o.delivery_method,
            "delivery_weight": o.delivery_weight,
            "delivery_cost": o.delivery_cost,
            "delivery_payment_status": o.delivery_payment_status,
            "has_delivery_payment_proof": bool(o.delivery_payment_proof),
            "created_at": o.created_at.isoformat()
        }
        for o in rows
    ]

@app.get("/api/cargo/quote")
def cargo_quote(weight_grams: int, method: str):
    if weight_grams <= 0 or weight_grams > 100000: raise HTTPException(400,"Укажите корректный вес")
    if method not in ("air","auto"): raise HTTPException(400,"Неизвестный способ доставки")
    rate=CARGO_AIR_PER_100G if method=="air" else CARGO_AUTO_PER_100G
    units=math.ceil(weight_grams/100)
    return {"weight_grams":weight_grams,"method":method,"units_100g":units,"rate":rate,"cost":units*rate}

@app.get("/api/cargo/my")
def my_cargo(user=Depends(get_user),db:Session=Depends(get_db)):
    rows=db.query(CargoParcel).filter(CargoParcel.telegram_id==int(user["id"])).order_by(CargoParcel.created_at.desc()).all()
    return [{"tracking_code":x.tracking_code,"method":x.method,"weight_grams":x.weight_grams,
             "cost":x.cost,"status":x.status} for x in rows]


@app.get("/api/admin/promos")
def admin_promos(
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    rows = db.query(PromoCode).order_by(
        PromoCode.id.desc()
    ).all()

    return [
        {
            "id": p.id,
            "code": p.code,
            "discount_type": p.discount_type,
            "discount_value": p.discount_value,
            "max_uses": p.max_uses,
            "used_count": p.used_count,
            "active": p.active,
            "expires_at": (
                p.expires_at.isoformat()
                if p.expires_at else None
            )
        }
        for p in rows
    ]


@app.post("/api/admin/promos")
def create_promo(
    payload: PromoCodeCreate,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    code = payload.code.strip().upper()

    if db.query(PromoCode).filter(
        func.upper(PromoCode.code) == code
    ).first():
        raise HTTPException(409, "Такой промокод уже существует")

    if payload.discount_type == "percent" and payload.discount_value > 100:
        raise HTTPException(400, "Скидка не может превышать 100%")

    promo = PromoCode(
        code=code,
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        max_uses=payload.max_uses,
        active=payload.active
    )

    db.add(promo)
    db.commit()
    db.refresh(promo)

    return {"ok": True, "id": promo.id, "code": promo.code}


@app.patch("/api/admin/promos/{promo_id}")
def update_promo(
    promo_id: int,
    payload: dict,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    promo = db.get(PromoCode, promo_id)

    if not promo:
        raise HTTPException(404, "Промокод не найден")

    if "active" in payload:
        if not isinstance(payload["active"], bool):
            raise HTTPException(400, "Некорректное значение active")
        promo.active = payload["active"]

    db.commit()

    return {"ok": True}


@app.get("/api/payment-details")
def payment_details(db: Session = Depends(get_db)):
    keys = ["payment_card", "payment_holder", "payment_bank"]

    rows = db.query(Setting).filter(
        Setting.key.in_(keys)
    ).all()

    result = {x.key: x.value for x in rows}

    return {
        "card": result.get("payment_card", ""),
        "holder": result.get("payment_holder", ""),
        "bank": result.get("payment_bank", "")
    }


@app.get("/api/admin/payment-details")
def admin_payment_details(
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    keys = ["payment_card", "payment_holder", "payment_bank"]

    rows = db.query(Setting).filter(
        Setting.key.in_(keys)
    ).all()

    result = {x.key: x.value for x in rows}

    return {
        "card": result.get("payment_card", ""),
        "holder": result.get("payment_holder", ""),
        "bank": result.get("payment_bank", "")
    }


@app.put("/api/admin/payment-details")
def save_payment_details(
    payload: dict,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    allowed = {
        "card": "payment_card",
        "holder": "payment_holder",
        "bank": "payment_bank"
    }

    for field, key in allowed.items():
        value = payload.get(field, "")

        if not isinstance(value, str) or len(value) > 200:
            raise HTTPException(400, "Некорректные реквизиты")

        setting = db.get(Setting, key)

        if setting:
            setting.value = value.strip()
        else:
            db.add(Setting(key=key, value=value.strip()))

    db.commit()

    return {"ok": True}

@app.get("/api/admin/overview")
def admin_overview(user=Depends(get_user),db:Session=Depends(get_db)):
    require_admin(user)
    revenue=db.query(func.coalesce(func.sum(Order.total),0)).filter(Order.payment_status=="Оплачено").scalar()
    return {"products":db.query(Product).count(),"orders":db.query(Order).count(),
            "new_orders":db.query(Order).filter(Order.status=="Новый").count(),
            "customers":db.query(func.count(func.distinct(Order.telegram_id))).scalar(),
            "paid_revenue":int(revenue or 0)}

@app.get("/api/admin/products")
def admin_products(user=Depends(get_user),db:Session=Depends(get_db)):
    require_admin(user)
    return [product_out(p) for p in db.query(Product).order_by(Product.id.desc()).all()]

@app.post("/api/admin/products")
def add_product(
    payload: ProductCreate,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    data = payload.model_dump()

    images = data.pop("image_urls", None) or []
    color_images = data.pop("color_images", None) or {}

    data["color_images"] = json.dumps(
    color_images,
    ensure_ascii=False
)

    if not data["image_url"] and images:
        data["image_url"] = images[0]

    data["image_urls"] = json.dumps(
    images,
    ensure_ascii=False
    )

    p = Product(**data)

    db.add(p)
    db.commit()
    db.refresh(p)

    return product_out(p)

@app.put("/api/admin/products/{product_id}")
def update_product(
    product_id: int,
    payload: ProductCreate,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    p = db.get(Product, product_id)

    if not p:
        raise HTTPException(404, "Товар не найден")

    data = payload.model_dump()

    images = data.pop("image_urls", None)
    color_images = data.pop("color_images", None)

    if color_images is not None:
        data["color_images"] = json.dumps(
            color_images,
            ensure_ascii=False
        )

    if images is not None:
        data["image_urls"] = json.dumps(
            images,
            ensure_ascii=False
        )

        if images:
            data["image_url"] = images[0]

    for key, value in data.items():
        setattr(p, key, value)

    db.commit()
    db.refresh(p)

    return product_out(p)



@app.delete("/api/admin/products/{product_id}")
def delete_product(
    product_id: int,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    p = db.get(Product, product_id)

    if not p:
        raise HTTPException(404, "Товар не найден")

    db.delete(p)
    db.commit()

    return {"ok": True}


@app.get("/api/admin/orders")
def admin_orders(user=Depends(get_user), db: Session = Depends(get_db)):
    require_admin(user)

    rows = db.query(Order).order_by(
        Order.created_at.desc()
    ).limit(500).all()

    return [
        {
            "id": o.id,
            "telegram_id": o.telegram_id,
            "customer_name": o.customer_name,
            "phone": o.phone,
            "address": o.address,
            "items": json.loads(o.items_json),
            "total": o.total,
            "status": o.status,
            "payment_status": o.payment_status,
            "has_payment_proof": bool(o.payment_proof),
            "delivery_method": o.delivery_method,
            "delivery_cost": o.delivery_cost,
            "delivery_weight": o.delivery_weight,
            "delivery_payment_status": o.delivery_payment_status,
            "has_delivery_payment_proof": bool(o.delivery_payment_proof),
            "promo_code": o.promo_code,
            "discount": o.discount,
            "comment": o.comment,
            "created_at": o.created_at.isoformat()
        }
        for o in rows
    ]

@app.patch("/api/admin/orders/{order_id}/status")
def order_status(
    order_id: int,
    payload: StatusUpdate,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    o = db.get(Order, order_id)

    if not o:
        raise HTTPException(404, "Заказ не найден")

    allowed = {
        "Новый",
        "Подтверждён",
        "Собирается",
        "Отправлен",
        "Доставлен",
        "Отменён"
    }

    if payload.status not in allowed:
        raise HTTPException(400, "Недопустимый статус")

    o.status = payload.status

    db.commit()

    return {"ok": True}


@app.patch("/api/admin/orders/{order_id}/payment")
def update_payment_status(
    order_id: int,
    payload: PaymentStatusUpdate,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    order = db.get(Order, order_id)

    if not order:
        raise HTTPException(404, "Заказ не найден")

    if payload.payment_status == "Оплачено" and not order.payment_proof:
        raise HTTPException(
            400,
            "Сначала проверьте чек оплаты"
        )

    order.payment_status = payload.payment_status

    db.commit()

    return {
        "ok": True,
        "payment_status": order.payment_status
    }

@app.patch("/api/admin/orders/{order_id}/delivery-weight")
def update_delivery_weight(
    order_id: int,
    payload: DeliveryWeightUpdate,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    order = db.get(Order, order_id)

    if not order:
        raise HTTPException(404, "Заказ не найден")

    rates = {
        "air": 14000,
        "auto": 11000
    }

    rate = rates.get(order.delivery_method)

    if not rate:
        raise HTTPException(400, "Неизвестный способ доставки")

    weight = payload.delivery_weight
    units = (weight + 99) // 100

    order.delivery_weight = weight
    order.delivery_cost = units * rate
    order.delivery_payment_status = "Ожидает оплаты"

    db.commit()

    return {
        "ok": True,
        "delivery_weight": order.delivery_weight,
        "delivery_cost": order.delivery_cost,
        "delivery_payment_status": order.delivery_payment_status
    }
PAYMENT_UPLOAD_DIR = Path("private_uploads/receipts")
PAYMENT_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

DELIVERY_UPLOAD_DIR = Path("private_uploads/delivery_receipts")
DELIVERY_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

@app.post("/api/orders/{order_id}/payment-proof")
async def upload_payment_proof(
    order_id: int,
    file: UploadFile = File(...),
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    order = db.get(Order, order_id)

    if not order:
        raise HTTPException(404, "Заказ не найден")

    if order.telegram_id != int(user["id"]):
        raise HTTPException(403, "Это не ваш заказ")

    if order.payment_status == "Оплачено":
        raise HTTPException(400, "Заказ уже оплачен")

    allowed = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp"
    }

    ext = Path(file.filename or "").suffix.lower()

    if ext not in allowed:
        raise HTTPException(400, "Загрузите JPG, PNG или WEBP")

    if file.content_type != allowed[ext]:
        raise HTTPException(400, "Неверный формат файла")

    content = await file.read(8 * 1024 * 1024 + 1)

    if not content or len(content) > 8 * 1024 * 1024:
        raise HTTPException(400, "Файл пустой или больше 8 МБ")

    filename = uuid.uuid4().hex + ext
    path = PAYMENT_UPLOAD_DIR / filename

    with open(path, "wb") as f:
        f.write(content)

    order.payment_proof = filename
    order.payment_status = "Проверяется"

    db.commit()

    return {
        "ok": True,
        "payment_status": order.payment_status
    }
    DELIVERY_UPLOAD_DIR = Path("private_uploads/delivery_receipts")
DELIVERY_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@app.post("/api/orders/{order_id}/delivery-payment-proof")
async def upload_delivery_payment_proof(
    order_id: int,
    file: UploadFile = File(...),
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    order = db.get(Order, order_id)

    if not order:
        raise HTTPException(404, "Заказ не найден")

    if order.telegram_id != int(user["id"]):
        raise HTTPException(403, "Это не ваш заказ")

    if order.delivery_cost <= 0:
        raise HTTPException(400, "Стоимость доставки ещё не рассчитана")

    if order.delivery_payment_status == "Оплачено":
        raise HTTPException(400, "Доставка уже оплачена")

    allowed = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp"
    }

    ext = Path(file.filename or "").suffix.lower()

    if ext not in allowed or file.content_type != allowed[ext]:
        raise HTTPException(400, "Загрузите JPG, PNG или WEBP")

    content = await file.read(8 * 1024 * 1024 + 1)

    if not content or len(content) > 8 * 1024 * 1024:
        raise HTTPException(400, "Файл пустой или больше 8 МБ")

    filename = uuid.uuid4().hex + ext
    path = DELIVERY_UPLOAD_DIR / filename

    with open(path, "wb") as f:
        f.write(content)

    order.delivery_payment_proof = filename
    order.delivery_payment_status = "Проверяется"

    db.commit()

    return {
        "ok": True,
        "delivery_payment_status": order.delivery_payment_status
    }
    
@app.get("/api/admin/orders/{order_id}/payment-proof")
def get_payment_proof(
    order_id: int,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    order = db.get(Order, order_id)

    if not order or not order.payment_proof:
        raise HTTPException(404, "Чек не найден")

    filename = Path(order.payment_proof).name
    path = PAYMENT_UPLOAD_DIR / filename

    if not path.is_file():
        raise HTTPException(404, "Файл чека не найден")

    ext = path.suffix.lower()
    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp"
    }

    if ext not in media_types:
        raise HTTPException(400, "Недопустимый формат чека")

    return FileResponse(
        path,
        media_type=media_types[ext],
        filename=filename
    )

@app.get("/api/admin/orders/{order_id}/delivery-payment-proof")
def get_delivery_payment_proof(
    order_id: int,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    order = db.get(Order, order_id)

    if not order or not order.delivery_payment_proof:
        raise HTTPException(404, "Чек карго не найден")

    filename = Path(order.delivery_payment_proof).name
    path = DELIVERY_UPLOAD_DIR / filename

    if not path.is_file():
        raise HTTPException(404, "Файл чека карго не найден")

    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp"
    }

    media_type = media_types.get(path.suffix.lower())

    if not media_type:
        raise HTTPException(400, "Недопустимый формат чека")

    return FileResponse(
        path,
        media_type=media_type,
        filename=filename
    )


@app.patch("/api/admin/orders/{order_id}/delivery-payment")
def update_delivery_payment_status(
    order_id: int,
    payload: dict,
    user=Depends(get_user),
    db: Session = Depends(get_db)
):
    require_admin(user)

    order = db.get(Order, order_id)

    if not order:
        raise HTTPException(404, "Заказ не найден")

    status = payload.get("delivery_payment_status")

    if status not in ("Оплачено", "Отклонено"):
        raise HTTPException(400, "Недопустимый статус оплаты карго")

    if status == "Оплачено" and not order.delivery_payment_proof:
        raise HTTPException(400, "Сначала проверьте чек карго")

    order.delivery_payment_status = status
    db.commit()

    return {
        "ok": True,
        "delivery_payment_status": order.delivery_payment_status
    }

@app.get("/api/admin/analytics")
def analytics(user=Depends(get_user),db:Session=Depends(get_db)):
    require_admin(user)
    rows=db.query(func.date(Order.created_at),func.count(Order.id),func.coalesce(func.sum(Order.total),0)).group_by(func.date(Order.created_at)).order_by(func.date(Order.created_at).desc()).limit(30).all()
    return [{"date":str(d),"orders":int(n),"sales":int(s)} for d,n,s in rows]

@app.post("/api/admin/cargo")
def add_cargo(payload:dict,user=Depends(get_user),db:Session=Depends(get_db)):
    require_admin(user)
    tid=int(payload.get("telegram_id",0)); weight=int(payload.get("weight_grams",0)); method=payload.get("method")
    if tid<=0 or weight<=0 or method not in ("air","auto"): raise HTTPException(400,"Проверьте данные")
    rate=CARGO_AIR_PER_100G if method=="air" else CARGO_AUTO_PER_100G
    parcel=CargoParcel(telegram_id=tid,tracking_code=payload.get("tracking_code") or "VLT-"+secrets.token_hex(4).upper(),
        method=method,weight_grams=weight,cost=math.ceil(weight/100)*rate,status=payload.get("status","Ожидает поступления"))
    db.add(parcel); db.commit(); return {"ok":True,"tracking_code":parcel.tracking_code}


from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

@app.get("/admin", include_in_schema=False)
def admin_redirect():
    return RedirectResponse(url="/admin/index.html")


# ==============================
# VELTO SHOP DESIGN STUDIO
# ==============================

@app.get("/api/storefront/settings")
def storefront_settings(db: Session = Depends(get_db)):
    rows = db.query(Setting).all()
    return {x.key: x.value for x in rows
            if x.key.startswith("design_")}


@app.get("/api/admin/design")
def get_design(user=Depends(get_user), db: Session = Depends(get_db)):
    require_admin(user)
    rows = db.query(Setting).filter(
        Setting.key.startswith("design_")
    ).all()
    return {x.key: x.value for x in rows}


@app.put("/api/admin/design")
def save_design(payload: dict, user=Depends(get_user),
                db: Session = Depends(get_db)):
    require_admin(user)

    allowed = {
        "design_bg", "design_card", "design_text",
        "design_accent", "design_muted",
        "design_video", "design_banner",
        "design_logo", "design_overlay"
    }

    for key, value in payload.items():
        if key not in allowed:
            continue
        if not isinstance(value, str) or len(value) > 2000:
            raise HTTPException(400, "Некорректная настройка")

        setting = db.get(Setting, key)
        if setting:
            setting.value = value
        else:
            db.add(Setting(key=key, value=value))

    db.commit()
    return {"ok": True}


DESIGN_UPLOAD_DIR = Path("uploads")
DESIGN_UPLOAD_DIR.mkdir(exist_ok=True)


@app.post("/api/admin/design/upload")
async def upload_design(
    file: UploadFile = File(...),
    kind: str = "video",
    user=Depends(get_user),
):
    require_admin(user)

    extensions = {
        "video": {".mp4"},
        "image": {".jpg", ".jpeg", ".png", ".webp"}
    }

    if kind not in extensions:
        raise HTTPException(400, "Неизвестный тип файла")

    ext = Path(file.filename or "").suffix.lower()

    if ext not in extensions[kind]:
        raise HTTPException(400, "Неподдерживаемый формат файла")

    content = await file.read(50 * 1024 * 1024 + 1)

    if not content or len(content) > 50 * 1024 * 1024:
        raise HTTPException(400, "Файл пустой или больше 50 МБ")

    filename = uuid.uuid4().hex + ext
    path = DESIGN_UPLOAD_DIR / filename

    with open(path, "wb") as f:
        f.write(content)

    return {"ok": True, "url": "/uploads/" + filename}


import urllib.request
import urllib.parse


@app.post("/telegram/webhook")
async def telegram_webhook(payload: dict):
    message = payload.get("message", {})
    chat = message.get("chat", {})
    message_text = message.get("text", "")
    print("WEBHOOK UPDATE:", payload)
    print("START TEXT:", repr(message_text))
    print("BOT_TOKEN SET:", bool(BOT_TOKEN))
    print("WEBAPP_URL SET:", bool(WEBAPP_URL))
    if message_text and message_text.startswith("/start"):
        chat_id = chat.get("id")

        if chat_id and BOT_TOKEN and WEBAPP_URL:
            keyboard = {
                "inline_keyboard": [[
                    {
                        "text": "🛍 Открыть магазин",
                        "web_app": {"url": WEBAPP_URL}
                    }
                ]]
            }

            data = urllib.parse.urlencode({
                "chat_id": chat_id,
                "text": (
                    "Добро пожаловать в Velto.Shop! 🛍\n\n"
                    "Выбирайте товары, оформляйте заказы "
                    "и отслеживайте доставку.\n\n"
                    "Нажмите кнопку ниже, чтобы открыть магазин."
                ),
                "reply_markup": json.dumps(keyboard)
            }).encode("utf-8")

            request = urllib.request.Request(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                data=data
            )

            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    response.read()
            except Exception as e:
                print("Telegram error:", e)

    return {"ok": True}


app.mount(
    "/uploads",
    StaticFiles(directory="uploads"),
    name="uploads"
)

app.mount(
    "/admin",
    StaticFiles(directory="admin", html=True),
    name="admin"
)

app.mount(
    "/",
    StaticFiles(directory="frontend", html=True),
    name="frontend"
)

