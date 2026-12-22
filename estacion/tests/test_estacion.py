"""Pruebas de la estación que no necesitan el equipo. Uso: pytest estacion"""
import sys
from pathlib import Path

import pandas as pd
import pytest

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI.parent / "firmware")]

import calculos  # noqa: E402
import cola  # noqa: E402
import descargar  # noqa: E402


def test_sht31():
    assert calculos.crc8(b"\xbe\xef") == 0x92  # ejemplo de la hoja de datos
    d = b"\x66\x66" + bytes([calculos.crc8(b"\x66\x66")]) + b"\x80\x00" + bytes([calculos.crc8(b"\x80\x00")])
    t, h = calculos.convertir_sht31(d)
    assert t == pytest.approx(25.0, abs=0.01) and h == pytest.approx(50.0, abs=0.01)
    with pytest.raises(ValueError):
        calculos.convertir_sht31(d[:5] + b"\x00")


def test_fila_no_inventa_datos():
    f = calculos.fila((2026, 12, 22, 3, 0, 5, 0, 0), None, None, 0, None)
    assert f["field1"] == f["field2"] == f["field4"] == ""
    assert f["field3"] == "0.000"
    assert f["created_at"] == "2026-12-22T03:00:05Z"


def test_cola(tmp_path, monkeypatch):
    a = str(tmp_path / "p.txt")
    assert cola.primera(a) is None
    cola.agregar({"n": 1}, a)
    with open(a, "a") as f:
        f.write('{"n": 9')  # apagón en medio de una escritura
    cola.agregar({"n": 2}, a)
    vistos = []
    while (x := cola.primera(a)):
        vistos.append(x[0]["n"])
        cola.avanzar(x[1], a)
    assert vistos == [1, 2] and not Path(a).exists()

    monkeypatch.setattr(cola, "MAXIMO", 1000)
    for n in range(500):
        cola.agregar({"n": n}, a)
    assert Path(a).stat().st_size < 1100
    vistos = []
    while (x := cola.primera(a)):
        vistos.append(x[0]["n"])
        cola.avanzar(x[1], a)
    assert vistos == list(range(vistos[0], 500))


def feeds(inicio, n, lluvia=lambda t: 0):
    ts = pd.date_range(inicio, periods=n, freq="10min") + pd.Timedelta(seconds=8)
    return [{"created_at": f"{t:%Y-%m-%dT%H:%M:%SZ}", "field1": str(20 + t.hour / 10), "field2": "50",
             "field3": str(lluvia(t)), "field4": "3"} for t in ts]


def test_lluvia_usa_la_ventana_del_smn():
    # Llueve en la lectura de las 12:00 UTC del 16 (día 15) y en la siguiente (día 16)
    def lluvia(t):
        return {"2026-12-16 12:00": 5, "2026-12-16 12:10": 7}.get(f"{t:%Y-%m-%d %H:%M}", 0)

    r = descargar.resumir(descargar.limpiar(feeds("2026-12-15 03:00", 144 * 3, lluvia)))
    assert r.lluvia_mm["2026-12-15"] == 5
    assert r.lluvia_mm["2026-12-16"] == 7
    assert r.temp_c["2026-12-15"] == 21.8  # 15 h de Argentina = 18 UTC


def test_dias_incompletos_y_valores_imposibles():
    f = feeds("2026-12-15 03:00", 60)
    f[0]["field1"], f[1]["field1"] = "-45", None
    d = descargar.limpiar(f + f[:3])
    assert len(d) == 60 and d.temp_c.isna().sum() == 2
    r = descargar.resumir(d)
    assert r.lluvia_mm.isna().all() and r.tmax_c.isna().all()


def test_exportar_oculta_la_ubicacion_exacta():
    r = descargar.resumir(descargar.limpiar(feeds("2026-12-15 03:00", 60)))
    s = descargar.exportar(r, "Prueba", -24.18765, -65.30123)
    assert (s["lat"], s["lon"]) == (-24.19, -65.3)
    assert s["lecturas"][0]["fecha"] == "2026-12-15" and s["lecturas"][0]["lluvia_mm"] is None
