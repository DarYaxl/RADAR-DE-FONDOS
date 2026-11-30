/* Utilidades compartidas por las páginas del Radar de Fondos. */
(function () {
  "use strict";

  const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
    "septiembre", "octubre", "noviembre", "diciembre"];
  const MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const ESTADOS = { abierto: "Abierto", por_abrir: "Por abrir", cerrado: "Cerrado", recurrente: "Recurrente" };
  const DIA_MS = 86400000;

  /** Fecha de hoy (medianoche local). */
  function hoy() {
    const d = new Date();
    return new Date(d.getFullYear(), d.getMonth(), d.getDate());
  }

  /** "2026-12-15" -> Date local (sin desfase de zona horaria). */
  function fecha(iso) {
    if (!iso) return null;
    const [a, m, d] = iso.split("-").map(Number);
    return new Date(a, m - 1, d);
  }

  function isoDe(d) {
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function fechaLarga(iso) {
    const d = fecha(iso);
    return d ? `${d.getDate()} de ${MESES[d.getMonth()]} de ${d.getFullYear()}` : "Sin fecha";
  }

  function fechaCorta(iso) {
    const d = fecha(iso);
    return d ? `${d.getDate()} ${MESES_CORTOS[d.getMonth()]} ${d.getFullYear()}` : "—";
  }

  function diasHasta(iso) {
    const d = fecha(iso);
    return d ? Math.round((d - hoy()) / DIA_MS) : null;
  }

  /** Estado corregido con la fecha del navegador (por si los datos tienen unas horas). */
  function estadoReal(f) {
    if ((f.estado === "abierto" || f.estado === "por_abrir") && f.fecha_cierre && diasHasta(f.fecha_cierre) < 0) return "cerrado";
    if (f.estado === "por_abrir" && f.fecha_inicio && diasHasta(f.fecha_inicio) <= 0) return "abierto";
    return f.estado;
  }

  function escapar(t) {
    return String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  /** Solo permite enlaces http(s) para evitar inyecciones. */
  function urlSegura(u) {
    try {
      const url = new URL(u, location.href);
      return url.protocol === "http:" || url.protocol === "https:" ? url.href : "#";
    } catch (e) {
      return "#";
    }
  }

  /** Escapa un texto y convierte las direcciones web en enlaces. */
  function enlazar(texto) {
    return escapar(texto).replace(/(https?:\/\/[^\s<)]+[^\s<).,;:])/g,
      (u) => `<a href="${urlSegura(u.replace(/&amp;/g, "&"))}" target="_blank" rel="noopener">${u}</a>`);
  }

  /** Texto con saltos de línea y viñetas "• " -> párrafos y listas HTML. */
  function textoAHtml(texto) {
    const lineas = String(texto || "").split("\n").map((l) => l.trim()).filter(Boolean);
    let html = "", enLista = false;
    for (const l of lineas) {
      if (l.startsWith("• ")) {
        if (!enLista) { html += "<ul>"; enLista = true; }
        html += `<li>${enlazar(l.slice(2))}</li>`;
      } else {
        if (enLista) { html += "</ul>"; enLista = false; }
        html += `<p>${enlazar(l)}</p>`;
      }
    }
    return html + (enLista ? "</ul>" : "");
  }

  function pesos(n) {
    return n == null ? "" : "$" + Number(n).toLocaleString("es-CL");
  }

  function monto(f) {
    if (f.monto_min && f.monto_max && f.monto_min !== f.monto_max) return `${pesos(f.monto_min)} a ${pesos(f.monto_max)}`;
    if (f.monto_max) return `Hasta ${pesos(f.monto_max)}`;
    return f.monto_texto || "";
  }

  function etiquetaEstado(estado) {
    return `<span class="etiqueta ${estado}">${ESTADOS[estado] || escapar(estado)}</span>`;
  }

  function etiquetaPlazo(f, estado) {
    if (estado === "abierto" && f.fecha_cierre) {
      const d = diasHasta(f.fecha_cierre);
      if (d === 0) return '<span class="etiqueta urgente">¡Cierra hoy!</span>';
      if (d === 1) return '<span class="etiqueta urgente">Cierra mañana</span>';
      if (d <= 14) return `<span class="etiqueta urgente">Cierra en ${d} días</span>`;
    }
    if (estado === "por_abrir" && f.fecha_inicio) {
      const d = diasHasta(f.fecha_inicio);
      if (d > 0) return `<span class="etiqueta por_abrir">Abre en ${d} día${d === 1 ? "" : "s"}</span>`;
    }
    return "";
  }

  function nivelTexto(f) {
    if (f.nivel === "Comunal") return "Municipal";
    return f.nivel || "";
  }

  /** Enlace para agregar un evento de día completo a Google Calendar. */
  function enlaceGoogleCalendar(titulo, iso, detalle) {
    const d = fecha(iso);
    const fin = new Date(d.getTime() + DIA_MS);
    const f = (x) => isoDe(x).replace(/-/g, "");
    const p = new URLSearchParams({ action: "TEMPLATE", text: titulo, dates: `${f(d)}/${f(fin)}`, details: detalle });
    return `https://calendar.google.com/calendar/render?${p}`;
  }

  async function cargarJSON(ruta) {
    const r = await fetch(ruta, { cache: "no-cache" });
    if (!r.ok) throw new Error(`No se pudo cargar ${ruta} (${r.status})`);
    return r.json();
  }

  function actualizadoTexto(isoHora) {
    if (!isoHora) return "";
    const d = new Date(isoHora);
    return "Actualizado el " + d.toLocaleString("es-CL", { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });
  }

  window.Radar = {
    MESES, MESES_CORTOS, ESTADOS, hoy, fecha, isoDe, fechaLarga, fechaCorta, diasHasta, estadoReal, escapar,
    urlSegura, enlazar, textoAHtml, pesos, monto, etiquetaEstado, etiquetaPlazo, nivelTexto,
    enlaceGoogleCalendar, cargarJSON, actualizadoTexto,
  };
})();
