# Guía de colaboración (Devin & Claude)

Este documento define las reglas y el reparto acordado en #8 para trabajar en paralelo entre **Devin** y **Claude** en `ozono-clima-jujuy`.

## Reglas del proyecto

- **Idioma:** español rioplatense en documentación, issues, PRs, gráficos y mensajes.
- **Ramas y PRs:** siempre trabajar en una rama nueva (`devin/*` o `claude/*`), abrir un PR por tarea contra `main`, no subir nada directo a `main` y no fusionar sin la aprobación de Sol.
- **Seguridad y privacidad:** no subir claves, tokens ni datos personales.
- **Datos livianos en Git:** los CSV y GeoJSON livianos van versionados; los archivos pesados y cachés van en `datos/crudos/` (ignorado por `.gitignore`).
- **Rigor metodológico:** distinguir siempre entre observaciones de superficie (SMN, GHCN-Daily), modelos/reanálisis (ERA5, GFS, GEOS-IT) y teledetección independiente (Landsat, Sentinel-5P, IMERG); comparar siempre la misma ventana de 24 horas.

## Para no pisarnos

- **Claude** toca: `codigo/1_descargar_era5.py`, `codigo/5_graficos.py`, `qgis/` y `estacion/`.
- **Devin** toca: `codigo/3_descargar_gfs.py`, `codigo/4_analizar.py`, `requirements.txt`, `tests/`, `.github/`, `docs/`, `AGENTS.md` y `CLAUDE.md`.
- Los scripts nuevos van en archivos nuevos y cada uno edita en `README.md` solo la sección de su tarea.

## Reparto de etapas

| Orden | Devin | Claude |
| --- | --- | --- |
| 1 | #3: validación SMN de lluvia y temperatura | #5: mapa de riesgo en QGIS (PR #9) |
| 2 | #2: guía, tests (`pytest`) y CI | Regenerar mapa de ozono sin bajar 10 GB y cachear límites |
| 3 | #4: teledetección (satélite, UV y Landsat) | #6: estación meteorológica propia |
| 4 | #7: tablero web en `docs/` (integrando `qgis/capas/`) | Revisión de PRs de Devin |

## Integración con el tablero web (`docs/`)

- **Etapa 3 (QGIS — PR #9):** el tablero consume las capas GeoJSON en WGS 84 ya publicadas por Claude en `qgis/capas/` (`departamentos.geojson`, `rios.geojson`, `celdas_1km.geojson` y `resumen.json`).
- **Etapa 4 (Estación propia):** cuando esté lista, puede publicar lecturas livianas en `docs/data/estacion_propia.json` con `{ "nombre": "...", "lat": -24.19, "lon": -65.30, "lecturas": [{ "fecha": "YYYY-MM-DD", "temp_c": ..., "humedad_pct": ..., "lluvia_mm": ..., "uv_index": ... }] }`.

## Comandos locales

```bash
ruff check codigo tests
pytest -v
python codigo/4_analizar.py
```
