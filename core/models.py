# core/models.py
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Column,
    String,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    Numeric,
    Text,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .db import Base


class AppSetting(Base):
    __tablename__ = "app_settings"
    key = Column(String, primary_key=True)
    value = Column(JSON, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Product(Base):
    __tablename__ = "products"
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    price_tiers = relationship("PriceTier", cascade="all, delete-orphan", back_populates="product")
    shipping_minimums = relationship("ShippingMinimum", cascade="all, delete-orphan", back_populates="product")


class PriceTier(Base):
    __tablename__ = "price_tiers"
    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    min_qty = Column(Integer, nullable=False)
    max_qty = Column(Integer, nullable=False)
    price = Column(Numeric(10, 2), nullable=False)

    product = relationship("Product", back_populates="price_tiers")


class ShippingConfig(Base):
    __tablename__ = "shipping_config"
    id = Column(Integer, primary_key=True, autoincrement=True)
    flat_rate = Column(Numeric(10, 2), nullable=False, default=Decimal("0"))
    flat_until_km = Column(Numeric(10, 2), nullable=False, default=Decimal("0"))
    extra_per_km = Column(Numeric(10, 2), nullable=False, default=Decimal("0"))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ShippingMinimum(Base):
    __tablename__ = "shipping_minimums"
    __table_args__ = (UniqueConstraint("product_id", name="uq_shipping_min_product"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    min_qty = Column(Integer, nullable=False, default=0)

    product = relationship("Product", back_populates="shipping_minimums")


class Company(Base):
    __tablename__ = "company_info"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False, default="Hielo Husky")
    address = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    phones = Column(JSON, nullable=True)
    emails = Column(JSON, nullable=True)
    custom_fields = Column(JSON, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Client(Base):
    __tablename__ = "clients"
    id = Column(String, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    nombre = Column(String, nullable=True)
    razon_social = Column(String, nullable=True)
    alias = Column(String, nullable=True)
    tipo = Column(String, nullable=True)
    tipo_otro = Column(String, nullable=True)
    direccion = Column(Text, nullable=True)
    colonia = Column(String, nullable=True)
    link = Column(String, nullable=True)
    indicaciones = Column(Text, nullable=True)
    telefono = Column(String, nullable=True)
    telefono_sec = Column(String, nullable=True)
    contacto = Column(String, nullable=True)
    medio = Column(String, nullable=True)
    tiene_nevera = Column(Boolean, default=False, nullable=False)
    capacidad_nevera = Column(String, nullable=True)
    permitido_favor = Column(Boolean, default=False, nullable=False)
    precio_factor = Column(Numeric(6, 2), default=Decimal("1.0"), nullable=False)

    quotes = relationship("Quote", back_populates="client")
    sales = relationship("Sale", back_populates="client")


class Quote(Base):
    __tablename__ = "quotes"
    id = Column(String, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    client_id = Column(String, ForeignKey("clients.id"), nullable=True)
    client_name = Column(String, nullable=True)
    client_phone = Column(String, nullable=True)
    delivery_date = Column(String, nullable=True)
    delivery_time = Column(String, nullable=True)
    address_input = Column(Text, nullable=True)
    address = Column(Text, nullable=True)
    url = Column(String, nullable=True)
    distance_km = Column(Numeric(8, 2), nullable=True)
    shipping_enabled = Column(Boolean, default=False, nullable=False)
    shipping_cost = Column(Numeric(10, 2), nullable=True)
    subtotal = Column(Numeric(12, 2), nullable=True)
    total = Column(Numeric(12, 2), nullable=True)
    pdf_path = Column(String, nullable=True)
    meta = Column(JSON, nullable=True)

    client = relationship("Client", back_populates="quotes")
    items = relationship("QuoteItem", cascade="all, delete-orphan", back_populates="quote")
    sales = relationship("Sale", back_populates="quote")


class QuoteItem(Base):
    __tablename__ = "quote_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    quote_id = Column(String, ForeignKey("quotes.id", ondelete="CASCADE"), nullable=False)
    product = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    line_total = Column(Numeric(12, 2), nullable=False)

    quote = relationship("Quote", back_populates="items")


class Sale(Base):
    __tablename__ = "sales"
    id = Column(String, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    emission = Column(String, nullable=True)
    quote_id = Column(String, ForeignKey("quotes.id"), nullable=True)
    client_id = Column(String, ForeignKey("clients.id"), nullable=True)
    client_name = Column(String, nullable=True)
    client_phone = Column(String, nullable=True)
    delivery_date = Column(String, nullable=True)
    delivery_time = Column(String, nullable=True)
    address_input = Column(Text, nullable=True)
    address = Column(Text, nullable=True)
    url = Column(String, nullable=True)
    distance_km = Column(Numeric(8, 2), nullable=True)
    shipping_enabled = Column(Boolean, default=False, nullable=False)
    shipping_cost = Column(Numeric(10, 2), nullable=True)
    subtotal = Column(Numeric(12, 2), nullable=True)
    total = Column(Numeric(12, 2), nullable=True)
    pdf_path = Column(String, nullable=True)
    status = Column(String, nullable=True)
    meta = Column(JSON, nullable=True)

    quote = relationship("Quote", back_populates="sales")
    client = relationship("Client", back_populates="sales")
    items = relationship("SaleItem", cascade="all, delete-orphan", back_populates="sale")


class SaleItem(Base):
    __tablename__ = "sale_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    sale_id = Column(String, ForeignKey("sales.id", ondelete="CASCADE"), nullable=False)
    product = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    line_total = Column(Numeric(12, 2), nullable=False)

    sale = relationship("Sale", back_populates="items")


class InventoryEntry(Base):
    __tablename__ = "inventory_entries"
    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    kind = Column(String, nullable=False)  # entry / exit
    product_id = Column(String, nullable=True)
    product_name = Column(String, nullable=False)
    quantity = Column(Numeric(12, 2), nullable=False)
    source = Column(String, nullable=True)
    unit_cost = Column(Numeric(12, 2), nullable=True)
    total_cost = Column(Numeric(12, 2), nullable=True)
    notes = Column(Text, nullable=True)
    meta = Column(JSON, nullable=True)


class FavorBalance(Base):
    __tablename__ = "favor_balances"
    __table_args__ = (UniqueConstraint("client_id", "product_id", name="uq_favor_client_product"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(String, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(String, nullable=False)
    quantity = Column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    meta = Column(JSON, nullable=True)

    client = relationship("Client")

