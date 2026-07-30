# ESP32-S3 + iPhone: clasificador de hojas de vid

Proyecto alternativo e independiente para ejecutar el modelo TFLite Micro en
un ESP32-S3 generico. El iPhone funciona como camara e interfaz mediante Safari.

Este proyecto no reemplaza el desarrollo con la ESP32-S3-EYE y no modifica
ningun archivo de `C:\VID_AI`.

## Hardware verificado

- ESP32-S3 revision 0.2, doble nucleo a 240 MHz.
- 16 MB de flash.
- 8 MB de PSRAM octal.
- Puerto observado durante el desarrollo: COM13.

No flashee este firmware en una ESP32-S3-EYE: este proyecto no controla la
camara ni su pantalla.

## Flujo

1. El ESP32 crea la red `VID-IPHONE-AI`.
2. El iPhone se conecta usando la clave `vid-uva-2026`.
3. Safari abre `http://192.168.4.1`.
4. La pagina permite tomar o elegir una fotografia.
5. El navegador aplica un recorte cuadrado central y lo redimensiona a
   `160 x 160 RGB`.
6. Se envian exactamente 76,800 bytes al ESP32.
7. El ESP32 convierte RGB uint8 a la entrada int8 del modelo, ejecuta TFLite
   Micro y devuelve las cuatro probabilidades.

La fotografia original no se envia completa ni se guarda en la placa. Safari
muestra el mismo recorte de `160 x 160` que recibe la IA.

El modelo conserva este orden de clases:

1. bacteriana
2. mildiu
3. oidio
4. saludables

## Compilacion

El proyecto incluye copias locales de `esp-nn` y `esp-tflite-micro`, por lo que
la compilacion no necesita descargar componentes. En esta computadora:

```powershell
cd C:\Users\meyke\Documents\Codex\2026-07-06\te\ESP32_iPhone_AI
.\tools\build.ps1
```

El resultado queda en `firmware_bin`. No es necesario recompilar para flashear
el mismo firmware en la misma clase de placa.

## Flasheo

1. Cierre cualquier monitor serial que este usando COM13.
2. Conecte exclusivamente la placa ESP32-S3 generica.
3. Ejecute `FLASH_COM13.bat`.
4. Escriba exactamente `FLASH` cuando se solicite confirmacion.

```powershell
.\tools\flash_com13.ps1 -Port COM13
```

El script verifica que existan los tres binarios y no se ejecuta en silencio.
Cambie `COM13` solo si Windows asigna otro puerto.

## Uso desde el iPhone

1. Encienda el ESP32-S3 por USB o con una fuente estable de 5 V.
2. En el iPhone abra Ajustes > Wi-Fi.
3. Conectese a `VID-IPHONE-AI` con la clave `vid-uva-2026`.
4. Si iOS avisa que la red no tiene Internet, elija mantener la conexion.
5. Abra Safari y visite `http://192.168.4.1`.
6. Pulse Camara o Fototeca.
7. Compruebe el recorte cuadrado mostrado y pulse Analizar hoja.

Para una prueba consistente, use una sola hoja, fondo neutro, luz uniforme,
camara perpendicular y suficiente distancia para que la hoja no quede cortada.

## Datos tecnicos verificados

- Modelo: MobileNetV2 TFLite Micro int8 de 2,743,600 bytes.
- Entrada: `1 x 160 x 160 x 3`, RGB int8.
- Cuantizacion de entrada: `int8 = pixel_uint8 - 128`.
- Arena TFLite reservada en PSRAM: 1.5 MB.
- Firmware: 3,700,880 bytes.
- Particion de aplicacion: 8 MB; 56% permanece libre.
- Umbral provisional: confianza 60% y margen 15%.
- Consulte `BUILD_INFO.md` y `firmware_bin\sha256.csv` para trazabilidad.

## Limites

- Es una demostracion experimental, no un diagnostico agronomico definitivo.
- Se mantiene el modelo actual de cuatro clases, que todavia no contiene una
  clase `no_hoja`.
- El recorte es cuadrado y central. La hoja debe ocupar la mayor parte de la
  previsualizacion mostrada.
- Una confianza alta no corrige las limitaciones del dataset original.
- La red Wi-Fi es local y no ofrece acceso a Internet.
