# Estación propia

Mide temperatura, humedad, lluvia y UV cada 10 minutos y manda los datos a internet. **Todavía no se armó:** el programa se probó con sensores simulados, no con el equipo real.

## Qué hace falta

| Pieza | Para qué | Detalle |
| --- | --- | --- |
| ESP32 DevKit | Leer los sensores y enviar los datos | Con conector USB |
| Módulo SHT31 | Temperatura y humedad | Dirección I²C `0x44` |
| Módulo LTR390 | UV | Dirección I²C `0x53`. Reemplaza al VEML6075, que [dejó de fabricarse](https://community.st.com/t5/mems-sensors/veml6075-uva-uvb-sensor-obsolete-already/td-p/329366) |
| Pluviómetro de balancín | Lluvia | De contacto simple. El [de SparkFun](https://www.sparkfun.com/rain-gauge.html) marca 0,2794 mm por vuelco |
| Abrigo meteorológico de platos | Proteger el SHT31 del sol y la lluvia | Sin abrigo, la temperatura no sirve |
| Caja estanca, cable y fuente USB de 5 V | Armado | Mejor con una batería USB que siga dando energía mientras se carga |

## Conexiones

| ESP32 | SHT31 | LTR390 | Pluviómetro |
| --- | --- | --- | --- |
| 3V3 | VIN | VIN | |
| GND | GND | GND | un cable |
| GPIO 21 | SDA | SDA | |
| GPIO 22 | SCL | SCL | |
| GPIO 27 | | | el otro cable |

Si el cable del pluviómetro es largo, agregá una resistencia de 10 kΩ entre GPIO 27 y 3V3.

## Dónde ponerla

- **Temperatura:** a 1,5 m del piso, sobre pasto o tierra, lejos de paredes y techos.
- **Lluvia:** nivelada, y separada de cada árbol o pared por al menos el doble de su altura.
- **UV:** mirando hacia arriba, sin sombra. Una tapa de vidrio o plástico común bloquea parte del UV.

## Puesta en marcha

1. Creá un canal en [ThingSpeak](https://thingspeak.mathworks.com) con cuatro campos, en este orden: temperatura, humedad, lluvia, UV. Hacelo público y **no cargues la ubicación**. La licencia gratuita es para uso no comercial y permite [3 millones de mensajes por año](https://thingspeak.mathworks.com/pages/license_faq); la estación usa unos 53.000.
2. Instalá [MicroPython](https://micropython.org/download/ESP32_GENERIC/) en el ESP32.
3. Copiá `firmware/config_ejemplo.py` como `firmware/config.py` y completá la red Wi-Fi y la clave de escritura del canal. Ese archivo no se sube al repositorio.
4. Pasá el programa al equipo:

   ```bash
   pip install mpremote
   cd estacion/firmware
   mpremote cp calculos.py cola.py sensores.py config.py main.py : + reset
   ```

5. A los 10 minutos tiene que aparecer la primera medición en el canal.

## Calibrar

- **Lluvia:** volcá despacio una cantidad conocida de agua y contá los vuelcos. Los milímetros por vuelco son `mililitros × 10 / (área de la boca en cm² × vuelcos)`. Anotá el valor en `MM_POR_VUELCO`.
- **Temperatura:** compará unos días con la estación Jujuy U.N. o Jujuy Aero del SMN. La diferencia de altura también cuenta.
- **UV:** es una estimación. Un sensor de este tipo no reemplaza a un medidor calibrado, así que no lo uses para decidir cuánto tiempo estar al sol.

## Pasar los datos al proyecto

```bash
python estacion/descargar.py --canal 123456 --lat -24.19 --lon -65.30
```

Genera `datos/estacion_propia.csv` y `docs/data/estacion_propia.json`, que es el archivo que lee el tablero web. La ubicación se redondea a dos decimales, cerca de 1 km, porque el repositorio es público.

| Campo | Qué es |
| --- | --- |
| `temp_c`, `humedad_pct` | Valor de las 15 h, como en el resto del proyecto |
| `tmax_c`, `tmin_c` | Máxima y mínima del día |
| `lluvia_mm` | Lluvia de 9 a 9 h, la misma ventana que usa el SMN |
| `uv_index` | Máximo del día |
| `lecturas` | Mediciones recibidas; un día completo tiene 144 |

La máxima, la mínima y la lluvia quedan vacías si falta más del 20 % del día.

## Si algo falla

- **Sin Wi-Fi o sin internet:** guarda unos 14 días de mediciones y las manda cuando vuelve la conexión.
- **Un sensor no responde:** ese dato va vacío; los demás se siguen enviando.
- **Se corta la luz:** se pierde la lluvia de los últimos 10 minutos y lo que caiga hasta que vuelva. Al arrancar, necesita internet para tomar la hora.

## Pruebas

```bash
pytest estacion
```
