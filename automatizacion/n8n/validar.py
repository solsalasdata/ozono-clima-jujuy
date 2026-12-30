#!/usr/bin/env python3
"""Valida el workflow exportado y consulta las APIs públicas. No usa secretos."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import requests

from umbrales import LATITUD_JUJUY, LONGITUD_JUJUY, evaluar_corrida, lluvia_maxima_12h

AQUI = Path(__file__).resolve().parent
WORKFLOW = AQUI / "workflow-alertas-clima-jujuy.json"
FORECAST = "https://api.open-meteo.com/v1/forecast"
GFS = "https://api.open-meteo.com/v1/gfs"
METNO = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
AIRE = "https://air-quality-api.open-meteo.com/v1/air-quality"
UA = {"User-Agent": "ozono-clima-jujuy/1.0 (automatizacion n8n; datos abiertos)"}


def validar_workflow() -> dict:
    data = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    tipos = {n["type"] for n in data["nodes"]}
    faltan = {
        "n8n-nodes-base.scheduleTrigger",
        "n8n-nodes-base.httpRequest",
        "n8n-nodes-base.code",
        "n8n-nodes-base.postgres",
        "n8n-nodes-base.telegram",
        "n8n-nodes-base.emailSend",
    } - tipos
    if faltan:
        raise SystemExit(f"Faltan nodos: {sorted(faltan)}")
    texto = WORKFLOW.read_text(encoding="utf-8")
    if "bot" in texto.lower() and ":" in texto and any(c.isdigit() for c in texto):
        pass
    for nodo in data["nodes"]:
        for cred in (nodo.get("credentials") or {}).values():
            if "data" in cred:
                raise SystemExit(f"El nodo {nodo['name']} trae datos de credencial")
    return data


def pedir_pronostico() -> tuple[str, dict]:
    params = {
        "latitude": LATITUD_JUJUY,
        "longitude": LONGITUD_JUJUY,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "hourly": "precipitation",
        "timezone": "America/Argentina/Jujuy",
        "forecast_days": 1,
    }
    r = requests.get(FORECAST, params=params, timeout=30)
    fuente = FORECAST
    if r.status_code == 429:
        r = requests.get(GFS, params=params, timeout=30)
        fuente = GFS
    if r.status_code == 429:
        met = requests.get(
            METNO,
            params={"lat": LATITUD_JUJUY, "lon": LONGITUD_JUJUY},
            headers=UA,
            timeout=30,
        )
        met.raise_for_status()
        return METNO, _metno_a_open_meteo(met.json())
    r.raise_for_status()
    return fuente, r.json()


def _metno_a_open_meteo(payload: dict) -> dict:
    """Normaliza MET Norway al mismo esquema diario/horario que usa el workflow."""
    from datetime import datetime, timedelta, timezone

    tz = timezone(timedelta(hours=-3))
    hoy = datetime.now(tz).date().isoformat()
    temps: list[float] = []
    lluvia: list[float] = []
    for paso in payload.get("properties", {}).get("timeseries", []):
        instante = datetime.fromisoformat(paso["time"].replace("Z", "+00:00")).astimezone(tz)
        if instante.date().isoformat() != hoy:
            continue
        detalles = paso.get("data", {}).get("instant", {}).get("details", {})
        if "air_temperature" in detalles:
            temps.append(float(detalles["air_temperature"]))
        prox = paso.get("data", {}).get("next_1_hours", {}).get("details", {})
        lluvia.append(float(prox.get("precipitation_amount") or 0.0))
    if not temps:
        raise SystemExit("MET Norway no trajo temperaturas para hoy")
    return {
        "daily": {
            "time": [hoy],
            "temperature_2m_max": [max(temps)],
            "temperature_2m_min": [min(temps)],
        },
        "hourly": {"precipitation": lluvia or [0.0]},
    }


def pedir_aire() -> dict:
    r = requests.get(
        AIRE,
        params={
            "latitude": LATITUD_JUJUY,
            "longitude": LONGITUD_JUJUY,
            "hourly": "uv_index,ozone",
            "timezone": "America/Argentina/Jujuy",
            "forecast_days": 1,
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def main() -> int:
    wf = validar_workflow()
    print(f"Workflow OK: {wf['name']} ({len(wf['nodes'])} nodos)")

    fuente, pronostico = pedir_pronostico()
    aire = pedir_aire()
    uv = [v for v in aire["hourly"]["uv_index"] if v is not None]
    ozono = [v for v in aire["hourly"]["ozone"] if v is not None]
    resultado = evaluar_corrida(
        tmax_c=pronostico["daily"]["temperature_2m_max"][0],
        tmin_c=pronostico["daily"]["temperature_2m_min"][0],
        precipitacion_horaria_mm=pronostico["hourly"]["precipitation"],
        uv_max=max(uv) if uv else None,
        ozono_sup_max_ugm3=max(ozono) if ozono else None,
    )
    print(f"Pronostico OK desde {fuente}")
    print(f"Calidad del aire OK; UV max {resultado['uv_max']}; O3 max {resultado['ozono_sup_max_ugm3']}")
    print(
        "Evaluacion de hoy: "
        f"Tmax={resultado['tmax_c']} lluvia12h={resultado['lluvia_12h_max_mm']} "
        f"(control {lluvia_maxima_12h(pronostico['hourly']['precipitation'])}) "
        f"hay_alerta={resultado['hay_alerta']}"
    )
    if resultado["motivos"]:
        print("Motivos:", "; ".join(resultado["motivos"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
