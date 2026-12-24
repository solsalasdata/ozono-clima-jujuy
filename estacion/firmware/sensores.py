"""Lectura de los sensores: SHT31 (temperatura y humedad), LTR390 (UV) y pluviómetro."""
import time

from calculos import convertir_sht31, indice_uv
from machine import Pin


class SHT31:
    def __init__(self, i2c, direccion=0x44):
        self.i2c, self.direccion = i2c, direccion

    def leer(self):
        self.i2c.writeto(self.direccion, b"\x24\x00")  # una medición, máxima precisión
        time.sleep_ms(20)
        return convertir_sht31(self.i2c.readfrom(self.direccion, 6))


class LTR390:
    def __init__(self, i2c, direccion=0x53):
        self.i2c, self.direccion = i2c, direccion
        if i2c.readfrom_mem(direccion, 0x06, 1)[0] >> 4 != 0xB:
            raise OSError("no se reconoce el LTR390")
        i2c.writeto_mem(direccion, 0x04, b"\x04")  # 20 bits, una medición cada 500 ms
        i2c.writeto_mem(direccion, 0x05, b"\x04")  # ganancia 18
        i2c.writeto_mem(direccion, 0x00, b"\x0a")  # modo UV encendido

    def leer(self, factor_ventana=1.0):
        for _ in range(20):
            if self.i2c.readfrom_mem(self.direccion, 0x07, 1)[0] & 0x08:
                d = self.i2c.readfrom_mem(self.direccion, 0x10, 3)
                return indice_uv(((d[2] & 0x0F) << 16) | (d[1] << 8) | d[0], factor_ventana)
            time.sleep_ms(100)
        raise OSError("el LTR390 no responde")


class Pluviometro:
    """Cuenta los vuelcos del balancín, sin contar los rebotes del contacto."""

    REBOTE_MS = 200

    def __init__(self, pin):
        self.vuelcos, self.ultimo = 0, time.ticks_ms()
        self.pin = Pin(pin, Pin.IN, Pin.PULL_UP)
        self.pin.irq(trigger=Pin.IRQ_FALLING, handler=self._vuelco)

    def _vuelco(self, _):
        ahora = time.ticks_ms()
        if time.ticks_diff(ahora, self.ultimo) > self.REBOTE_MS:
            self.vuelcos += 1
            self.ultimo = ahora

    def descontar(self, n):
        """Resta lo ya registrado, sin perder un vuelco que llegue en el medio."""
        import machine
        estado = machine.disable_irq()
        self.vuelcos -= n
        machine.enable_irq(estado)
