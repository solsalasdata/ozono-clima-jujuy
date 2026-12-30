"""Contratos de la automatización n8n: umbrales, workflow, compose y fuentes públicas."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest
import requests

RAIZ = Path(__file__).resolve().parent.parent
N8N = RAIZ / "automatizacion" / "n8n"
sys.path.insert(0, str(N8N))

from umbrales import (  # noqa: E402
    LATITUD_JUJUY,
    LONGITUD_JUJUY,
    UMBRAL_CALOR_TMAX_C,
    UMBRAL_LLUVIA_12H_MM,
    UMBRAL_OZONO_UGM3,
    UMBRAL_UV,
    evaluar_corrida,
    lluvia_maxima_12h,
)

SECRETO = re.compile(
    r"(api[_-]?key|secret|token|password|passwd)\s*[:=]\s*['\"][^'\"]{8,}",
    re.IGNORECASE,
)
TELEGRAM_TOKEN = re.compile(r"\d{8,}:[A-Za-z0-9_-]{30,}")


def test_punto_jujuy_coincide_con_el_analisis():
    import comun

    assert (LATITUD_JUJUY, LONGITUD_JUJUY) == comun.PUNTOS["jujuy"]


def test_umbrales_documentados():
    assert UMBRAL_CALOR_TMAX_C == 34.5
    assert UMBRAL_LLUVIA_12H_MM == 30.0
    assert UMBRAL_UV == 11.0
    assert UMBRAL_OZONO_UGM3 == 100.0


def test_lluvia_maxima_12h_ventana_movil():
    # 12 horas con 3 mm cada una = 36 mm; el resto en cero.
    serie = [0.0] * 6 + [3.0] * 12 + [0.0] * 6
    assert lluvia_maxima_12h(serie) == 36.0
    assert lluvia_maxima_12h([1.0] * 5) == 5.0
    assert lluvia_maxima_12h([]) == 0.0


def test_evaluar_corrida_sin_alertas():
    resultado = evaluar_corrida(
        tmax_c=30.0,
        tmin_c=18.0,
        precipitacion_horaria_mm=[0.5] * 24,
        uv_max=8.0,
        ozono_sup_max_ugm3=80.0,
    )
    assert resultado["hay_alerta"] is False
    assert resultado["motivos"] == []
    assert resultado["lluvia_24h_mm"] == 12.0


def test_evaluar_corrida_dispara_los_cuatro_umbrales():
    resultado = evaluar_corrida(
        tmax_c=34.5,
        tmin_c=21.0,
        precipitacion_horaria_mm=[3.0] * 12 + [0.0] * 12,
        uv_max=11.0,
        ozono_sup_max_ugm3=100.0,
    )
    assert resultado["alerta_calor"] is True
    assert resultado["alerta_lluvia"] is True
    assert resultado["alerta_uv"] is True
    assert resultado["alerta_ozono"] is True
    assert resultado["hay_alerta"] is True
    assert len(resultado["motivos"]) == 4


def test_evaluar_corrida_no_alerta_apenas_debajo():
    resultado = evaluar_corrida(
        tmax_c=34.4,
        tmin_c=19.0,
        precipitacion_horaria_mm=[2.4] * 12 + [0.0] * 12,
        uv_max=10.9,
        ozono_sup_max_ugm3=99.9,
    )
    assert resultado["hay_alerta"] is False


def _workflow():
    ruta = N8N / "workflow-alertas-clima-jujuy.json"
    assert ruta.exists(), "falta el workflow exportado"
    return json.loads(ruta.read_text(encoding="utf-8"))


def test_workflow_json_tiene_nodos_esperados_y_sin_credenciales():
    wf = _workflow()
    nombres = {n["name"] for n in wf["nodes"]}
    tipos = {n["type"] for n in wf["nodes"]}
    assert "n8n-nodes-base.scheduleTrigger" in tipos
    assert "n8n-nodes-base.httpRequest" in tipos
    assert "n8n-nodes-base.code" in tipos
    assert "n8n-nodes-base.postgres" in tipos
    assert "n8n-nodes-base.if" in tipos
    assert "n8n-nodes-base.telegram" in tipos
    assert "n8n-nodes-base.emailSend" in tipos
    assert any("Schedule" in n or "diario" in n.lower() or "cada" in n.lower() for n in nombres)
    texto = json.dumps(wf)
    assert "credentials" not in texto or all(
        "data" not in (n.get("credentials") or {}) for n in wf["nodes"]
    )
    for nodo in wf["nodes"]:
        creds = nodo.get("credentials") or {}
        for cred in creds.values():
            assert "data" not in cred
            assert set(cred) <= {"id", "name"}
    assert TELEGRAM_TOKEN.search(texto) is None
    assert SECRETO.search(texto) is None
    codigo = next(n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.code")
    js = codigo["parameters"]["jsCode"]
    assert "34.5" in js
    assert "30" in js
    assert "11" in js
    assert "100" in js
    assert "-24.25" in js or "-24.25" in texto
    assert "ENVIAR_ALERTAS" in js or "enviar_alertas" in js
    telegram = next(n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.telegram")
    email = next(n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.emailSend")
    assert telegram.get("disabled") is True
    assert email.get("disabled") is True


def test_compose_y_env_example_sin_secretos_reales():
    compose = (N8N / "docker-compose.yml").read_text(encoding="utf-8")
    env = (N8N / ".env.example").read_text(encoding="utf-8")
    schema = (N8N / "sql" / "schema.sql").read_text(encoding="utf-8")
    assert "postgres" in compose
    assert "n8n" in compose
    assert "POSTGRES_PASSWORD" in compose or "POSTGRES_PASSWORD" in env
    assert "N8N_ENCRYPTION_KEY" in env
    assert "cambiar" in env.lower() or "changeme" in env.lower() or "reemplazar" in env.lower()
    assert "corridas_clima_jujuy" in schema
    assert "timestamptz" in schema
    for texto in (compose, env, schema):
        assert TELEGRAM_TOKEN.search(texto) is None
        assert "sk-" not in texto


def test_readme_n8n_en_espanol_cubre_lo_pedido():
    readme = (N8N / "README.md").read_text(encoding="utf-8")
    for fragmento in (
        "Schedule",
        "Open-Meteo",
        "Postgres",
        "Telegram",
        "n8n Cloud",
        "34.5",
        "mermaid",
        "220",
    ):
        assert fragmento in readme
    principal = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "automatizacion/n8n" in principal


@pytest.mark.integration
def test_open_meteo_forecast_y_calidad_aire_responden_para_jujuy():
    params = {
        "latitude": LATITUD_JUJUY,
        "longitude": LONGITUD_JUJUY,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "hourly": "precipitation",
        "timezone": "America/Argentina/Jujuy",
        "forecast_days": 1,
    }
    forecast = requests.get("https://api.open-meteo.com/v1/forecast", params=params, timeout=30)
    if forecast.status_code == 429:
        forecast = requests.get("https://api.open-meteo.com/v1/gfs", params=params, timeout=30)
    if forecast.status_code == 429:
        met = requests.get(
            "https://api.met.no/weatherapi/locationforecast/2.0/compact",
            params={"lat": LATITUD_JUJUY, "lon": LONGITUD_JUJUY},
            headers={"User-Agent": "ozono-clima-jujuy/1.0 (automatizacion n8n; datos abiertos)"},
            timeout=30,
        )
        met.raise_for_status()
        serie = met.json()["properties"]["timeseries"]
        assert serie
        assert "air_temperature" in serie[0]["data"]["instant"]["details"]
    else:
        forecast.raise_for_status()
        diario = forecast.json()["daily"]
        assert diario["temperature_2m_max"][0] is not None
        assert len(forecast.json()["hourly"]["precipitation"]) >= 12

    aire = requests.get(
        "https://air-quality-api.open-meteo.com/v1/air-quality",
        params={
            "latitude": LATITUD_JUJUY,
            "longitude": LONGITUD_JUJUY,
            "hourly": "uv_index,ozone",
            "timezone": "America/Argentina/Jujuy",
            "forecast_days": 1,
        },
        timeout=30,
    )
    aire.raise_for_status()
    horario = aire.json()["hourly"]
    assert any(v is not None for v in horario["uv_index"])
    assert any(v is not None for v in horario["ozone"])
