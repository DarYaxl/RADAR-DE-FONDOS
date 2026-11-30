"""Descargas web respetuosas: identifica al robot, reintenta y espera entre peticiones."""
from __future__ import annotations

import time
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (compatible; RadarFondosBot/1.0; "
    "proyecto ciudadano sin fines de lucro)"
)
PAUSA_POR_SITIO = 1.0  # segundos entre peticiones al mismo sitio
_ultimo_acceso: dict[str, float] = {}

_sesion = requests.Session()
_sesion.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "es-CL,es;q=0.9"})


def _esperar_turno(url: str) -> None:
    host = urlparse(url).netloc
    espera = PAUSA_POR_SITIO - (time.monotonic() - _ultimo_acceso.get(host, 0))
    if espera > 0:
        time.sleep(espera)
    _ultimo_acceso[host] = time.monotonic()


def obtener(url: str, params: dict | None = None, intentos: int = 3, timeout: int = 40) -> requests.Response:
    """GET con reintentos. Lanza excepción si falla todas las veces."""
    ultimo_error: Exception | None = None
    for n in range(intentos):
        _esperar_turno(url)
        try:
            r = _sesion.get(url, params=params, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            ultimo_error = e
            time.sleep(2 * (n + 1))
    raise RuntimeError(f"No se pudo descargar {url}: {ultimo_error}")


def sopa(url: str, params: dict | None = None) -> BeautifulSoup:
    """Descarga una página y la entrega como árbol HTML (detecta la codificación sola)."""
    r = obtener(url, params=params)
    return BeautifulSoup(r.content, "html.parser")
