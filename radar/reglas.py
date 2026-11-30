"""Reglas (sin IA) para entender textos sobre fondos: fechas, montos, pertinencia y territorio."""
from __future__ import annotations

import re
import unicodedata
from datetime import date

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
    "ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7,
    "ago": 8, "sep": 9, "sept": 9, "set": 9, "oct": 10, "nov": 11, "dic": 12,
}

REGIONES = {
    # nombre normalizado -> expresiones que la identifican sin ambigüedad
    "arica y parinacota": ["arica y parinacota", "region de arica"],
    "tarapaca": ["tarapaca"],
    "antofagasta": ["antofagasta"],
    "atacama": ["atacama"],
    "coquimbo": ["coquimbo"],
    "valparaiso": ["valparaiso"],
    "metropolitana": ["metropolitana", "gobierno de santiago", "region de santiago",
                      "gobierno regional de santiago"],
    "o'higgins": ["o'higgins", "o´higgins", "ohiggins", "libertador general bernardo"],
    "maule": ["maule"],
    "nuble": ["nuble"],
    "biobio": ["biobio", "bio bio", "bio-bio"],
    "araucania": ["araucania"],
    "los rios": ["los rios"],
    "los lagos": ["los lagos"],
    "aysen": ["aysen", "aisen"],
    "magallanes": ["magallanes"],
}

PALABRAS_COMUNITARIAS = [
    "organizaciones comunitarias", "organizacion comunitaria", "juntas de vecinos",
    "junta de vecinos", "juntas vecinales", "organizaciones territoriales",
    "organizaciones funcionales", "territoriales o funcionales", "territoriales y funcionales",
    "funcionales o territoriales", "19.418", "19418", "uniones comunales", "union comunal",
    "organizaciones sociales", "clubes deportivos", "club deportivo",
    "clubes de adulto mayor", "clubes de adultos mayores", "clubes de personas mayores",
    "centros de padres", "centro de padres", "organizaciones de base",
]
PALABRAS_TERRITORIAL = ["junta de vecinos", "juntas de vecinos", "juntas vecinales", "territorial",
                        "union comunal", "uniones comunales"]
PALABRAS_FUNCIONAL = ["funcional", "club deportivo", "clubes deportivos", "adulto mayor",
                      "adultos mayores", "personas mayores", "centro de padres", "centros de padres",
                      "centros culturales", "centro cultural", "agrupacion", "agrupaciones",
                      "organizaciones juveniles", "comites", "comite "]


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con espacios simples (para comparar textos)."""
    texto = unicodedata.normalize("NFD", texto or "")
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", texto).strip().lower()


def slug(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", normalizar(texto)).strip("-")[:80]


# ----------------------------------------------------------------- fechas
def _fecha_segura(a: int, m: int, d: int) -> date | None:
    try:
        return date(a, m, d)
    except ValueError:
        return None


def fecha_numerica(texto: str) -> date | None:
    """'05/10/2026' o '26-11-2026' (día/mes/año, formato chileno)."""
    m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", texto or "")
    if not m:
        return None
    d, mes, a = (int(x) for x in m.groups())
    if a < 100:
        a += 2000
    return _fecha_segura(a, mes, d)


def fecha_abreviada(texto: str) -> date | None:
    """'23 oct. 26' (formato de la línea de tiempo de fondos.gob.cl)."""
    m = re.search(r"(\d{1,2})\s+([a-záéíóú]{3,10})\.?\s+(\d{2,4})", normalizar(texto))
    if not m or m.group(2) not in MESES:
        return None
    a = int(m.group(3))
    if a < 100:
        a += 2000
    return _fecha_segura(a, MESES[m.group(2)], int(m.group(1)))


_RE_FECHA_LARGA = re.compile(
    r"(\d{1,2})(?:\s+de)?\s+(" + "|".join(sorted({k for k in MESES if len(k) > 3}, key=len, reverse=True))
    + r")(?:,?\s+(?:de|del)?\s*(\d{4}))?"
)
_RE_FECHA_NUM = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
_PISTAS_CIERRE = ("hasta", "cierre", "cierra", "plazo", "vence", "finaliza", "termino", "ultimo dia",
                  "fecha limite", "a mas tardar")


def fechas_en_texto(texto: str, anio_ref: int) -> list[dict]:
    """Busca fechas escritas en español dentro de un texto libre.

    Devuelve [{'fecha': date, 'cierre': bool, 'contexto': str}], donde 'cierre'
    indica que la fecha aparece cerca de palabras como 'hasta' o 'plazo'.
    """
    t = normalizar(texto)
    halladas: dict[date, dict] = {}
    candidatos = []
    for m in _RE_FECHA_LARGA.finditer(t):
        d, mes, a = int(m.group(1)), MESES[m.group(2)], int(m.group(3) or anio_ref)
        candidatos.append((m.start(), m.end(), _fecha_segura(a, mes, d)))
    for m in _RE_FECHA_NUM.finditer(t):
        d, mes, a = (int(x) for x in m.groups())
        candidatos.append((m.start(), m.end(), _fecha_segura(a, mes, d)))
    for ini, fin, f in candidatos:
        if not f or not (2000 < f.year < 2100):
            continue
        antes = t[max(0, ini - 70):ini]
        es_cierre = any(p in antes for p in _PISTAS_CIERRE)
        previo = halladas.get(f)
        if previo is None or (es_cierre and not previo["cierre"]):
            halladas[f] = {"fecha": f, "cierre": es_cierre, "contexto": t[max(0, ini - 70):fin + 20].strip()}
    return sorted(halladas.values(), key=lambda x: x["fecha"])


# ----------------------------------------------------------------- montos
def montos(texto: str) -> tuple[int | None, int | None]:
    """Extrae el mínimo y máximo de montos en pesos ('Entre $1.100.000 hasta $4.000.000')."""
    valores = []
    for m in re.finditer(r"\$\s*([\d.]{4,})", texto or ""):
        try:
            v = int(m.group(1).replace(".", ""))
        except ValueError:
            continue
        if v >= 1000:
            valores.append(v)
    if not valores:
        return None, None
    return min(valores), max(valores)


# ----------------------------------------------------------- pertinencia
def pertinencia(beneficiarios: str, texto: str) -> tuple[str, list[str]]:
    """Clasifica qué tan pertinente es un fondo para organizaciones comunitarias.

    - 'comunitaria': el texto menciona explícitamente juntas de vecinos, org. comunitarias, etc.
    - 'posible': pueden postular organizaciones o personas jurídicas sin fines de lucro.
    - 'otra': orientado a personas naturales, empresas, municipios u otros.
    """
    t = normalizar(texto)
    b = normalizar(beneficiarios)
    tipos = []
    if any(p in t for p in PALABRAS_TERRITORIAL):
        tipos.append("territorial")
    if any(p in t for p in PALABRAS_FUNCIONAL):
        tipos.append("funcional")
    if any(p in t for p in PALABRAS_COMUNITARIAS):
        return "comunitaria", tipos
    if "organizacion" in b or "juridica" in b or "sin fines de lucro" in t:
        return "posible", tipos
    return "otra", tipos


# --------------------------------------------------------------- noticias
_POSITIVAS = {
    "postulacion": 2, "postulaciones": 2, "postular": 2, "postula": 1, "convocatoria": 2,
    "fondo concursable": 2, "fondos concursables": 2, "concurso": 1, "subvencion": 2,
    "bases": 1, "abiertas": 1, "abierta": 1, "plazo": 1, "financiamiento": 1, "fondeve": 2,
    "8%": 1, "fndr": 1, "capacitacion a postulacion": 2,
}
_ORGANIZACIONES = ["organizaciones", "juntas de vecinos", "junta de vecinos", "vecinos", "vecinales",
                   "comunitari", "sociales", "clubes", "agrupaciones", "sin fines de lucro",
                   "fondos concursables", "fondo concursable", "fondeve", "subvencion"]
_EXCLUIR = ["proveer cargo", "planta municipal", "cargo directivo", "concurso publico para",
            "licitacion", "brasil", "lula", "argentina", "peru ", "mexico", "colombia",
            "funcionarios municipales", "jardin infantil", "sala cuna", "ofertas laborales"]
_RESULTADOS = ["adjudic", "entrega", "entrego", "ganador", "beneficiad", "recibe", "reciben", "resultados"]


def puntaje_novedad(titulo: str, cuerpo: str = "") -> int:
    """Puntaje simple: más alto = más probable que sea una convocatoria útil para organizaciones."""
    t = normalizar(titulo)
    todo = f"{t} {normalizar(cuerpo)}"
    if any(x in todo[:600] for x in _EXCLUIR):
        return -10
    if not any(o in todo for o in _ORGANIZACIONES):
        return 0  # si no habla de organizaciones o vecinos, no interesa al radar
    p = 1 + sum(v for k, v in _POSITIVAS.items() if k in t)
    p += sum(v for k, v in _POSITIVAS.items() if k in todo and k not in t) // 2
    if any(r in t for r in _RESULTADOS):
        p -= 2
    return p


def habla_de_fondos(texto: str) -> bool:
    """True si el texto contiene palabras típicas de una convocatoria (postulación, bases, plazo...)."""
    t = normalizar(texto)
    return any(k in t for k in _POSITIVAS)


# ------------------------------------------------------------- territorio
def regiones_mencionadas(texto: str) -> set[str]:
    t = normalizar(texto)
    return {r for r, alias in REGIONES.items() if any(a in t for a in alias)}


def region_configurada(nombre: str) -> str:
    n = normalizar(nombre)
    for r, alias in REGIONES.items():
        if n == r or n in alias or any(a in n for a in alias):
            return r
    return n


def gore_de_otra_region(institucion: str, regiones_ok: set[str]) -> bool:
    """True si la institución es un Gobierno Regional distinto a los configurados."""
    inst = normalizar(institucion)
    if "gobierno regional" not in inst and "gobierno de santiago" not in inst:
        return False
    mencion = regiones_mencionadas(inst)
    return bool(mencion) and not (mencion & regiones_ok)


def municipio_de(institucion: str) -> str | None:
    m = re.search(r"municipalidad\s+(?:de\s+)?(?:la\s+)?(.+)$", normalizar(institucion))
    return m.group(1).strip() if m else None
