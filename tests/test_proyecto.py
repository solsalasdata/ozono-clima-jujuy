"""Tests unitarios y de integridad de datos para ozono-clima-jujuy."""
import importlib
from pathlib import Path

import pandas as pd
import pytest

import comun

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "datos"


def test_indice_grilla_era5():
    assert comun.indice(90.0, 0.0) == (0, 0)
    assert comun.indice(0.0, 0.0) == (360, 0)
    fila_jujuy, col_jujuy = comun.indice(*comun.PUNTOS["jujuy"])
    assert 0 <= fila_jujuy < 721
    assert 0 <= col_jujuy < 1440
    assert (fila_jujuy, col_jujuy) == (457, 1179)


def test_esquema_era5_puntos():
    df = pd.read_csv(DATOS / "era5_puntos.csv", parse_dates=["time"])
    for col in ("var", "time", "jujuy", "laquiaca", "ushuaia", "hole_mkm2", "min_40S"):
        assert col in df.columns
    variables = set(df["var"].unique())
    assert {comun.OZONO, comun.TEMPERATURA, comun.LLUVIA}.issubset(variables)
    ozono_2026 = df[(df["var"] == comun.OZONO) & (df["time"] >= "2026-09-01")]["jujuy"]
    assert len(ozono_2026) > 50
    assert ozono_2026.min() > 220.0


def test_esquema_gfs():
    df = pd.read_csv(DATOS / "gfs.csv", parse_dates=["fecha"])
    for col in ("fecha", "t15", "o3", "lluvia", "tramos_lluvia"):
        assert col in df.columns
    assert len(df) >= 15
    assert df["t15"].notna().all()
    assert (df["lluvia"] >= 0).all()


def test_esquema_lluvia_historica():
    df = pd.read_csv(DATOS / "lluvia_8a15dic.csv")
    assert list(df.columns) == ["anio", "mm"]
    assert df["anio"].min() == 1991
    assert df["anio"].max() == 2026
    assert (df["mm"] >= 0).all()


def test_esquema_smn_si_existe():
    ruta = DATOS / "smn_jujuy_nov_dic_2026.csv"
    if not ruta.exists():
        pytest.skip("datos/smn_jujuy_nov_dic_2026.csv no está presente en esta rama")
    df = pd.read_csv(ruta)
    for col in ("fecha", "estacion", "t15_c", "lluvia_24h_12z_mm"):
        assert col in df.columns
    assert {"jujuy_aero", "jujuy_unju", "la_quiaca"}.issubset(set(df["estacion"].unique()))


def test_decodificar_rrr_synop():
    if not (RAIZ / "codigo" / "6_validar_smn.py").exists():
        pytest.skip("codigo/6_validar_smn.py aún no está en esta rama (ver PR #10)")
    mod = importlib.import_module("6_validar_smn")
    dec = mod.decodificar_rrr_synop
    assert dec("000") == 0.0
    assert dec("990") == 0.0  # traza
    assert dec("991") == 0.1
    assert dec("997") == 0.7
    assert dec("022") == 22.0
    assert dec("989") == 989.0
