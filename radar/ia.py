"""Fase 2 (pendiente): enriquecer fondos con inteligencia artificial.

Hoy el radar funciona solo con reglas (gratis). La idea para la fase 2 es que, cuando
`ia.activada` sea `true` en config.yml y exista el secreto ANTHROPIC_API_KEY en GitHub,
este módulo lea las fichas y noticias para:
  - resumir requisitos en lenguaje simple,
  - detectar con más precisión fechas de cierre y montos en noticias,
  - clasificar mejor si un fondo sirve a organizaciones territoriales o funcionales.

Mientras tanto, esta función no modifica nada.
"""


def enriquecer(fondos: list[dict], novedades: list[dict], config: dict) -> None:
    if not (config.get("ia") or {}).get("activada"):
        return
    print("Aviso: la IA está marcada como activada en config.yml, pero aún no está implementada (fase 2).")
