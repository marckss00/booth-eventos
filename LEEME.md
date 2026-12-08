# Booth Eventos

Photobooth sencillo para la Surface: portada con el diseño del evento → 2 fotos con cuenta regresiva → hoja 4x6 (foto 1 ×2 arriba, foto 2 ×2 abajo) → imprime en la Selphy más desocupada → respaldo en la microSD.

## Instalar en una Surface (Reynosa, Hidalgo o cualquiera)
1. Descarga **BoothEventos-Setup-x.y.z.exe** de la página de Releases del repo `marckss00/booth-eventos` en GitHub.
2. Ábrelo → Siguiente → Instalar. No pide administrador ni Python.
3. Queda el acceso directo **Booth Eventos** en el escritorio.

Cada Surface guarda **sus propios** ajustes y diseños en `%APPDATA%\BoothEventos` (impresoras, microSD, PIN, idioma, diseños calibrados). Las actualizaciones nunca los tocan.

## Actualizar
Configuración → **Actualizaciones → Buscar actualización** → Sí. Descarga, se cierra, se instala y se vuelve a abrir sola.
Al abrir, la app revisa en segundo plano y avisa en la portada si hay versión nueva (no instala nada sin que tú lo pidas). Sin internet funciona igual.

## Publicar una versión nueva (desarrollo en Z:\claude\booth-eventos)
1. Cambia `VERSION` en `version.py` (ej. `1.2.0`).
2. Sube los cambios a GitHub y crea el tag `v1.2.0`.
3. GitHub Actions compila el .exe en Windows, arma el instalador y lo publica en Releases (~5 min).
4. Las Surface lo ven en "Buscar actualización".

## Preparar el equipo (una vez por Surface)
- **digiCamControl**: instálalo, conecta la M50 al hub y en *File → Settings → Webserver* activa **Use web server** (puerto 5513).
- **M50**: calidad **JPEG**.
- **Selphy**: en *Preferencias de impresión* de cada una deja como predeterminado **Postcard / 4x6 sin bordes**.
- **TV/QR (opcional)**: la primera vez Windows pregunta si permite la red para Booth Eventos → **Permitir** (redes privadas).

## Uso
- **Configuración**: 5 toques en la esquina superior derecha de la portada (o Esc) → PIN (inicial **1234**). F11 alterna pantalla completa.
- Antes de cada evento: nombre y fecha, **Diseño → Buscar…** (se copia a la Surface) → **Calibrar cuadros** (1A/1B = foto 1, 2A/2B = foto 2; el cuadrito azul cambia el tamaño) → Selphy 1 y 2 → **Probar** → carpeta de la microSD → modo de cámara → idioma.
- Modos de cámara: **digiCamControl** (el invitado dispara), **Carpeta** (el fotógrafo dispara con EOS Utility), **Prueba** (sin cámara).

## Dónde queda todo (microSD)
```
E:\BoothEventos\<Evento>\
   camara\       lo que baja digiCamControl
   originales\   foto 1 y 2 de cada sesión
   hojas\        hoja final 4x6 a 300 dpi
```

## Opcionales (red local, sin internet)
Surface, TV y celulares en el **mismo WiFi** (router del booth).
- **TV**: en el navegador de la TV abre `http://<ip-surface>:8080/tv` (Configuración muestra la dirección exacta).
- **QR**: la vista previa muestra (1) QR para conectarse al WiFi del booth y (2) QR para descargar la hoja.

## Para desarrollo (sin instalar)
`INSTALAR.bat` (una vez) y luego `INICIAR_PRUEBA_VENTANA.bat` desde Z:\claude\booth-eventos.
