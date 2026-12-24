"""Mediciones pendientes, guardadas en la memoria del ESP32 para no perderlas sin Wi-Fi o sin luz.

Se leen de a una, porque el archivo completo no entra en la RAM. Un segundo archivo guarda
hasta dónde se envió.
"""
import json
import os

ARCHIVO = "pendientes.txt"
MAXIMO = 300000  # bytes: unos 14 días con una medición cada 10 minutos


def _tamano(archivo):
    try:
        return os.stat(archivo)[6]
    except OSError:
        return 0


def _posicion(archivo):
    try:
        with open(archivo + ".pos") as f:
            return int(f.read())
    except (OSError, ValueError):
        return 0


def _borrar(archivo):
    for a in (archivo + ".pos", archivo):
        try:
            os.remove(a)
        except OSError:
            pass


def _compactar(archivo):
    """Descarta lo enviado y, si hace falta, lo más viejo, hasta quedar en la mitad del máximo."""
    desde = max(_posicion(archivo), _tamano(archivo) - MAXIMO // 2)
    with open(archivo, "rb") as f, open(archivo + ".tmp", "wb") as g:
        f.seek(desde)
        if desde != _posicion(archivo):
            f.readline()  # línea cortada
        while True:
            linea = f.readline()
            if not linea:
                break
            g.write(linea)
    _borrar(archivo)
    os.rename(archivo + ".tmp", archivo)


def agregar(x, archivo=ARCHIVO):
    if _tamano(archivo) > MAXIMO:
        _compactar(archivo)
    with open(archivo, "a") as f:
        f.write("\n" + json.dumps(x) + "\n")  # el primer salto aísla una línea cortada por un apagón


def primera(archivo=ARCHIVO):
    """Devuelve (medición, posición siguiente) o None si no queda nada por enviar."""
    try:
        with open(archivo, "rb") as f:
            f.seek(_posicion(archivo))
            while True:
                linea = f.readline()
                if not linea:
                    break
                try:
                    return json.loads(linea), f.tell()
                except ValueError:
                    pass  # vacía o cortada
    except OSError:
        return None
    _borrar(archivo)
    return None


def avanzar(posicion, archivo=ARCHIVO):
    with open(archivo + ".pos", "w") as f:
        f.write(str(posicion))
