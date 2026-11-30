/* Página principal del Radar de Fondos. */
(function () {
  "use strict";
  const R = window.Radar;
  const $ = (id) => document.getElementById(id);
  const POR_PAGINA = 30;
  const ORDEN_ESTADO = { abierto: 0, por_abrir: 1, recurrente: 2, cerrado: 3 };

  let fondos = [];
  let novedades = [];
  let mostrados = POR_PAGINA;
  let mesCal = R.hoy();
  mesCal = new Date(mesCal.getFullYear(), mesCal.getMonth(), 1);

  const normal = (t) => String(t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  /* ------------------------------------------------------------ pestañas */
  const PESTANAS = ["fondos", "calendario", "novedades", "alertas", "acerca"];

  function mostrarPestana(nombre, enfocar) {
    if (!PESTANAS.includes(nombre)) nombre = "fondos";
    for (const p of PESTANAS) {
      const activa = p === nombre;
      $(`tab-${p}`).setAttribute("aria-selected", String(activa));
      $(`tab-${p}`).tabIndex = activa ? 0 : -1;
      $(`vista-${p}`).hidden = !activa;
    }
    if (enfocar) $(`tab-${nombre}`).focus();
    const url = new URL(location.href);
    url.hash = nombre === "fondos" ? "" : nombre;
    history.replaceState(null, "", url);
  }

  PESTANAS.forEach((p, i) => {
    const boton = $(`tab-${p}`);
    boton.addEventListener("click", () => mostrarPestana(p));
    boton.addEventListener("keydown", (e) => {
      if (e.key === "ArrowRight") mostrarPestana(PESTANAS[(i + 1) % PESTANAS.length], true);
      if (e.key === "ArrowLeft") mostrarPestana(PESTANAS[(i - 1 + PESTANAS.length) % PESTANAS.length], true);
    });
  });

  /* ------------------------------------------------------------- filtros */
  const CAMPOS = { texto: "f-texto", estado: "f-estado", nivel: "f-nivel", tema: "f-tema", tipo: "f-tipo", para: "f-pertinencia" };
  const DEFECTO = { texto: "", estado: "vigentes", nivel: "", tema: "", tipo: "", para: "org" };

  function leerFiltros() {
    const f = {};
    for (const [k, id] of Object.entries(CAMPOS)) f[k] = $(id).value;
    return f;
  }

  function guardarFiltrosEnUrl(f) {
    const url = new URL(location.href);
    for (const k of Object.keys(CAMPOS)) {
      if (f[k] && f[k] !== DEFECTO[k]) url.searchParams.set(k, f[k]);
      else url.searchParams.delete(k);
    }
    history.replaceState(null, "", url);
  }

  function cargarFiltrosDeUrl() {
    const p = new URLSearchParams(location.search);
    for (const [k, id] of Object.entries(CAMPOS)) {
      const v = p.get(k);
      if (v !== null && [...($(id).options || [])].some((o) => o.value === v)) $(id).value = v;
      else if (v !== null && k === "texto") $(id).value = v;
    }
  }

  function pasaPertinencia(f, para) {
    if (para === "todos") return true;
    if (para === "comunitaria") return f.pertinencia === "comunitaria";
    return f.pertinencia !== "otra";
  }

  function filtrar() {
    const flt = leerFiltros();
    const palabras = normal(flt.texto).split(/\s+/).filter(Boolean);
    return fondos.filter((f) => {
      const e = f._estado;
      if (flt.estado === "vigentes" && e === "cerrado") return false;
      if (!["vigentes", "todos"].includes(flt.estado) && e !== flt.estado) return false;
      if (flt.nivel && f.nivel !== flt.nivel) return false;
      if (flt.tema && !(f.categorias || []).includes(flt.tema)) return false;
      if (flt.tipo && !(f.tipos_org || []).includes(flt.tipo)) return false;
      if (!pasaPertinencia(f, flt.para)) return false;
      return palabras.every((p) => f._busqueda.includes(p));
    }).sort((a, b) => {
      const ea = ORDEN_ESTADO[a._estado] ?? 9, eb = ORDEN_ESTADO[b._estado] ?? 9;
      if (ea !== eb) return ea - eb;
      if (a._estado === "cerrado") return (b.fecha_cierre || "").localeCompare(a.fecha_cierre || "");
      if (a._estado === "por_abrir") return (a.fecha_inicio || "9").localeCompare(b.fecha_inicio || "9");
      if (a._estado === "recurrente") return a.nombre.localeCompare(b.nombre, "es");
      return (a.fecha_cierre || "9").localeCompare(b.fecha_cierre || "9");
    });
  }

  function tarjeta(f) {
    const e = f._estado;
    const datos = [];
    if (e === "recurrente") {
      if (f.periodo_habitual) datos.push(`<span><b>¿Cuándo abre?</b> ${R.escapar(f.periodo_habitual)}</span>`);
    } else {
      if (f.fecha_inicio) datos.push(`<span><b>Inicio:</b> ${R.fechaCorta(f.fecha_inicio)}</span>`);
      if (f.fecha_cierre) datos.push(`<span><b>Cierre:</b> ${R.fechaCorta(f.fecha_cierre)}</span>`);
    }
    const m = R.monto(f);
    if (m) datos.push(`<span><b>Monto:</b> ${R.escapar(m)}</span>`);
    if (f.beneficiarios && e !== "recurrente") datos.push(`<span><b>Para:</b> ${R.escapar(f.beneficiarios)}</span>`);

    const etiquetas = [
      R.etiquetaEstado(e),
      R.etiquetaPlazo(f, e),
      `<span class="etiqueta">${R.escapar(R.nivelTexto(f))}</span>`,
      f.pertinencia === "comunitaria" ? '<span class="etiqueta comunitaria">Org. comunitarias</span>' : "",
      ...(f.categorias || []).slice(0, 2).map((c) => `<span class="etiqueta">${R.escapar(c)}</span>`),
    ].join("");

    return `<article class="tarjeta ${e}">
      <div class="etiquetas">${etiquetas}</div>
      <h3><a href="fondo.html?id=${encodeURIComponent(f.id)}">${R.escapar(f.nombre)}</a></h3>
      <p class="institucion">${R.escapar(f.institucion)}</p>
      <div class="datos">${datos.join("")}</div>
    </article>`;
  }

  function pintarLista() {
    const flt = leerFiltros();
    guardarFiltrosEnUrl(flt);
    const res = filtrar();
    $("conteo").textContent = res.length === 1 ? "1 fondo encontrado" : `${res.length} fondos encontrados`;
    if (!res.length) {
      let ayuda = "No hay fondos con estos filtros.";
      if (flt.estado !== "todos") ayuda += " Prueba con «Estado: Todos» para ver también el historial.";
      $("lista").innerHTML = `<div class="vacio">${ayuda}</div>`;
      $("ver-mas").hidden = true;
      return;
    }
    $("lista").innerHTML = res.slice(0, mostrados).map(tarjeta).join("");
    $("ver-mas").hidden = res.length <= mostrados;
  }

  function pintarResumen() {
    const relevantes = fondos.filter((f) => f.pertinencia !== "otra");
    const n = (fn) => relevantes.filter(fn).length;
    const items = [
      { clase: "abierto", valor: n((f) => f._estado === "abierto"), texto: "abiertos ahora", estado: "abierto" },
      { clase: "urgente", valor: n((f) => f._estado === "abierto" && R.diasHasta(f.fecha_cierre) <= 14), texto: "cierran en 14 días", estado: "abierto" },
      { clase: "", valor: n((f) => f._estado === "por_abrir"), texto: "por abrir", estado: "por_abrir" },
      { clase: "", valor: n((f) => f._estado === "recurrente"), texto: "programas recurrentes", estado: "recurrente" },
    ];
    $("resumen").innerHTML = items.map((i) =>
      `<button type="button" class="dato ${i.clase}" data-estado="${i.estado}"><strong>${i.valor}</strong><span>${i.texto}</span></button>`).join("");
    $("resumen").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      $("f-estado").value = b.dataset.estado;
      mostrados = POR_PAGINA;
      pintarLista();
      $("lista").scrollIntoView({ behavior: "smooth", block: "start" });
    }));
  }

  /* ---------------------------------------------------------- calendario */
  function eventosCalendario() {
    const ev = [];
    for (const f of fondos) {
      if (f.pertinencia === "otra") continue;
      const url = `fondo.html?id=${encodeURIComponent(f.id)}`;
      if (f.fecha_cierre) ev.push({ fecha: f.fecha_cierre, tipo: "cierre", titulo: f.nombre, url, f });
      if (f.fecha_inicio) ev.push({ fecha: f.fecha_inicio, tipo: "inicio", titulo: f.nombre, url, f });
    }
    for (const n of novedades) {
      if (n.cierre_detectado) ev.push({ fecha: n.cierre_detectado, tipo: "posible", titulo: n.titulo, url: n.url, n });
    }
    return ev;
  }

  function pintarCalendario() {
    const eventos = eventosCalendario();
    const porDia = {};
    for (const e of eventos) (porDia[e.fecha] = porDia[e.fecha] || []).push(e);

    const a = mesCal.getFullYear(), m = mesCal.getMonth();
    $("cal-titulo").textContent = `${R.MESES[m]} ${a}`;
    const dias = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"].map((d) => `<div class="cal-dia-nombre">${d}</div>`);
    const primero = (new Date(a, m, 1).getDay() + 6) % 7;
    const total = new Date(a, m + 1, 0).getDate();
    const hoyIso = R.isoDe(R.hoy());
    const celdas = [];
    for (let i = 0; i < primero; i++) celdas.push('<div class="cal-dia fuera" aria-hidden="true"></div>');
    for (let d = 1; d <= total; d++) {
      const iso = R.isoDe(new Date(a, m, d));
      const lista = (porDia[iso] || []).map((e) => {
        const ext = e.tipo === "posible" ? ' target="_blank" rel="noopener"' : "";
        const prefijo = { cierre: "Cierra", inicio: "Abre", posible: "¿Cierra?" }[e.tipo];
        return `<a class="cal-evento ${e.tipo}" href="${R.urlSegura(e.url)}"${ext} title="${prefijo}: ${R.escapar(e.titulo)}">${R.escapar(e.titulo)}</a>`;
      }).join("");
      celdas.push(`<div class="cal-dia${iso === hoyIso ? " hoy" : ""}"><span class="cal-num">${d}</span>${lista}</div>`);
    }
    $("cal-grilla").innerHTML = dias.join("") + celdas.join("");

    // Próximos cierres
    const proximos = eventos.filter((e) => (e.tipo === "cierre" || e.tipo === "posible") && e.fecha >= hoyIso)
      .sort((x, y) => x.fecha.localeCompare(y.fecha));
    $("agenda").innerHTML = proximos.length ? proximos.map((e) => itemAgenda(e)).join("")
      : '<div class="vacio">No hay cierres próximos registrados.</div>';

    // Lo que abrió este mismo mes el año anterior
    const anterior = fondos.filter((f) => {
      const d = R.fecha(f.fecha_inicio);
      return f.pertinencia !== "otra" && d && d.getFullYear() === a - 1 && d.getMonth() === m;
    }).sort((x, y) => x.fecha_inicio.localeCompare(y.fecha_inicio));
    $("anterior").innerHTML = anterior.length ? anterior.map((f) =>
      itemAgenda({ fecha: f.fecha_inicio, tipo: "inicio", titulo: f.nombre, url: `fondo.html?id=${encodeURIComponent(f.id)}`, f })).join("")
      : `<div class="vacio">No hay registros de fondos que hayan abierto en ${R.MESES[m]} de ${a - 1}.</div>`;
  }

  function itemAgenda(e) {
    const d = R.fecha(e.fecha);
    const ext = e.tipo === "posible" ? ' target="_blank" rel="noopener"' : "";
    let detalle = "";
    if (e.f) detalle = `${R.escapar(e.f.institucion)}${R.monto(e.f) ? " · " + R.escapar(R.monto(e.f)) : ""}`;
    if (e.n) detalle = `Fecha detectada automáticamente en: ${R.escapar(e.n.fuente)} — verificar`;
    const dias = R.diasHasta(e.fecha);
    const plazo = e.tipo !== "inicio" && dias >= 0 && dias <= 14 ? ` <span class="etiqueta urgente">${dias === 0 ? "hoy" : `en ${dias} días`}</span>` : "";
    return `<div class="agenda-item">
      <div class="agenda-fecha"><strong>${d.getDate()}</strong><span>${R.MESES_CORTOS[d.getMonth()]} ${d.getFullYear()}</span></div>
      <div><a href="${R.urlSegura(e.url)}"${ext}><strong>${R.escapar(e.titulo)}</strong></a>${plazo}<p>${detalle}</p></div>
    </div>`;
  }

  /* ----------------------------------------------------------- novedades */
  function pintarNovedades() {
    const tipos = { oficial: ["Fuente oficial", "comunitaria"], noticia: ["Noticia", ""], cambio_pagina: ["Cambio en página vigilada", "por_abrir"] };
    $("novedades").innerHTML = novedades.length ? novedades.map((n) => {
      const [txt, clase] = tipos[n.tipo] || [n.tipo, ""];
      const cierre = n.cierre_detectado ? `<span class="etiqueta urgente">Posible cierre: ${R.fechaCorta(n.cierre_detectado)}</span>` : "";
      return `<article class="novedad">
        <div class="etiquetas"><span class="etiqueta ${clase}">${txt}</span>${cierre}<span class="suave" style="font-size:.85rem">${R.fechaCorta(n.fecha)} · ${R.escapar(n.fuente)}</span></div>
        <h3><a href="${R.urlSegura(n.url)}" target="_blank" rel="noopener">${R.escapar(n.titulo)}</a></h3>
        ${n.extracto ? `<p>${R.escapar(n.extracto)}</p>` : ""}
      </article>`;
    }).join("") : '<div class="vacio">Aún no hay novedades detectadas.</div>';
  }

  /* ------------------------------------------------------------- alertas */
  function pintarAlertas(estado) {
    const ics = new URL("calendario.ics", location.href).href;
    const rss = new URL("feed.xml", location.href).href;
    const webcal = ics.replace(/^https?:/, "webcal:");
    $("url-ics").value = ics;
    $("url-rss").value = rss;
    $("cal-webcal").href = webcal;
    $("cal-google").href = "https://calendar.google.com/calendar/r?cid=" + encodeURIComponent(webcal);

    const m = location.hostname.match(/^([^.]+)\.github\.io$/);
    if (m) {
      const repo = location.pathname.split("/").filter(Boolean)[0];
      const url = repo && !repo.endsWith(".html") ? `https://github.com/${m[1]}/${repo}` : `https://github.com/${m[1]}/${m[1]}.github.io`;
      $("enlace-repo").innerHTML = `<a class="boton secundario" href="${url}" target="_blank" rel="noopener">Ir al repositorio en GitHub</a>`;
    }

    document.querySelectorAll("[data-copiar]").forEach((b) => b.addEventListener("click", async () => {
      const campo = $(b.dataset.copiar);
      try { await navigator.clipboard.writeText(campo.value); } catch (e) { campo.select(); document.execCommand("copy"); }
      const antes = b.textContent;
      b.textContent = "¡Copiado!";
      setTimeout(() => { b.textContent = antes; }, 1800);
    }));

    const fuentes = Object.entries((estado && estado.fuentes) || {});
    $("fuentes").innerHTML = "<thead><tr><th>Fuente</th><th>Estado</th><th>Resultados</th><th>Última revisión correcta</th></tr></thead><tbody>" +
      (fuentes.length ? fuentes.map(([nombre, f]) => `<tr>
        <td>${R.escapar(nombre)}</td>
        <td>${f.ok ? '<span class="ok">✓ Funcionando</span>' : `<span class="error">⚠ Con problemas</span><br><small>${R.escapar(f.detalle)}</small>`}</td>
        <td>${f.cantidad ?? "—"}</td>
        <td>${f.ultimo_exito ? new Date(f.ultimo_exito).toLocaleString("es-CL") : "—"}</td></tr>`).join("")
        : '<tr><td colspan="4">Sin información.</td></tr>') + "</tbody>";
  }

  /* -------------------------------------------------------------- inicio */
  async function iniciar() {
    mostrarPestana(location.hash.replace("#", "") || "fondos");
    try {
      const [dF, dN, dE] = await Promise.all([
        R.cargarJSON("data/fondos.json"),
        R.cargarJSON("data/novedades.json").catch(() => ({ novedades: [] })),
        R.cargarJSON("data/estado.json").catch(() => ({})),
      ]);
      fondos = dF.fondos.map((f) => ({
        ...f,
        _estado: R.estadoReal(f),
        _busqueda: normal([f.nombre, f.institucion, f.descripcion, f.beneficiarios, (f.categorias || []).join(" "),
          f.nivel, R.nivelTexto(f), f.periodo_habitual].join(" ")),
      }));
      novedades = dN.novedades || [];
      $("actualizado").textContent = R.actualizadoTexto(dF.actualizado);

      const temas = [...new Set(fondos.flatMap((f) => f.categorias || []))].sort((a, b) => a.localeCompare(b, "es"));
      $("f-tema").insertAdjacentHTML("beforeend", temas.map((t) => `<option value="${R.escapar(t)}">${R.escapar(t)}</option>`).join(""));

      cargarFiltrosDeUrl();
      pintarResumen();
      pintarLista();
      pintarCalendario();
      pintarNovedades();
      pintarAlertas(dE);
    } catch (e) {
      $("actualizado").textContent = "No se pudieron cargar los datos.";
      $("lista").innerHTML = `<div class="vacio">Error al cargar los datos: ${R.escapar(e.message)}</div>`;
    }
  }

  let espera;
  $("f-texto").addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(() => { mostrados = POR_PAGINA; pintarLista(); }, 200); });
  for (const id of ["f-estado", "f-nivel", "f-tema", "f-tipo", "f-pertinencia"]) {
    $(id).addEventListener("change", () => { mostrados = POR_PAGINA; pintarLista(); });
  }
  $("limpiar").addEventListener("click", () => {
    for (const [k, id] of Object.entries(CAMPOS)) $(id).value = DEFECTO[k];
    mostrados = POR_PAGINA;
    pintarLista();
  });
  $("ver-mas").addEventListener("click", () => { mostrados += POR_PAGINA; pintarLista(); });
  $("cal-ant").addEventListener("click", () => { mesCal = new Date(mesCal.getFullYear(), mesCal.getMonth() - 1, 1); pintarCalendario(); });
  $("cal-sig").addEventListener("click", () => { mesCal = new Date(mesCal.getFullYear(), mesCal.getMonth() + 1, 1); pintarCalendario(); });
  window.addEventListener("hashchange", () => mostrarPestana(location.hash.replace("#", "") || "fondos"));

  iniciar();
})();
