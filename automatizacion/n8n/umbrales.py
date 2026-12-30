"""Umbrales y evaluación diaria para Jujuy.

Estos valores se reutilizan en el workflow de n8n y en los tests. No reemplazan
un alerta oficial del SMN: son un recorte operativo, documentado, para aprender
a automatizar el aviso.
"""
from __future__ import annotations

from typing import Iterable

# Mismo punto que codigo/comun.py (celda ERA5 / GFS de Jujuy).
LATITUD_JUJUY = -24.25
LONGITUD_JUJUY = -65.25

# SMN SAT-TE Calor, estación Jujuy Aero (87046): P90 de Tmax = 34,5 °C
# (Nota Técnica SMN 2021-111). El análisis del repo midió 34,8 °C a las 15 h
# el 18/12/2026 en esa estación.
UMBRAL_CALOR_TMAX_C = 34.5

# SMN, umbral amarillo de lluvia para el Noroeste: 30 mm / 12 h.
UMBRAL_LLUVIA_12H_MM = 30.0

# OMS: índice UV 11 = extremo. En Jujuy (≈1200 m) el máximo diario de
# noviembre-diciembre 2026 en CAMS superó 11 varios días; 8 (muy alto) avisaría
# casi todos los días despejados.
UMBRAL_UV = 11.0

# OMS 2021, guía de ozono en aire (media de 8 h) = 100 µg/m³.
# Distinto del umbral de agujero de ozono del análisis (220 DU de columna).
UMBRAL_OZONO_UGM3 = 100.0


def _numeros(valores: Iterable[float | int | None]) -> list[float]:
    return [float(v) for v in valores if v is not None]


def lluvia_maxima_12h(precipitacion_horaria_mm: Iterable[float | int | None]) -> float:
    """Máximo acumulado en cualquier ventana móvil de 12 horas."""
    serie = _numeros(precipitacion_horaria_mm)
    if not serie:
        return 0.0
    if len(serie) < 12:
        return round(sum(serie), 2)
    return round(max(sum(serie[i : i + 12]) for i in range(len(serie) - 11)), 2)


def evaluar_corrida(
    tmax_c: float | None,
    tmin_c: float | None,
    precipitacion_horaria_mm: Iterable[float | int | None],
    uv_max: float | None,
    ozono_sup_max_ugm3: float | None,
) -> dict:
    """Devuelve métricas del día y si hay que avisar."""
    serie = _numeros(precipitacion_horaria_mm)
    lluvia_24h = round(sum(serie), 2)
    lluvia_12h = lluvia_maxima_12h(serie)

    alerta_calor = tmax_c is not None and float(tmax_c) >= UMBRAL_CALOR_TMAX_C
    alerta_lluvia = lluvia_12h >= UMBRAL_LLUVIA_12H_MM
    alerta_uv = uv_max is not None and float(uv_max) >= UMBRAL_UV
    alerta_ozono = ozono_sup_max_ugm3 is not None and float(ozono_sup_max_ugm3) >= UMBRAL_OZONO_UGM3

    motivos: list[str] = []
    if alerta_calor:
        motivos.append(
            f"calor extremo: Tmax {float(tmax_c):.1f} °C >= {UMBRAL_CALOR_TMAX_C:.1f} °C (P90 SMN Jujuy Aero)"
        )
    if alerta_lluvia:
        motivos.append(
            f"lluvia fuerte: {lluvia_12h:.1f} mm en 12 h >= {UMBRAL_LLUVIA_12H_MM:.0f} mm (amarillo SMN NOA)"
        )
    if alerta_uv:
        motivos.append(f"UV extremo: índice {float(uv_max):.1f} >= {UMBRAL_UV:.0f} (OMS)")
    if alerta_ozono:
        motivos.append(
            f"ozono superficial alto: {float(ozono_sup_max_ugm3):.0f} µg/m³ >= {UMBRAL_OZONO_UGM3:.0f} (OMS 8 h)"
        )

    return {
        "tmax_c": None if tmax_c is None else round(float(tmax_c), 2),
        "tmin_c": None if tmin_c is None else round(float(tmin_c), 2),
        "lluvia_12h_max_mm": lluvia_12h,
        "lluvia_24h_mm": lluvia_24h,
        "uv_max": None if uv_max is None else round(float(uv_max), 2),
        "ozono_sup_max_ugm3": None if ozono_sup_max_ugm3 is None else round(float(ozono_sup_max_ugm3), 2),
        "alerta_calor": alerta_calor,
        "alerta_lluvia": alerta_lluvia,
        "alerta_uv": alerta_uv,
        "alerta_ozono": alerta_ozono,
        "hay_alerta": bool(motivos),
        "motivos": motivos,
    }
