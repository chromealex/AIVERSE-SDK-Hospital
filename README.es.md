<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · [Русский](README.ru.md) · [Deutsch](README.de.md) · **Español** · [Français](README.fr.md) · [Português](README.pt-BR.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

**Vista previa** · [Catálogo](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [Plan de desarrollo · RU](docs/hospital-sdk-plan.md)

Gemelo digital de un hospital para simular llamadas de pacientes, movimientos de equipos y cambios de turno.

**Vista previa 0.1.0** para macOS · Apple Silicon — [descargar](https://github.com/chromealex/AIVERSE-SDK-Hospital/releases/tag/v0.1.0). Solo datos ficticios, no es un producto sanitario. Instala primero [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3), cierra Studio y MCP, descomprime el archivo y ejecuta `install.command` (o `python3 package.py install`); luego reinicia. Requiere una versión de Studio con soporte de plugins dependientes, consulta [engine.lock.json](engine.lock.json). Desinstala Hospital antes que Medical.

**[Dependencia](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · Primer escenario

Dos pasarelas virtuales cubren la habitación 204 y el pasillo. Una pulsera envía una llamada que un profesional acepta con su credencial. Una etiqueta identifica una silla de ruedas.

La entrega duplicada mantiene una sola solicitud abierta. Entrar en la habitación no la cierra. Tras 20 segundos sin señal fiable, la ubicación pasa a ser desconocida. Dos observaciones recientes coincidentes la restablecen.

## Capturas de pantalla

[![Hospital SDK · Studio](docs/screenshots/h01/soft/wide.png)](docs/screenshots/README.md)

[Plano y turno en Studio](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[Herramientas actuales de planificación hospitalaria · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.es.md)

[MIT](LICENSE)
