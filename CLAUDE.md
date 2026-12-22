# CLAUDE.md

Ver [`AGENTS.md`](AGENTS.md) para el detalle completo de reglas, reparto de archivos e integración con el tablero.

## Resumen rápido

- **Ramas:** `claude/*`, un PR por tarea contra `main`, sin subir ni fusionar directo a `main`.
- **Idioma:** español rioplatense.
- **Archivos propios de Claude:** `codigo/1_descargar_era5.py`, `codigo/5_graficos.py`, `qgis/` y `estacion/`.
- **Checks locales antes de abrir PR:**
  ```bash
  ruff check codigo tests
  pytest -v
  ```
