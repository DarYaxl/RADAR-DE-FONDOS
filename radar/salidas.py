"""Archivos que produce el radar: RSS, calendario ICS y resumen de novedades para avisos."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

ESTADO_TXT = {"abierto": "Abierto", "por_abrir": "Por abrir", "cerrado": "Cerrado", "recurrente": "Recurrente"}


def _fecha_txt(iso: str | None) -> str:
    if not iso:
        return "sin fecha"
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def enlace_ficha(fondo: dict, sitio: str | None) -> str:
    return f"{sitio}fondo.html?id={fondo['id']}" if sitio else fondo["url"]


# --------------------------------------------------------------------- RSS
def rss(fondos: list[dict], novedades: list[dict], sitio: str | None, ahora: datetime) -> str:
    items = []
    vigentes = [f for f in fondos if f["estado"] in ("abierto", "por_abrir") and f["pertinencia"] != "otra"]
    for f in sorted(vigentes, key=lambda x: x.get("primera_vez") or "", reverse=True):
        cuando = datetime.fromisoformat(f.get("primera_vez") or ahora.date().isoformat()).replace(tzinfo=timezone.utc)
        titulo = f"[{ESTADO_TXT[f['estado']]}] {f['nombre']} — cierra {_fecha_txt(f.get('fecha_cierre'))}"
        desc = f"{f['institucion']} · {f['nivel']}. {f.get('monto_texto') or ''} {f.get('descripcion') or ''}"
        items.append((cuando, titulo, enlace_ficha(f, sitio), desc, f["id"]))
    for n in novedades[:30]:
        cuando = datetime.fromisoformat(n["fecha"]).replace(tzinfo=timezone.utc)
        items.append((cuando, f"[Novedad] {n['titulo']}", n["url"], f"{n['fuente']}. {n.get('extracto', '')}", n["id"]))
    items.sort(key=lambda x: x[0], reverse=True)

    cuerpo = "\n".join(
        f"""    <item>
      <title>{escape(t)}</title>
      <link>{escape(u)}</link>
      <guid isPermaLink="false">{escape(g)}</guid>
      <pubDate>{format_datetime(c)}</pubDate>
      <description>{escape(d.strip()[:600])}</description>
    </item>""" for c, t, u, d, g in items)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Radar de Fondos del Estado</title>
    <link>{escape(sitio or 'https://www.fondos.gob.cl/')}</link>
    <description>Fondos concursables para organizaciones comunitarias en Chile</description>
    <language>es-cl</language>
    <lastBuildDate>{format_datetime(ahora)}</lastBuildDate>
{cuerpo}
  </channel>
</rss>
"""


# --------------------------------------------------------------------- ICS
def _ics_txt(texto: str) -> str:
    return (texto or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _plegar(linea: str) -> str:
    """Las líneas ICS no deben superar 75 octetos: se pliegan con salto + espacio."""
    salida, actual = [], ""
    for c in linea:
        if len((actual + c).encode("utf-8")) > 73:
            salida.append(actual)
            actual = " "
        actual += c
    salida.append(actual)
    return "\r\n".join(salida)


def ics(fondos: list[dict], novedades: list[dict], sitio: str | None, ahora: datetime) -> str:
    sello = ahora.strftime("%Y%m%dT%H%M%SZ")
    eventos = []

    def evento(uid: str, dia: str, resumen: str, descripcion: str, url: str) -> None:
        d = date.fromisoformat(dia)
        eventos.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}@radar-fondos",
            f"DTSTAMP:{sello}",
            f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{(d + timedelta(days=1)).strftime('%Y%m%d')}",
            f"SUMMARY:{_ics_txt(resumen)}",
            f"DESCRIPTION:{_ics_txt(descripcion)}",
            f"URL:{url}",
            "END:VEVENT",
        ])

    for f in fondos:
        if f["estado"] not in ("abierto", "por_abrir") or f["pertinencia"] == "otra":
            continue
        url = enlace_ficha(f, sitio)
        if f.get("fecha_cierre"):
            evento(f"cierre-{f['id']}", f["fecha_cierre"], f"Cierra: {f['nombre']}",
                   f"{f['institucion']}\n{f.get('monto_texto') or ''}\n{url}", url)
        if f["estado"] == "por_abrir" and f.get("fecha_inicio"):
            evento(f"inicio-{f['id']}", f["fecha_inicio"], f"Abre: {f['nombre']}",
                   f"{f['institucion']}\n{url}", url)
    for n in novedades:
        if n.get("cierre_detectado") and n["cierre_detectado"] >= ahora.date().isoformat():
            evento(f"nov-{n['id']}", n["cierre_detectado"], f"Posible cierre (verificar): {n['titulo']}",
                   f"Fecha detectada automáticamente en: {n['fuente']}\n{n['url']}", n["url"])

    lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Radar de Fondos//ES", "CALSCALE:GREGORIAN",
              "METHOD:PUBLISH", "X-WR-CALNAME:Radar de Fondos – cierres", "X-WR-TIMEZONE:America/Santiago",
              *eventos, "END:VCALENDAR"]
    return "\r\n".join(_plegar(l) for l in lineas) + "\r\n"


# ------------------------------------------------------- resumen de avisos
def resumen_alerta(nuevos: list[dict], cambios: list[tuple[dict, str]], novedades: list[dict],
                   sitio: str | None) -> str:
    if not (nuevos or cambios or novedades):
        return ""
    partes = ["Este es un aviso automático del **Radar de Fondos**.\n"]
    if nuevos:
        partes.append("## 🆕 Fondos nuevos\n")
        for f in nuevos:
            partes.append(f"- **[{f['nombre']}]({enlace_ficha(f, sitio)})** — {f['institucion']} · "
                          f"{ESTADO_TXT[f['estado']]} · cierra {_fecha_txt(f.get('fecha_cierre'))}"
                          + (f" · {f['monto_texto']}" if f.get("monto_texto") else ""))
    if cambios:
        partes.append("\n## 🔔 Cambios de estado\n")
        for f, antes in cambios:
            partes.append(f"- **[{f['nombre']}]({enlace_ficha(f, sitio)})**: "
                          f"{ESTADO_TXT.get(antes, antes)} → **{ESTADO_TXT[f['estado']]}**")
    if novedades:
        partes.append("\n## 📰 Novedades detectadas (verificar en la fuente)\n")
        for n in novedades:
            extra = f" · posible cierre {_fecha_txt(n['cierre_detectado'])}" if n.get("cierre_detectado") else ""
            partes.append(f"- [{n['titulo']}]({n['url']}) — {n['fuente']}{extra}")
    if sitio:
        partes.append(f"\n👉 Ver todo en el radar: {sitio}")
    return "\n".join(partes) + "\n"
