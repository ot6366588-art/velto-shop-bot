
from datetime import datetime

from sqlalchemy import (
    String, Integer, Boolean, DateTime,
    ForeignKey, Text, Float
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(80), default="Одежда")
    price: Mapped[int] = mapped_column(Integer)
    image_url: Mapped[str] = mapped_column(Text, default="")
    image_urls: Mapped[str] = mapped_column(Text, default="[]")
    color_images: Mapped[str] = mapped_column(Text, default="{}")
    sizes: Mapped[str] = mapped_column(String(180), default="Стандарт")
    colors: Mapped[str] = mapped_column(Text, default="")
    stock: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(Integer, index=True)

    customer_name: Mapped[str] = mapped_column(String(160), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    address: Mapped[str] = mapped_column(Text, default="")

    items_json: Mapped[str] = mapped_column(Text)
    total: Mapped[int] = mapped_column(Integer)

    # Доставка
    delivery_method: Mapped[str] = mapped_column(
        String(20), default="air"
    )
    delivery_cost: Mapped[int] = mapped_column(
        Integer, default=0
    )
    delivery_weight: Mapped[int] = mapped_column(
        Integer, default=0
    )
    delivery_payment_status: Mapped[str] = mapped_column(
        String(40), default="Ожидает расчёта"
    )
    delivery_payment_proof: Mapped[str] = mapped_column(
        Text, default=""
    )

    # Промокод и скидка
    promo_code: Mapped[str] = mapped_column(
        String(80), default=""
    )
    discount: Mapped[int] = mapped_column(
        Integer, default=0
    )

    # Комментарий покупателя
    comment: Mapped[str] = mapped_column(
        Text, default=""
    )

    # Статусы и чек оплаты
    status: Mapped[str] = mapped_column(
        String(40), default="Новый"
    )
    payment_status: Mapped[str] = mapped_column(
        String(40), default="Ожидает оплаты"
    )
    payment_proof: Mapped[str] = mapped_column(
        Text, default=""
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


class PromoCode(Base):
    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(primary_key=True)

    code: Mapped[str] = mapped_column(
        String(80), unique=True, index=True
    )

    # percent или fixed
    discount_type: Mapped[str] = mapped_column(
        String(20), default="percent"
    )

    discount_value: Mapped[int] = mapped_column(Integer)

    active: Mapped[bool] = mapped_column(
        Boolean, default=True
    )

    # 0 означает без ограничения
    max_uses: Mapped[int] = mapped_column(
        Integer, default=0
    )

    used_count: Mapped[int] = mapped_column(
        Integer, default=0
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


class CargoParcel(Base):
    __tablename__ = "cargo_parcels"

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(Integer, index=True)
    tracking_code: Mapped[str] = mapped_column(
        String(100), unique=True
    )
    method: Mapped[str] = mapped_column(String(20))
    weight_grams: Mapped[int] = mapped_column(Integer)
    cost: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(
        String(50), default="Ожидает поступления"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(
        String(80), primary_key=True
    )
    value: Mapped[str] = mapped_column(Text, default="")
