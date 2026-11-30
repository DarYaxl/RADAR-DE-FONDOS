# 📡 Radar de Fondos del Estado

Sitio web que **recopila automáticamente los fondos concursables del Estado de Chile** útiles para
**organizaciones comunitarias territoriales y funcionales** (juntas de vecinos, clubes deportivos,
clubes de personas mayores, centros culturales, etc.).

- **Fondos nacionales** de todo Chile (desde [fondos.gob.cl](https://www.fondos.gob.cl/)).
- **Fondos regionales** de la Región Metropolitana (Gobierno de Santiago, Fondo Comunidad Activa).
- **Fondos municipales** de Providencia (subvenciones, FONDEVE).
- **Novedades** detectadas en noticias y sitios oficiales.

Un robot revisa las fuentes **todos los días** y actualiza el sitio solo. No hay que hacer nada a mano.

---

## ¿Qué ofrece el sitio?

| Sección | Para qué sirve |
|---|---|
| **Fondos** | Buscador con filtros por estado, nivel, tema, tipo de organización y público. |
| **Ficha de cada fondo** | Requisitos, documentos, montos, fechas, criterios de evaluación y enlaces oficiales. |
| **Calendario** | Fechas de cierre del mes, próximos cierres y qué fondos abrieron el mismo mes del año anterior. |
| **Novedades** | Convocatorias detectadas en noticias y en páginas oficiales vigiladas. |
| **Alertas** | Calendario suscribible (Google Calendar, Outlook, celular), RSS y avisos por correo. |

---

## 🚀 Publicarlo por primera vez (una sola vez)

### 1. Subir el proyecto a GitHub

**Opción A — con GitHub Desktop (más fácil):**
1. Abre GitHub Desktop → **File → Add local repository** → elige la carpeta `RADAR DE FONDOS`.
2. Presiona **Publish repository**. Desmarca *"Keep this code private"* (GitHub Pages gratis requiere repositorio público).

**Opción B — con la terminal:** crea un repositorio vacío en github.com (por ejemplo `radar-de-fondos`) y luego:

```bash
git remote add origin https://github.com/TU_USUARIO/radar-de-fondos.git
git push -u origin main
```

### 2. Activar la página web (GitHub Pages)
1. En el repositorio en github.com, ve a **Settings → Pages**.
2. En *Build and deployment* → *Source*, elige **Deploy from a branch**.
3. En *Branch*, elige **main** y la carpeta **/docs**. Presiona **Save**.
4. Espera 1–2 minutos. La dirección del sitio aparecerá arriba en esa misma página
   (será algo como `https://TU_USUARIO.github.io/radar-de-fondos/`).

### 3. Activar el robot diario
1. Ve a la pestaña **Actions** del repositorio. Si aparece un botón verde para habilitar los workflows, presiónalo.
2. Para probarlo de inmediato: **Actions → Actualizar radar → Run workflow**.
3. Si esa ejecución falla con un error de permisos (`403`), ve a **Settings → Actions → General →
   Workflow permissions**, marca **Read and write permissions**, guarda y vuelve a ejecutarlo.

Listo. Desde ahora el robot corre todos los días cerca de las 8:00 de la mañana (hora de Chile).

### 4. Recibir avisos por correo
En la página del repositorio, presiona **Watch → All Activity**. Cada vez que el robot encuentre
un fondo nuevo, creará un aviso (*Issue*) y GitHub te lo enviará por correo.

---

## ✏️ Cómo modificar el radar (sin programar)

Todo se edita **directamente en github.com**: abre el archivo, presiona el ícono del **lápiz ✏️**,
haz el cambio y presiona **Commit changes**.

### `config.yml` — qué vigila el robot
- **`regiones`** y **`comunas`**: qué fondos regionales y municipales se incluyen.
  Por ejemplo, para agregar Ñuñoa, añade una línea `  - Ñuñoa` bajo `comunas:`.
- **`meses_historial`**: cuántos meses se muestran los fondos ya cerrados.
- **`busquedas_noticias`**: búsquedas en Google Noticias (una por línea).
- **`paginas_vigiladas`**: páginas que el robot revisa para avisar cuando cambian.
- **`sitios_wordpress`**: sitios oficiales cuyas noticias se leen automáticamente.

### `catalogo.yml` — programas que no están en fondos.gob.cl
Fichas permanentes de programas importantes (Fondo Comunidad Activa, Subvención de Providencia, FONDEVE).
Para agregar uno, copia un bloque completo y cambia los datos.

> ⚠️ En estos archivos los **espacios al inicio de cada línea importan**. Copia la forma de las líneas
> que ya existen. Si algo se rompe, en **Actions** aparecerá una ejecución con ❌ y el sitio seguirá
> mostrando los datos anteriores (no se pierde nada). Puedes deshacer el cambio desde el historial del archivo.

---

## ⚙️ Cómo funciona por dentro

```
config.yml / catalogo.yml        ← lo que tú editas
        │
        ▼
radar/  (robot en Python, corre en GitHub Actions cada día)
  ├─ fuentes/fondos_gob.py       lee fondos.gob.cl: listado por categoría + ficha completa
  ├─ fuentes/novedades.py        Google Noticias, sitios WordPress oficiales, páginas vigiladas
  ├─ reglas.py                   entiende fechas, montos, territorio y si sirve a org. comunitarias
  └─ salidas.py                  RSS, calendario .ics y texto de los avisos
        │
        ▼
docs/   (el sitio web publicado por GitHub Pages)
  ├─ index.html, fondo.html, assets/
  ├─ data/fondos.json            índice de fondos
  ├─ data/fichas/*.json          detalle de cada fondo
  ├─ data/novedades.json         novedades detectadas
  ├─ data/estado.json            estado de cada fuente (visible en la pestaña Alertas)
  ├─ feed.xml                    RSS
  └─ calendario.ics              calendario de cierres
```

**Clasificación "Org. comunitarias":** el robot marca un fondo así cuando sus bases mencionan
explícitamente juntas de vecinos, organizaciones comunitarias, territoriales o funcionales, Ley 19.418,
uniones comunales, clubes deportivos, etc. Los fondos para personas jurídicas en general aparecen
también, pero sin esa etiqueta; los dirigidos solo a personas naturales o empresas quedan ocultos por defecto.

**Si una fuente falla** (por ejemplo, un sitio del Estado está caído), el robot conserva los datos
anteriores de esa fuente y lo informa en la pestaña **Alertas → Estado de las fuentes**.

### Ejecutarlo en tu computador (opcional)
```bash
pip install -r requirements.txt
python -m radar
cd docs && python -m http.server 8000     # y abre http://localhost:8000
```

---

## 🔮 Próximos pasos posibles
- **Fase 2 – Inteligencia artificial:** resumir requisitos en lenguaje simple y leer mejor fechas y montos
  en noticias. Quedó preparado en `radar/ia.py` y `config.yml` (`ia: activada`).
- Agregar más comunas o regiones.
- Ajustar el diseño visual (colores en `docs/assets/estilos.css`, sección `:root`).

---

*Proyecto ciudadano sin fines de lucro. No es un sitio oficial del Estado. La información se recopila
automáticamente desde fuentes públicas y puede contener errores: verifica siempre las bases oficiales antes de postular.*
