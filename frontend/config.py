from __future__ import annotations

import os

API_URL = "http://127.0.0.1:8000"

API_URL_PRODUCCION = "http://146.83.198.35:1650"

USAR_PRODUCCION = False

def api_base_url() -> str:
    desde_entorno = os.getenv("ASHUN_API_URL")
    if desde_entorno:
        return desde_entorno.rstrip("/")

    if USAR_PRODUCCION:
        return API_URL_PRODUCCION.rstrip("/")

    return API_URL.rstrip("/")


