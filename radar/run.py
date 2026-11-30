"""Orquestador del Radar de Fondos.

Uso:  python -m radar
Lee config.yml y catalogo.yml, consulta las fuentes y escribe los datos del sitio en docs/.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import ia, reglas, salidas
from .fuentes import fondos_gob, novedades as fuente_novedades

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
DATOS = DOCS / "data"
FICHAS = DATOS / "fichas"
CAMPOS_DETALLE = ("secciones", "cronograma", "enlaces")  # solo van en la ficha individual
DIAS_RETENCION_NOVEDADES = 90


def _hoy_chile() -> date:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Santiago")).date()
    except Exception:  # noqa: BLE001 - sin base de zonas horarias: aproximación UTC-3
        return (datetime.now(timezone.utc) - timedelta(hours=3)).date()


def _leer_json(ruta: Path, defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def _escribir_json(ruta: Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def _sitio_url(config: dict) -> str | None:
    if config.get("sitio_url"):
        return config["sitio_url"].rstrip("/") + "/"
    repo = os.environ.get("GITHUB_REPOSITORY")  # "usuario/repositorio" dentro de GitHub Actions
    if repo and "/" in repo:
        usuario, nombre = repo.split("/", 1)
        if nombre.lower() == f"{usuario.lower()}.github.io":
            return f"https://{usuario.lower()}.github.io/"
        return f"https://{usuario.lower()}.github.io/{nombre}/"
    return None


# ------------------------------------------------------------ fondos.gob.cl
def procesar_fondos_gob(config: dict, previos: dict[str, dict], hoy: date, log) -> list[dict]:
    regiones_ok = {reglas.region_configurada(r) for r in config.get("regiones", [])}
    comunas_ok = {reglas.normalizar(c) for c in config.get("comunas", [])}
    limite = hoy - timedelta(days=30 * int(config.get("meses_historial", 18)))
    previos_por_url = {f["url"]: f for f in previos.values() if f.get("origen") == "fondos.gob.cl"}

    listado, categorias = fondos_gob.listar()
    log(f"fondos.gob.cl: {len(listado)} fondos en {len(categorias)} categorías")

    resultado, fichas_leidas, errores_ficha = [], 0, 0
    for ruta, datos in listado.items():
        cierre = datos.get("fecha_cierre")
        if datos["estado_portal"] == "CERRADO" and (not cierre or cierre < limite):
            continue  # cerrado hace mucho: fuera del historial
        if fondos_gob.en_territorio(datos, "", regiones_ok, comunas_ok) is False:
            continue

        url = fondos_gob.urljoin(fondos_gob.BASE, ruta)
        previo = previos_por_url.get(url)
        estado_portal = fondos_gob.ESTADOS.get(datos["estado_portal"], "cerrado")
        # Se reutiliza la ficha guardada si el fondo sigue cerrado (no cambia), para no recargar el sitio.
        if previo and previo.get("estado") == "cerrado" and estado_portal == "cerrado":
            previo = {**previo, "categorias": sorted(set(previo.get("categorias", [])) | set(datos["categorias"]))}
            resultado.append(previo)
            continue
        try:
            ficha = fondos_gob.leer_ficha(ruta)
            fichas_leidas += 1
        except Exception as e:  # noqa: BLE001
            errores_ficha += 1
            log(f"  ! ficha {ruta}: {e}")
            if previo:
                resultado.append(previo)
                continue
            ficha = {}

        texto_extra = " ".join([ficha.get("descripcion", ""), ficha.get("postulante_detalle", ""),
                                *(s["texto"] for s in ficha.get("secciones", []))])
        if fondos_gob.en_territorio(datos, texto_extra, regiones_ok, comunas_ok) is False:
            continue
        resultado.append(fondos_gob.construir(ruta, datos, ficha, hoy))

    log(f"fondos.gob.cl: {len(resultado)} dentro del territorio e historial "
        f"({fichas_leidas} fichas leídas, {errores_ficha} con error)")
    return resultado


# ---------------------------------------------------------------- catálogo
def procesar_catalogo(memoria_paginas: dict) -> list[dict]:
    try:
        catalogo = yaml.safe_load((RAIZ / "catalogo.yml").read_text(encoding="utf-8")) or []
    except FileNotFoundError:
        return []
    fondos = []
    for p in catalogo:
        secciones = [{"titulo": t, "texto": p[c].strip()} for t, c in
                     (("¿Quiénes pueden postular?", "beneficiarios"), ("Requisitos", "requisitos"),
                      ("¿Cuándo abre?", "periodo_habitual"), ("Contacto", "contacto")) if p.get(c)]
        texto = " ".join(str(p.get(k, "")) for k in ("beneficiarios", "descripcion", "requisitos"))
        pert, tipos = reglas.pertinencia(p.get("beneficiarios", ""), texto)
        pert = p.get("pertinencia", pert)  # el catálogo puede fijarla a mano
        tipos = p.get("tipos_org", tipos)
        vigilancia = [memoria_paginas.get(e["url"], {}).get("cambio")
                      for e in [{"url": p["url"]}, *p.get("enlaces", [])]]
        vigilancia = [v for v in vigilancia if v]
        fondos.append({
            "id": "cat-" + reglas.slug(p["id"]),
            "origen": "catalogo",
            "nombre": p["nombre"],
            "institucion": p.get("institucion", ""),
            "nivel": p.get("nivel", ""),
            "regiones": [reglas.region_configurada(p["region"])] if p.get("region") else [],
            "categorias": p.get("categorias", []),
            "estado": "recurrente",
            "beneficiarios": p.get("beneficiarios", ""),
            "fecha_inicio": None,
            "fecha_cierre": None,
            "cronograma": [],
            "monto_texto": p.get("monto", ""),
            "monto_min": None,
            "monto_max": None,
            "descripcion": " ".join((p.get("descripcion") or "").split()),
            "secciones": secciones,
            "periodo_habitual": " ".join((p.get("periodo_habitual") or "").split()),
            "pertinencia": pert,
            "tipos_org": tipos,
            "url": p["url"],
            "url_postulacion": None,
            "enlaces": p.get("enlaces", []),
            "ultimo_cambio_detectado": max(vigilancia) if vigilancia else None,
        })
    return fondos


# -------------------------------------------------------------------- main
def main() -> int:
    inicio = datetime.now(timezone.utc)
    hoy = _hoy_chile()
    config = yaml.safe_load((RAIZ / "config.yml").read_text(encoding="utf-8")) or {}
    sitio = _sitio_url(config)
    registro: list[str] = []

    def log(msg: str) -> None:
        print(msg, flush=True)
        registro.append(msg)

    previo_fondos = _leer_json(DATOS / "fondos.json", {})
    previos = {f["id"]: _leer_json(FICHAS / f"{f['id']}.json", f) for f in previo_fondos.get("fondos", [])}
    primera_ejecucion = not previos
    previo_nov = _leer_json(DATOS / "novedades.json", {}).get("novedades", [])
    estado_prev = _leer_json(DATOS / "estado.json", {})
    fuentes_estado: dict[str, dict] = {}

    def marcar(nombre: str, ok: bool, detalle: str, cantidad: int | None = None) -> None:
        anterior = estado_prev.get("fuentes", {}).get(nombre, {})
        fuentes_estado[nombre] = {
            "ok": ok, "detalle": detalle, "cantidad": cantidad,
            "revisado": inicio.isoformat(timespec="seconds"),
            "ultimo_exito": inicio.isoformat(timespec="seconds") if ok else anterior.get("ultimo_exito"),
        }

    # 1) fondos.gob.cl
    try:
        fondos = procesar_fondos_gob(config, previos, hoy, log)
        marcar("fondos.gob.cl", True, "Portal Único de Fondos Concursables", len(fondos))
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        fondos = [f for f in previos.values() if f.get("origen") == "fondos.gob.cl"]
        for f in fondos:  # se actualiza el estado según las fechas guardadas
            if f["estado"] != "cerrado" and f.get("fecha_cierre") and f["fecha_cierre"] < hoy.isoformat():
                f["estado"] = "cerrado"
        marcar("fondos.gob.cl", False, f"Error: {e}. Se muestran los datos de la revisión anterior.", len(fondos))

    # 2) Novedades: noticias, WordPress oficiales y páginas vigiladas
    nuevas_nov: list[dict] = []
    dias = int(config.get("dias_noticias", 45))
    for nombre, tarea in (
        ("Google Noticias", lambda: fuente_novedades.google_noticias(config.get("busquedas_noticias", []), dias, hoy)),
        ("Sitios oficiales (WordPress)", lambda: fuente_novedades.wordpress(config.get("sitios_wordpress", []), dias, hoy)),
    ):
        try:
            items, errores = tarea()
            nuevas_nov += items
            marcar(nombre, not errores, "; ".join(errores) or "OK", len(items))
            log(f"{nombre}: {len(items)} novedades relevantes" + (f" ({len(errores)} errores)" if errores else ""))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            marcar(nombre, False, f"Error: {e}")

    memoria = estado_prev.get("paginas", {})
    try:
        items, memoria, errores = fuente_novedades.paginas(config.get("paginas_vigiladas", []), memoria, hoy)
        nuevas_nov += items
        marcar("Páginas vigiladas", not errores, "; ".join(errores) or "OK", len(items))
        log(f"Páginas vigiladas: {len(items)} con cambios relevantes" + (f" ({len(errores)} errores)" if errores else ""))
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        marcar("Páginas vigiladas", False, f"Error: {e}")

    # 3) Catálogo de programas recurrentes
    fondos += procesar_catalogo(memoria)

    ia.enriquecer(fondos, nuevas_nov, config)  # fase 2: no hace nada mientras la IA esté desactivada

    # 4) Unir con lo anterior: fechas de primera aparición, nuevos y cambios de estado
    nuevos, cambios = [], []
    for f in fondos:
        antes = previos.get(f["id"])
        f["primera_vez"] = (antes or {}).get("primera_vez") or hoy.isoformat()
        f["ultima_vez"] = hoy.isoformat()
        if primera_ejecucion or f["estado"] not in ("abierto", "por_abrir") or f["pertinencia"] == "otra":
            continue
        if antes is None:
            nuevos.append(f)
        elif antes.get("estado") != f["estado"]:
            cambios.append((f, antes.get("estado")))

    orden = {"abierto": 0, "por_abrir": 1, "recurrente": 2, "cerrado": 3}
    fondos.sort(key=lambda f: (orden.get(f["estado"], 9),
                               f.get("fecha_cierre") or "9999" if f["estado"] != "cerrado" else "",
                               f["nombre"]))
    # En cerrados, los más recientes primero
    abiertos = [f for f in fondos if f["estado"] != "cerrado"]
    cerrados = sorted([f for f in fondos if f["estado"] == "cerrado"],
                      key=lambda f: f.get("fecha_cierre") or "", reverse=True)
    fondos = abiertos + cerrados

    vistos_ids = {n["id"] for n in previo_nov}
    vistos_titulos = {reglas.normalizar(n["titulo"]) for n in previo_nov}
    limite_nov = (hoy - timedelta(days=DIAS_RETENCION_NOVEDADES)).isoformat()
    novedades_alerta = []
    combinadas = {n["id"]: n for n in previo_nov if n["fecha"] >= limite_nov}
    for n in nuevas_nov:
        clave = reglas.normalizar(n["titulo"])
        if n["id"] in vistos_ids or (clave in vistos_titulos and n["tipo"] != "cambio_pagina"):
            continue
        n["detectado"] = hoy.isoformat()
        combinadas[n["id"]] = n
        vistos_titulos.add(clave)
        if not primera_ejecucion:
            novedades_alerta.append(n)
    lista_nov = sorted(combinadas.values(), key=lambda n: (n["fecha"], n.get("puntaje", 0)), reverse=True)

    # 5) Escribir resultados
    ahora = datetime.now(timezone.utc)
    meta = {"actualizado": ahora.isoformat(timespec="seconds"), "hoy": hoy.isoformat(),
            "regiones": config.get("regiones", []), "comunas": config.get("comunas", [])}
    indice = [{k: v for k, v in f.items() if k not in CAMPOS_DETALLE} for f in fondos]
    _escribir_json(DATOS / "fondos.json", {**meta, "fondos": indice})
    FICHAS.mkdir(parents=True, exist_ok=True)
    ids = set()
    for f in fondos:
        ids.add(f["id"])
        _escribir_json(FICHAS / f"{f['id']}.json", f)
    for archivo in FICHAS.glob("*.json"):  # fichas de fondos que ya salieron del radar
        if archivo.stem not in ids:
            archivo.unlink()
    _escribir_json(DATOS / "novedades.json", {**meta, "novedades": lista_nov})
    _escribir_json(DATOS / "estado.json", {"actualizado": meta["actualizado"], "fuentes": fuentes_estado,
                                           "paginas": memoria, "registro": registro[-50:]})
    (DOCS / "feed.xml").write_text(salidas.rss(fondos, lista_nov, sitio, ahora), encoding="utf-8")
    (DOCS / "calendario.ics").write_text(salidas.ics(fondos, lista_nov, sitio, ahora), encoding="utf-8", newline="")

    alerta = salidas.resumen_alerta(nuevos, cambios, novedades_alerta, sitio)
    ruta_alerta = Path(os.environ.get("RADAR_ALERTA", RAIZ / "alerta.md"))
    if alerta:
        ruta_alerta.write_text(alerta, encoding="utf-8")
    elif ruta_alerta.exists():
        ruta_alerta.unlink()

    vigentes = sum(1 for f in fondos if f["estado"] in ("abierto", "por_abrir"))
    log(f"Listo: {len(fondos)} fondos ({vigentes} abiertos o por abrir), {len(lista_nov)} novedades. "
        f"Nuevos: {len(nuevos)}, cambios: {len(cambios)}, novedades nuevas: {len(novedades_alerta)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
