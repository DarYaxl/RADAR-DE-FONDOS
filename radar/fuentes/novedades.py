"""Fuentes de 'novedades': noticias (Google Noticias), sitios WordPress oficiales y páginas vigiladas."""
from __future__ import annotations

import hashlib
import html
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from bs4 import BeautifulSoup

from .. import reglas
from ..red import obtener, sopa

PUNTAJE_MINIMO = 3


def _id(*partes: str) -> str:
    return hashlib.sha1("|".join(partes).encode("utf-8")).hexdigest()[:12]


def _cierre_detectado(texto: str, publicado: date) -> str | None:
    """Primera fecha futura que aparece junto a palabras como 'hasta' o 'plazo'."""
    for f in reglas.fechas_en_texto(texto, publicado.year):
        if f["cierre"] and f["fecha"] >= publicado:
            return f["fecha"].isoformat()
    return None


def _extracto(texto: str, largo: int = 280) -> str:
    texto = re.sub(r"\s+", " ", texto or "").strip()
    return texto if len(texto) <= largo else texto[:largo].rsplit(" ", 1)[0] + "…"


# ------------------------------------------------------ Google Noticias
def google_noticias(busquedas: list[str], dias: int, hoy: date) -> tuple[list[dict], list[str]]:
    salida, errores = [], []
    for q in busquedas:
        try:
            r = obtener("https://news.google.com/rss/search",
                        params={"q": f"{q} when:{dias}d", "hl": "es-419", "gl": "CL", "ceid": "CL:es-419"})
        except Exception as e:  # noqa: BLE001
            errores.append(f"Búsqueda «{q}»: {e}")
            continue
        raiz = ET.fromstring(r.content)
        for item in raiz.findall(".//item"):
            titulo = item.findtext("title") or ""
            fuente = item.findtext("source") or ""
            if fuente and titulo.endswith(" - " + fuente):
                titulo = titulo[: -len(" - " + fuente)]
            try:
                publicado = parsedate_to_datetime(item.findtext("pubDate")).date()
            except (TypeError, ValueError):
                publicado = hoy
            if (hoy - publicado).days > dias:
                continue
            descripcion = BeautifulSoup(item.findtext("description") or "", "html.parser").get_text(" ")
            puntaje = reglas.puntaje_novedad(titulo, descripcion)
            if puntaje < PUNTAJE_MINIMO:
                continue
            salida.append({
                "id": "n-" + _id(reglas.normalizar(titulo)),
                "tipo": "noticia",
                "titulo": titulo.strip(),
                "url": item.findtext("link"),
                "fecha": publicado.isoformat(),
                "fuente": fuente,
                "nivel": "",
                "extracto": "",
                "cierre_detectado": _cierre_detectado(titulo, publicado),
                "puntaje": puntaje,
            })
    return salida, errores


# --------------------------------------------------- WordPress oficiales
def wordpress(sitios: list[dict], dias: int, hoy: date) -> tuple[list[dict], list[str]]:
    salida, errores = [], []
    desde = (datetime.now(timezone.utc) - timedelta(days=dias)).strftime("%Y-%m-%dT00:00:00")
    for sitio in sitios:
        try:
            r = obtener(sitio["url"].rstrip("/") + "/wp-json/wp/v2/posts",
                        params={"per_page": 50, "after": desde, "_fields": "date,link,title,excerpt,content"})
        except Exception as e:  # noqa: BLE001
            errores.append(f"{sitio['nombre']}: {e}")
            continue
        for post in r.json():
            titulo = html.unescape(BeautifulSoup(post["title"]["rendered"], "html.parser").get_text(" "))
            cuerpo = BeautifulSoup(post.get("content", {}).get("rendered", ""), "html.parser").get_text(" ")
            resumen = BeautifulSoup(post.get("excerpt", {}).get("rendered", ""), "html.parser").get_text(" ")
            puntaje = reglas.puntaje_novedad(titulo, cuerpo)
            if puntaje < PUNTAJE_MINIMO:
                continue
            publicado = date.fromisoformat(post["date"][:10])
            salida.append({
                "id": "w-" + _id(post["link"]),
                "tipo": "oficial",
                "titulo": titulo.strip(),
                "url": post["link"],
                "fecha": publicado.isoformat(),
                "fuente": sitio["nombre"],
                "nivel": sitio.get("nivel", ""),
                "extracto": _extracto(html.unescape(resumen or cuerpo)),
                "cierre_detectado": _cierre_detectado(cuerpo, publicado),
                "puntaje": puntaje,
            })
    return salida, errores


# ------------------------------------------------------ páginas vigiladas
def _lineas_pagina(url: str) -> list[str]:
    s = sopa(url)
    for t in s(["script", "style", "noscript", "nav", "header", "footer", "form", "iframe", "svg"]):
        t.decompose()
    lineas = []
    for linea in s.get_text("\n").split("\n"):
        linea = re.sub(r"\s+", " ", linea).strip()
        if len(linea) >= 25:  # ignora menús y botones cortos
            lineas.append(linea)
    return lineas


def _huella(linea: str) -> str:
    return hashlib.sha1(reglas.normalizar(linea).encode("utf-8")).hexdigest()[:10]


def paginas(vigiladas: list[dict], memoria: dict, hoy: date) -> tuple[list[dict], dict, list[str]]:
    """Compara cada página con la versión anterior y reporta las líneas nuevas relevantes.

    'memoria' guarda, por URL, las huellas de las líneas vistas la última vez.
    """
    salida, nueva_memoria, errores = [], {}, []
    for pag in vigiladas:
        url = pag["url"]
        anterior = memoria.get(url)
        try:
            lineas = _lineas_pagina(url)
        except Exception as e:  # noqa: BLE001
            errores.append(f"{pag['nombre']}: {e}")
            if anterior:
                nueva_memoria[url] = anterior
            continue
        huellas = [_huella(l) for l in lineas]
        nueva_memoria[url] = {"huellas": huellas, "revisado": hoy.isoformat(),
                              "cambio": (anterior or {}).get("cambio")}
        if anterior is None:
            continue  # primera vez: solo se memoriza
        vistas = set(anterior.get("huellas", []))
        nuevas = [l for l, h in zip(lineas, huellas) if h not in vistas]
        relevantes = [l for l in nuevas
                      if reglas.habla_de_fondos(l) or reglas.fechas_en_texto(l, hoy.year)]
        if not relevantes:
            continue
        nueva_memoria[url]["cambio"] = hoy.isoformat()
        texto = " ".join(relevantes)
        salida.append({
            "id": "p-" + _id(url, hoy.isoformat()),
            "tipo": "cambio_pagina",
            "titulo": f"Cambios en: {pag['nombre']}",
            "url": url,
            "fecha": hoy.isoformat(),
            "fuente": pag["nombre"],
            "nivel": pag.get("nivel", ""),
            "extracto": _extracto(" · ".join(relevantes[:5]), 400),
            "cierre_detectado": _cierre_detectado(texto, hoy),
            "puntaje": PUNTAJE_MINIMO,
        })
    return salida, nueva_memoria, errores
