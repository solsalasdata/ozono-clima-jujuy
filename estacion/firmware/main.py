"""Estación meteorológica: mide cada 10 minutos, guarda y envía a ThingSpeak."""
import time

import cola
import config
import network
import ntptime
import requests
from calculos import fila
from machine import I2C, WDT, Pin
from sensores import LTR390, SHT31, Pluviometro

CADA_S = 600
ENTRE_ENVIOS_S = 20  # ThingSpeak gratuito acepta uno cada 15 s
SIGUE_HORA_S = 86400
RECHAZOS = 5  # intentos antes de saltear una medición que ThingSpeak no acepta

perro = WDT(timeout=120000)  # reinicia el equipo si se cuelga
wifi = network.WLAN(network.STA_IF)
i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)
lluvia = Pluviometro(27)


def conectar():
    if wifi.isconnected():
        return True
    try:
        wifi.active(True)
        wifi.connect(config.WIFI_RED, config.WIFI_CLAVE)
    except OSError:
        return False
    for _ in range(20):
        if wifi.isconnected():
            return True
        time.sleep(1)
    wifi.disconnect()
    return False


def ajustar_hora():
    try:
        ntptime.settime()  # UTC
        return True
    except (OSError, OverflowError):
        return False


def medir(leer):
    """Hasta tres intentos. Si falla, devuelve None para no inventar un valor."""
    for _ in range(3):
        try:
            return leer()
        except (OSError, ValueError) as e:
            print("sensor:", e)
            time.sleep_ms(200)
    return None


def enviar(x):
    """True si entró, False si ThingSpeak la rechazó y None si no hubo respuesta válida."""
    r = None
    try:
        datos = "&".join("%s=%s" % (k, v.replace(":", "%3A")) for k, v in x.items() if v != "")
        r = requests.post("https://api.thingspeak.com/update", timeout=20,
                          data="api_key=%s&%s" % (config.THINGSPEAK_CLAVE_ESCRITURA, datos),
                          headers={"Content-Type": "application/x-www-form-urlencoded"})
        return r.text.strip() != "0" if r.status_code == 200 else None
    except Exception as e:
        print("envío:", e)
        return None
    finally:
        if r:
            r.close()


def main():
    while not (conectar() and ajustar_hora()):  # sin hora, los datos no sirven
        perro.feed()
        time.sleep(10)
    hora_ajustada = proximo_envio = time.time()
    rechazos = 0
    proxima = (time.time() // CADA_S + 1) * CADA_S
    while True:
        perro.feed()
        if time.time() >= proxima:
            vuelcos = lluvia.vuelcos
            th = medir(lambda: SHT31(i2c).leer()) or (None, None)
            uv = medir(lambda: LTR390(i2c).leer(config.FACTOR_VENTANA_UV))
            cola.agregar(fila(time.gmtime(), th[0], th[1], vuelcos, uv, config.MM_POR_VUELCO))
            lluvia.descontar(vuelcos)
            proxima = (time.time() // CADA_S + 1) * CADA_S
        if time.time() >= proximo_envio:
            x = cola.primera()
            if x and conectar():
                perro.feed()
                resultado = enviar(x[0])
                rechazos = rechazos + 1 if resultado is False else 0
                if resultado or rechazos >= RECHAZOS:
                    cola.avanzar(x[1])
                    rechazos = 0
            if time.time() - hora_ajustada > SIGUE_HORA_S and wifi.isconnected() and ajustar_hora():
                hora_ajustada = time.time()
            proximo_envio = time.time() + ENTRE_ENVIOS_S
        time.sleep(1)


if __name__ == "__main__":
    main()
