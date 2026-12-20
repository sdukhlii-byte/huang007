"""Crea en Whop todos los productos de config.PRODUCTS con su variante (plan) y muestra las líneas
WHOP_PLAN_* para pegar en las variables de entorno de Railway.

Uso:
  WHOP_API_KEY=... WHOP_ACCOUNT_ID=biz_... python scripts/create_whop_products.py
  (añade --dry-run para ver qué se crearía sin llamar a la API)

Para el entorno de pruebas (sandbox.whop.com), con una clave y una cuenta de sandbox:
  WHOP_API_BASE=https://sandbox-api.whop.com/api/v1 WHOP_API_KEY=... WHOP_ACCOUNT_ID=biz_... \
      python scripts/create_whop_products.py

Endpoints (SDK oficial whop-sdk 2.8): POST /products {title, account_id, description, visibility}
y POST /variants {product_id, title, billing_type="one_time", initial_price, currency="usd", visibility}.
Revisa los productos en el panel de Whop después de crearlos (imagen, descripción, entrega).
"""
import os
import sys
import uuid

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402

API = config.WHOP_API_BASE


def post(path, body):
    r = requests.post(f"{API}/{path}", json=body, timeout=30, headers={
        "Authorization": f"Bearer {config.WHOP_API_KEY}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid.uuid4()),
    })
    if r.status_code >= 400:
        raise SystemExit(f"Error {r.status_code} en {path}: {r.text[:400]}")
    return r.json()


def main():
    dry = "--dry-run" in sys.argv
    if not dry and not (config.WHOP_API_KEY and config.WHOP_ACCOUNT_ID):
        raise SystemExit("Faltan WHOP_API_KEY y WHOP_ACCOUNT_ID")
    lines = []
    for key, p in config.PRODUCTS.items():
        if config.whop_plan_id(key):
            print(f"{key}: ya configurado ({config.whop_plan_id(key)}), se omite")
            continue
        if dry:
            print(f"[dry-run] producto «{p['name']}» con variante única de ${p['price']:.2f}")
            continue
        product = post("products", {"title": p["name"], "account_id": config.WHOP_ACCOUNT_ID,
                                    "description": f"{config.BRAND}: {p['name']}", "visibility": "hidden"})
        body = {"product_id": product["id"], "account_id": config.WHOP_ACCOUNT_ID, "title": p["short"],
                "currency": "usd", "visibility": "visible"}
        if p.get("recurring"):  # suscripción: se cobra el precio cada 30 días
            body.update({"billing_type": "renewal", "renewal_price": p["price"], "billing_period": 30})
        else:
            body.update({"billing_type": "one_time", "initial_price": p["price"]})
        variant = post("variants", body)
        lines.append(f"WHOP_PLAN_{key.upper()}={variant['id']}")
        print(f"{key}: producto {product['id']}, plan {variant['id']}")
    if lines:
        print("\nPega esto en Railway → Variables:\n" + "\n".join(lines))


if __name__ == "__main__":
    main()
