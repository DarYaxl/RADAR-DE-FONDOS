/* Ficha individual de un fondo: fondo.html?id=... */
(function () {
  "use strict";
  const R = window.Radar;
  const $ = (id) => document.getElementById(id);

  function clave(titulo, valor) {
    return valor ? `<div class="clave"><span>${titulo}</span><strong>${valor}</strong></div>` : "";
  }

  function pintar(f) {
    const e = R.estadoReal(f);
    document.title = `${f.nombre} · Radar de Fondos`;
    const tipos = (f.tipos_org || []).map((t) => (t === "territorial" ? "Territoriales" : "Funcionales")).join(" y ");

    const etiquetas = [
      R.etiquetaEstado(e),
      R.etiquetaPlazo(f, e),
      `<span class="etiqueta">${R.escapar(R.nivelTexto(f))}</span>`,
      f.pertinencia === "comunitaria" ? '<span class="etiqueta comunitaria">Menciona org. comunitarias</span>' : "",
      ...(f.categorias || []).map((c) => `<span class="etiqueta">${R.escapar(c)}</span>`),
    ].join("");

    const botones = [];
    if (f.url_postulacion && e === "abierto") {
      botones.push(`<a class="boton" href="${R.urlSegura(f.url_postulacion)}" target="_blank" rel="noopener">Ir a postular</a>`);
    }
    botones.push(`<a class="boton${botones.length ? " secundario" : ""}" href="${R.urlSegura(f.url)}" target="_blank" rel="noopener">Ver en la fuente oficial</a>`);
    if (f.fecha_cierre && (e === "abierto" || e === "por_abrir")) {
      const enlace = R.enlaceGoogleCalendar(`Cierre: ${f.nombre}`, f.fecha_cierre, `${f.institucion}\n${location.href}`);
      botones.push(`<a class="boton secundario" href="${enlace}" target="_blank" rel="noopener">Recordar cierre en mi calendario</a>`);
    }
    botones.push('<button type="button" class="boton secundario" id="compartir">Compartir</button>');

    let fechas = "";
    if (e !== "recurrente") {
      fechas = clave("Inicio de postulación", f.fecha_inicio ? R.fechaLarga(f.fecha_inicio) : "") +
        clave("Cierre de postulación", f.fecha_cierre ? R.fechaLarga(f.fecha_cierre) : "");
    }

    const cronograma = (f.cronograma || []).length ? `
      <details class="seccion" open>
        <summary>Fechas del proceso</summary>
        <div class="cuerpo"><ul class="linea-tiempo">
          ${f.cronograma.map((c) => `<li class="${R.diasHasta(c.fecha) < 0 ? "pasado" : ""}"><strong>${R.fechaCorta(c.fecha)}</strong><span>${R.escapar(c.hito)}</span></li>`).join("")}
        </ul></div>
      </details>` : "";

    const secciones = (f.secciones || []).map((s, i) => `
      <details class="seccion"${i < 2 ? " open" : ""}>
        <summary>${R.escapar(s.titulo)}</summary>
        <div class="cuerpo">${R.textoAHtml(s.texto)}</div>
      </details>`).join("");

    const enlaces = (f.enlaces || []).length ? `
      <details class="seccion">
        <summary>Enlaces y documentos</summary>
        <div class="cuerpo"><ul>${f.enlaces.map((l) =>
          `<li><a href="${R.urlSegura(l.url)}" target="_blank" rel="noopener">${R.escapar(l.texto || l.url)}</a></li>`).join("")}</ul></div>
      </details>` : "";

    const avisoEstado = {
      cerrado: '<div class="aviso">Este fondo ya cerró. Se muestra como referencia: muchos fondos vuelven a abrir cada año en fechas parecidas.</div>',
      recurrente: `<div class="aviso">Este es un programa que se repite periódicamente. El robot vigila su página oficial y avisará en <a href="./#novedades">Novedades</a> cuando detecte cambios.${
        f.ultimo_cambio_detectado ? ` Último cambio detectado: ${R.fechaLarga(f.ultimo_cambio_detectado)}.` : ""}</div>`,
    }[e] || "";

    $("ficha").innerHTML = `
      ${avisoEstado}
      <div class="ficha-cabecera">
        <div class="etiquetas">${etiquetas}</div>
        <h2>${R.escapar(f.nombre)}</h2>
        <p class="suave" style="margin:0">${R.escapar(f.institucion)}</p>
        ${f.descripcion ? `<p>${R.enlazar(f.descripcion)}</p>` : ""}
        <div class="claves">
          ${fechas}
          ${clave("¿Cuándo abre?", e === "recurrente" ? R.escapar(f.periodo_habitual) : "")}
          ${clave("Monto", R.escapar(R.monto(f)))}
          ${clave("Pueden postular", R.escapar(f.beneficiarios))}
          ${clave("Tipo de organización mencionada", tipos)}
        </div>
        <div class="botones">${botones.join("")}</div>
      </div>
      ${cronograma}
      ${secciones}
      ${enlaces}
      <p class="suave" style="font-size:.85rem;margin-top:16px">Fuente: ${R.escapar(f.origen === "catalogo" ? "catálogo del radar (información recopilada de sitios oficiales)" : f.origen)}.
        Visto por primera vez por el radar: ${R.fechaLarga(f.primera_vez)}.</p>`;

    $("compartir").addEventListener("click", async () => {
      const datos = { title: f.nombre, text: `${f.nombre} — ${f.institucion}`, url: location.href };
      try {
        if (navigator.share) await navigator.share(datos);
        else { await navigator.clipboard.writeText(location.href); $("compartir").textContent = "¡Enlace copiado!"; }
      } catch (err) { /* el usuario canceló */ }
    });
  }

  async function iniciar() {
    if (document.referrer && new URL(document.referrer).origin === location.origin) {
      $("volver").addEventListener("click", (ev) => { if (history.length > 1) { ev.preventDefault(); history.back(); } });
    }
    const id = new URLSearchParams(location.search).get("id") || "";
    if (!/^[a-z0-9-]+$/.test(id)) {
      $("ficha").innerHTML = '<div class="vacio">No se indicó un fondo válido. <a href="./">Ver todos los fondos</a></div>';
      return;
    }
    try {
      pintar(await R.cargarJSON(`data/fichas/${id}.json`));
    } catch (e) {
      $("ficha").innerHTML = `<div class="vacio">No encontramos este fondo. Puede que haya salido del radar porque cerró hace mucho tiempo.
        <br><a href="./">Ver todos los fondos</a></div>`;
    }
  }

  iniciar();
})();
