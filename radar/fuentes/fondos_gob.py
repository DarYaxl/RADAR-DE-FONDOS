"""Fuente principal: Portal Único de Fondos Concursables del Estado (fondos.gob.cl)."""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from .. import reglas
from ..red import sopa

BASE = "https://www.fondos.gob.cl/"
ESTADOS = {"ABIERTO": "abierto", "POR ABRIR": "por_abrir", "CERRADO": "cerrado"}


def _texto(nodo: Tag | None, sep: str = " ") -> str:
    return nodo.get_text(sep, strip=True) if nodo else ""


# ------------------------------------------------------------ listado
def _leer_tarjeta(a: Tag) -> dict | None:
    tarjeta = a.find(class_="card")
    if not tarjeta:
        return None
    titular = tarjeta.find(class_="titular")
    insignia = tarjeta.find(class_="badge")
    spans = titular.select(".d-flex span") if titular else []
    datos = {
        "ruta": a["href"],
        "estado_portal": _texto(insignia).upper(),
        "nivel": _texto(spans[1]) if len(spans) > 1 else "",
        "institucion": _texto(tarjeta.find("small")),
        "nombre": _texto(tarjeta.find("h6")),
        "beneficiarios": "",
        "fecha_inicio": None,
        "fecha_cierre": None,
        "monto_texto": "",
    }
    for etiqueta in tarjeta.find_all("b"):
        nombre = _texto(etiqueta).rstrip(":").lower()
        valor = etiqueta.find_parent("span").find_next_sibling("p") if etiqueta.find_parent("span") else None
        valor_txt = _texto(valor)
        if nombre.startswith("beneficiarios"):
            datos["beneficiarios"] = valor_txt
        elif nombre.startswith("fechas"):
            partes = re.split(r"\|", valor_txt)
            for p in partes:
                f = reglas.fecha_numerica(p)
                if "inicio" in p.lower():
                    datos["fecha_inicio"] = f
                elif "fin" in p.lower():
                    datos["fecha_cierre"] = f
        elif nombre.startswith("montos"):
            datos["monto_texto"] = valor_txt
    return datos


def listar() -> tuple[dict[str, dict], list[str]]:
    """Recorre la portada y todas las categorías. Devuelve {ruta: datos} y la lista de categorías."""
    portada = sopa(BASE)
    categorias = []
    for a in portada.find_all("a", href=True):
        if "/searchernew/" in a["href"]:
            nombre = re.sub(r"\s*\d+\s+fondos?.*$", "", _texto(a)).strip()
            categorias.append((nombre, urljoin(BASE, a["href"])))

    fondos: dict[str, dict] = {}

    def agregar(a: Tag, categoria: str | None) -> None:
        datos = _leer_tarjeta(a)
        if not datos:
            return
        actual = fondos.setdefault(datos["ruta"], {**datos, "categorias": []})
        if categoria and categoria not in actual["categorias"]:
            actual["categorias"].append(categoria)

    for a in portada.find_all("a", href=True):
        if "/ficha/" in a["href"]:
            agregar(a, None)
    for nombre, url in categorias:
        pagina = sopa(url)
        for a in pagina.find_all("a", href=True):
            if "/ficha/" in a["href"]:
                agregar(a, nombre)
    return fondos, [c for c, _ in categorias]


# ------------------------------------------------------------ ficha
def _bloques(nodo: Tag) -> str:
    """Convierte un trozo de HTML en texto simple conservando párrafos, viñetas y enlaces."""
    for a in nodo.find_all("a", href=True):
        href = a["href"].strip()
        texto = _texto(a)
        if href.startswith("http") and href.rstrip("/") not in texto:
            a.replace_with(f"{texto} ({href})" if texto else href)
    def limpio(el: Tag) -> str:
        return re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()

    lineas = []
    for el in nodo.find_all(["p", "li", "h4", "h5", "tr"]):
        if el.name == "tr":
            celdas = [limpio(c) for c in el.find_all(["td", "th"])]
            celdas = [c for c in celdas if c]
            if celdas:
                lineas.append(" — ".join(celdas))
            continue
        if el.find(["p", "li"]) or el.find_parent("tr"):
            continue
        t = limpio(el)
        if t:
            lineas.append(("• " if el.name == "li" else "") + t)
    if not lineas:
        lineas = [limpio(nodo)]
    return "\n".join(lineas)


def leer_ficha(ruta: str) -> dict:
    url = urljoin(BASE, ruta)
    s = sopa(url)
    ficha: dict = {"url": url, "secciones": [], "cronograma": [], "enlaces": []}

    h1 = s.find("h1")
    if h1:
        ficha["nombre"] = _texto(h1)
        p = h1.find_next_sibling("p")
        ficha["descripcion"] = _texto(p)
        bloque = h1.find_parent("div")
        for small in (bloque.find_all("small") if bloque else []):
            etiqueta = _texto(small).rstrip(":").lower()
            valor = _texto(small.find_next("span"))
            if etiqueta.startswith("alcance"):
                ficha["nivel"] = valor
            elif etiqueta.startswith("categor"):
                ficha["categoria_principal"] = valor
            elif etiqueta.startswith("invita"):
                ficha["institucion"] = valor

    # Línea de tiempo: "23 oct. 26" + "Fecha de cierre de postulaciones"
    linea = s.find(id="lineatiempo")
    if linea:
        for col in linea.find_all("div", class_="mb-3"):
            f = reglas.fecha_abreviada(_texto(col.find("span")))
            hito = _texto(col.find("p"))
            if f and hito:
                ficha["cronograma"].append({"fecha": f.isoformat(), "hito": hito})
                h = hito.lower()
                if "cierre" in h and "postula" in h:
                    ficha["fecha_cierre"] = f
                elif "inicio" in h and "postula" in h:
                    ficha["fecha_inicio"] = f

    # Detalles (modalidad, tipo de postulante, financiamiento)
    for i, clave in ((1, "modalidad"), (2, "postulante_detalle"), (3, "financiamiento_detalle")):
        nodo = s.find(id=f"flush-collapse0{i}")
        if nodo:
            ficha[clave] = _bloques(nodo)

    # Pestañas: requisitos, documentación, criterios, bases, consultas
    for panel in s.select("#pills-tabContent .tab-pane"):
        titulo = _texto(panel.find("h3"))
        if panel.find("h3"):
            panel.find("h3").decompose()
        cuerpo = _bloques(panel)
        if titulo and cuerpo:
            ficha["secciones"].append({"titulo": titulo, "texto": cuerpo})

    # Botón "Ir a la postulación"
    boton = s.find("a", class_="btn-postular", href=True)
    if boton and boton["href"].startswith("http"):
        ficha["url_postulacion"] = boton["href"]

    vistos = set()
    for a in s.select("#pills-tabContent a[href], #detalles-collap a[href]"):
        href = a["href"].strip()
        clave = href.lower().rstrip("/")
        if href.startswith("http") and clave not in vistos and "fondos.gob.cl" not in clave:
            vistos.add(clave)
            ficha["enlaces"].append({"texto": _texto(a) or href, "url": href})
    return ficha


# -------------------------------------------------- filtro territorial
def en_territorio(datos: dict, texto_extra: str, regiones_ok: set[str], comunas_ok: set[str]) -> bool | None:
    """True = incluir, False = excluir, None = no se sabe aún (falta leer la ficha)."""
    nivel = reglas.normalizar(datos.get("nivel", ""))
    inst = datos.get("institucion", "")
    titulo = datos.get("nombre", "")

    muni = reglas.municipio_de(inst)
    if muni or nivel == "comunal":
        objetivo = reglas.normalizar(f"{inst} {titulo}")
        return any(c in objetivo for c in comunas_ok)

    if reglas.gore_de_otra_region(inst, regiones_ok):
        return False

    if nivel in ("regional", "provincial"):
        mencion = reglas.regiones_mencionadas(f"{inst} {titulo} {texto_extra}")
        if mencion & regiones_ok:
            return True
        if mencion:
            return False
        return None if not texto_extra else True  # sin región identificable: se incluye

    # Nacional / Internacional: se excluye solo si el título se refiere a otra región puntual
    mencion = reglas.regiones_mencionadas(titulo)
    if mencion and not (mencion & regiones_ok) and "region de" in reglas.normalizar(titulo):
        return False
    return True


def construir(ruta: str, datos: dict, ficha: dict, hoy: date) -> dict:
    """Une datos del listado y de la ficha en el formato común del radar."""
    inicio = ficha.get("fecha_inicio") or datos.get("fecha_inicio")
    cierre = ficha.get("fecha_cierre") or datos.get("fecha_cierre")
    estado = ESTADOS.get(datos.get("estado_portal", ""), "cerrado")
    if estado != "cerrado" and cierre and cierre < hoy:
        estado = "cerrado"
    if estado == "por_abrir" and inicio and inicio <= hoy and (not cierre or cierre >= hoy):
        estado = "abierto"

    monto_texto = datos.get("monto_texto") or ""
    mmin, mmax = reglas.montos(f"{monto_texto} {ficha.get('financiamiento_detalle', '')}")
    texto_completo = " ".join([
        datos.get("beneficiarios", ""), ficha.get("descripcion", ""), ficha.get("postulante_detalle", ""),
        *(s["texto"] for s in ficha.get("secciones", [])),
    ])
    pert, tipos = reglas.pertinencia(datos.get("beneficiarios", ""), texto_completo)
    regiones = sorted(reglas.regiones_mencionadas(f"{datos.get('institucion', '')} {datos.get('nombre', '')}"))

    secciones = []
    if ficha.get("postulante_detalle"):
        secciones.append({"titulo": "¿Quiénes pueden postular?", "texto": ficha["postulante_detalle"]})
    if ficha.get("financiamiento_detalle"):
        secciones.append({"titulo": "Financiamiento", "texto": ficha["financiamiento_detalle"]})
    if ficha.get("modalidad"):
        secciones.append({"titulo": "Modalidad de postulación", "texto": ficha["modalidad"]})
    secciones += ficha.get("secciones", [])

    partes = ruta.strip("/").split("/")
    return {
        "id": "fg-" + reglas.slug("-".join(partes[1:])),
        "origen": "fondos.gob.cl",
        "nombre": ficha.get("nombre") or datos.get("nombre"),
        "institucion": datos.get("institucion") or ficha.get("institucion", ""),
        "nivel": datos.get("nivel") or ficha.get("nivel", ""),
        "regiones": regiones,
        "categorias": datos.get("categorias") or ([ficha["categoria_principal"]] if ficha.get("categoria_principal") else []),
        "estado": estado,
        "beneficiarios": datos.get("beneficiarios", ""),
        "fecha_inicio": inicio.isoformat() if inicio else None,
        "fecha_cierre": cierre.isoformat() if cierre else None,
        "cronograma": ficha.get("cronograma", []),
        "monto_texto": monto_texto,
        "monto_min": mmin,
        "monto_max": mmax,
        "descripcion": ficha.get("descripcion", ""),
        "secciones": secciones,
        "pertinencia": pert,
        "tipos_org": tipos,
        "url": ficha.get("url") or urljoin(BASE, ruta),
        "url_postulacion": ficha.get("url_postulacion"),
        "enlaces": ficha.get("enlaces", []),
    }
