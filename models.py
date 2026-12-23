"""Modelos de datos (SQLAlchemy). SQLite en local, Postgres en Railway."""
import json
import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint, create_engine)
from sqlalchemy.orm import declarative_base, relationship, scoped_session, sessionmaker

import config

engine = create_engine(config.DATABASE_URL, pool_pre_ping=True, future=True)
Session = scoped_session(sessionmaker(bind=engine, expire_on_commit=False, future=True))
Base = declarative_base()


def now():
    return datetime.now(timezone.utc)


class Lead(Base):
    __tablename__ = "leads"
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    access_token = Column(String(48), unique=True, index=True, default=lambda: secrets.token_urlsafe(24))
    email = Column(String(255), index=True)
    whatsapp = Column(String(40))
    whatsapp_optin = Column(Boolean, default=False)
    canon = Column(String(20), default="evangelico")  # evangelico | catolico
    age = Column(String(10))
    goal = Column(String(20))  # acercarme | familia | liderar | responder
    minutes = Column(Integer, default=10)
    level = Column(String(20))  # principiante | intermedio | avanzado
    score = Column(Integer, default=0)
    answers_json = Column(Text, default="{}")
    utm_json = Column(Text, default="{}")
    fbp = Column(String(255))
    fbc = Column(String(255))
    client_ip = Column(String(64))
    user_agent = Column(Text)
    checkout_started_at = Column(DateTime(timezone=True))
    plan_started_at = Column(DateTime(timezone=True))
    last_daily_sent = Column(Integer, default=0)
    whop_member_id = Column(String(64))
    whop_payment_method_id = Column(String(64))
    created_at = Column(DateTime(timezone=True), default=now)

    orders = relationship("Order", back_populates="lead")
    entitlements = relationship("Entitlement", back_populates="lead")

    @property
    def answers(self):
        return json.loads(self.answers_json or "{}")

    @property
    def utm(self):
        return json.loads(self.utm_json or "{}")

    @property
    def from_video(self):
        """Entró por /video (sin quiz)."""
        return self.answers.get("ruta") == "video"

    def owns(self, key):
        return any(e.product_key == key for e in self.entitlements)

    @property
    def product_keys(self):
        return sorted({e.product_key for e in self.entitlements})

    @property
    def plan_days(self):
        """Días del plan a los que tiene acceso: 90 (plan completo), 30 (downsell) o 0."""
        keys = set(self.product_keys)
        if "plan90" in keys or {"plan30", "plan_resto"} <= keys:
            return 90
        return 30 if "plan30" in keys else 0

    @property
    def is_buyer(self):
        return self.plan_days > 0


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    lead_id = Column(String(36), ForeignKey("leads.id"), index=True)
    whop_payment_id = Column(String(64), unique=True, index=True)
    kind = Column(String(20))  # front | upsell
    product_keys_json = Column(Text, default="[]")
    amount = Column(Float, default=0)
    currency = Column(String(8), default="usd")
    status = Column(String(20), default="paid")
    created_at = Column(DateTime(timezone=True), default=now)
    lead = relationship("Lead", back_populates="orders")

    @property
    def product_keys(self):
        return json.loads(self.product_keys_json or "[]")


class Entitlement(Base):
    __tablename__ = "entitlements"
    __table_args__ = (UniqueConstraint("lead_id", "product_key"),)
    id = Column(Integer, primary_key=True)
    lead_id = Column(String(36), ForeignKey("leads.id"), index=True)
    product_key = Column(String(40))
    created_at = Column(DateTime(timezone=True), default=now)
    lead = relationship("Lead", back_populates="entitlements")


class FunnelEvent(Base):
    """Registro simple de pasos del embudo para medir conversión por paso."""
    __tablename__ = "funnel_events"
    id = Column(Integer, primary_key=True)
    lead_id = Column(String(36), index=True)
    step = Column(String(40), index=True)
    data_json = Column(Text, default="{}")
    created_at = Column(DateTime(timezone=True), default=now)


def init_db():
    Base.metadata.create_all(engine)
