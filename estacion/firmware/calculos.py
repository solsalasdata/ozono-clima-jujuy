"""Conversiones y control de datos. No usa el hardware, así que se puede probar en una computadora."""

MM_POR_VUELCO = 0.2794  # pluviómetro SparkFun; cambiar según el modelo y la calibración
CUENTAS_POR_UVI = 2300  # LTR390 con ganancia 18 y 20 bits


def crc8(datos):
    """CRC del SHT31: polinomio 0x31, valor inicial 0xFF."""
    crc = 0xFF
    for b in datos:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x31) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


def convertir_sht31(d):
    """Temperatura (°C) y humedad (%) a partir de los 6 bytes del sensor."""
    if len(d) != 6 or crc8(d[0:2]) != d[2] or crc8(d[3:5]) != d[5]:
        raise ValueError("lectura del SHT31 con errores")
    temp = -45 + 175 * ((d[0] << 8) | d[1]) / 65535
    hum = 100 * ((d[3] << 8) | d[4]) / 65535
    return temp, hum


def indice_uv(cuentas, factor_ventana=1.0):
    return cuentas / CUENTAS_POR_UVI * factor_ventana


def lluvia_mm(vuelcos, mm_por_vuelco=MM_POR_VUELCO):
    return vuelcos * mm_por_vuelco


def fila(momento, temp, hum, vuelcos, uv, mm_por_vuelco=MM_POR_VUELCO):
    """Campos para ThingSpeak. Lo que no se pudo medir va vacío, nunca como cero."""
    def texto(v, formato):
        return "" if v is None else formato % v

    return {
        "created_at": "%04d-%02d-%02dT%02d:%02d:%02dZ" % tuple(momento[:6]),
        "field1": texto(temp, "%.2f"),
        "field2": texto(hum, "%.1f"),
        "field3": texto(lluvia_mm(vuelcos, mm_por_vuelco), "%.3f"),
        "field4": texto(uv, "%.2f"),
    }
