
from pydantic import BaseModel, Field
from typing import List, Literal


class OrderItem(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=30)
    size: str = ""
    color: str = ""


class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=5, max_length=40)
    address: str = Field(default="", max_length=500)

    delivery_method: Literal["air", "auto"] = "air"
    promo_code: str = Field(default="", max_length=80)
    comment: str = Field(default="", max_length=1000)

    items: List[OrderItem]


class PromoCodeCreate(BaseModel):
    code: str = Field(min_length=2, max_length=80)
    discount_type: Literal["percent", "fixed"] = "percent"
    discount_value: int = Field(gt=0)
    max_uses: int = Field(default=0, ge=0)
    active: bool = True


class StatusUpdate(BaseModel):
    status: str


class PaymentStatusUpdate(BaseModel):
    payment_status: Literal[
        "Ожидает оплаты",
        "Проверяется",
        "Оплачено",
        "Отклонено"
    ]


class ProductCreate(BaseModel):
    title: str
    description: str = ""
    category: str = "Одежда"
    price: int = Field(ge=0)
    image_url: str = ""
    image_urls: List[str] | None = None
    color_images: dict[str, List[str]] | None = None
    sizes: str = "Стандарт"
    colors: str = ""
    stock: int = Field(default=0, ge=0)
    active: bool = True
    
    
class DeliveryWeightUpdate(BaseModel):
    delivery_weight: int = Field(ge=1)