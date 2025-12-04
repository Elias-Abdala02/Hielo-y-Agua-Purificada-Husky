from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .db import Base


class AppSetting(Base):
    __tablename__ = "app_settings"

    key = Column(String(64), primary_key=True)
    value = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class Product(Base):
    __tablename__ = "products"

    id = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False)
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    price_tiers = relationship("PriceTier", cascade="all, delete-orphan", back_populates="product")
    shipping_minimums = relationship("ShippingMinimum", cascade="all, delete-orphan", back_populates="product")


class PriceTier(Base):
    __tablename__ = "price_tiers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String(64), ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    min_qty = Column(Integer, nullable=False)
    max_qty = Column(Integer, nullable=False)
    price = Column(Numeric(10, 2), nullable=False)

    product = relationship("Product", back_populates="price_tiers")


class ShippingConfig(Base):
    __tablename__ = "shipping_config"

    id = Column(Integer, primary_key=True, autoincrement=True)
    flat_rate = Column(Numeric(10, 2), nullable=False)
    flat_until_km = Column(Numeric(10, 2), nullable=False)
    extra_per_km = Column(Numeric(10, 2), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ShippingMinimum(Base):
    __tablename__ = "shipping_minimums"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String(64), ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    min_qty = Column(Integer, nullable=False)

    product = relationship("Product", back_populates="shipping_minimums")


class Client(Base):
    __tablename__ = "clients"

    id = Column(String(64), primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    nombre = Column(String(255))
    razon_social = Column(String(255))
    alias = Column(String(255))
    tipo = Column(String(100))
    tipo_otro = Column(String(100))
    direccion = Column(Text)
    colonia = Column(String(255))
    link = Column(Text)
    indicaciones = Column(Text)
    telefono = Column(String(100))
    telefono_sec = Column(String(100))
    contacto = Column(String(255))
    medio = Column(String(100))
    tiene_nevera = Column(Boolean, default=False, nullable=False)
    capacidad_nevera = Column(String(100))
    permitido_favor = Column(Boolean, default=False, nullable=False)
    precio_factor = Column(Numeric(6, 2), default=Decimal("1.00"), nullable=False)

    quotes = relationship("Quote", back_populates="client")
    sales = relationship("Sale", back_populates="client")


class Quote(Base):
    __tablename__ = "quotes"

    id = Column(String(64), primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    client_id = Column(String(64), ForeignKey("clients.id", ondelete="SET NULL"))

    delivery_date = Column(Date)
    delivery_time = Column(String(10))
    address_input = Column(Text)
    url = Column(Text)
    distance_km = Column(Numeric(8, 2))

    shipping_enabled = Column(Boolean, default=False, nullable=False)
    shipping_cost = Column(Numeric(10, 2))
    subtotal = Column(Numeric(12, 2))
    total = Column(Numeric(12, 2))
    pdf_path = Column(Text)

    client = relationship("Client", back_populates="quotes")
    items = relationship("QuoteItem", cascade="all, delete-orphan", back_populates="quote")
    sales = relationship("Sale", back_populates="quote")


class QuoteItem(Base):
    __tablename__ = "quote_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    quote_id = Column(String(64), ForeignKey("quotes.id", ondelete="CASCADE"), nullable=False)
    product = Column(String(255), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    line_total = Column(Numeric(12, 2), nullable=False)

    quote = relationship("Quote", back_populates="items")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(String(64), primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    emission = Column(String(32))

    quote_id = Column(String(64), ForeignKey("quotes.id", ondelete="SET NULL"))
    client_id = Column(String(64), ForeignKey("clients.id", ondelete="SET NULL"))

    delivery_date = Column(Date)
    delivery_time = Column(String(10))
    address_input = Column(Text)
    url = Column(Text)
    distance_km = Column(Numeric(8, 2))

    shipping_enabled = Column(Boolean, default=False, nullable=False)
    shipping_cost = Column(Numeric(10, 2))
    subtotal = Column(Numeric(12, 2))
    total = Column(Numeric(12, 2))
    pdf_path = Column(Text)
    status = Column(String(50))

    quote = relationship("Quote", back_populates="sales")
    client = relationship("Client", back_populates="sales")
    items = relationship("SaleItem", cascade="all, delete-orphan", back_populates="sale")


class SaleItem(Base):
    __tablename__ = "sale_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sale_id = Column(String(64), ForeignKey("sales.id", ondelete="CASCADE"), nullable=False)
    product = Column(String(255), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    line_total = Column(Numeric(12, 2), nullable=False)

    sale = relationship("Sale", back_populates="items")


class InventoryEntry(Base):
    __tablename__ = "inventory_entries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    kind = Column(String(16), nullable=False)  # entry / exit
    product_id = Column(String(64), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    quantity = Column(Numeric(12, 2), nullable=False)
    source = Column(String(32))  # produced / purchased / etc.
    unit_cost = Column(Numeric(12, 2))
    total_cost = Column(Numeric(12, 2))
    notes = Column(Text)

    product = relationship("Product")


class FavorBalance(Base):
    __tablename__ = "favor_balances"

    id = Column(Integer, primary_key=True, autoincrement=True)
    client_id = Column(String(64), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(String(64), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    quantity = Column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    client = relationship("Client")
    product = relationship("Product")


class CompanyInfo(Base):
    __tablename__ = "company_info"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    address = Column(Text)
    notes = Column(Text)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    phones = relationship("CompanyPhone", cascade="all, delete-orphan", back_populates="company")
    emails = relationship("CompanyEmail", cascade="all, delete-orphan", back_populates="company")
    custom_fields = relationship("CompanyCustomField", cascade="all, delete-orphan", back_populates="company")


class CompanyPhone(Base):
    __tablename__ = "company_phones"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("company_info.id", ondelete="CASCADE"), nullable=False)
    label = Column(String(100))
    number = Column(String(100), nullable=False)
    include = Column(Boolean, default=True, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)

    company = relationship("CompanyInfo", back_populates="phones")


class CompanyEmail(Base):
    __tablename__ = "company_emails"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("company_info.id", ondelete="CASCADE"), nullable=False)
    label = Column(String(100))
    email = Column(String(255), nullable=False)
    include = Column(Boolean, default=True, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)

    company = relationship("CompanyInfo", back_populates="emails")


class CompanyCustomField(Base):
    __tablename__ = "company_custom_fields"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("company_info.id", ondelete="CASCADE"), nullable=False)
    label = Column(String(100))
    value = Column(Text)
    include = Column(Boolean, default=True, nullable=False)
    sort_order = Column(Integer, default=0, nullable=False)

    company = relationship("CompanyInfo", back_populates="custom_fields")


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), unique=True, nullable=False)
    can_dashboard = Column(Boolean, default=False, nullable=False)
    can_cotizador = Column(Boolean, default=False, nullable=False)
    can_sales = Column(Boolean, default=False, nullable=False)
    can_calendar = Column(Boolean, default=False, nullable=False)
    can_clients = Column(Boolean, default=False, nullable=False)
    can_haf = Column(Boolean, default=False, nullable=False)
    can_inventory = Column(Boolean, default=False, nullable=False)
    can_prices = Column(Boolean, default=False, nullable=False)
    can_company = Column(Boolean, default=False, nullable=False)
    can_roles = Column(Boolean, default=False, nullable=False)
    can_accounts = Column(Boolean, default=False, nullable=False)
    read_only = Column(Boolean, default=False, nullable=False)

    users = relationship("User", back_populates="role", cascade="all, delete")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    employee_id = Column(String(8), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    password_salt = Column(String(64), nullable=False)
    must_change_password = Column(Boolean, default=True, nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id", ondelete="SET NULL"))
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    role = relationship("Role", back_populates="users")
