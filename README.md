<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

**English** · [Русский](README.ru.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Português](README.pt-BR.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

**In development** · [Catalog](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [Implementation plan · RU](docs/hospital-sdk-plan.md)

[Valley hospital · Studio projects](examples/Valley-Studio.zip) · [Screenshots and source map](docs/valley.md) · [Ocean ward](docs/ocean-b.md)

A hospital digital twin for simulating ward calls, equipment tracking and shift handovers.

No installable release yet. The first demo uses fictional data and runs offline.

**[Dependency](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · First scenario

Room 204 and the corridor have two virtual gateways. A wristband sends a call and a staff member accepts it with a badge. A tag identifies a wheelchair.

A duplicate event must leave a single request open. Entering the room must not close it. After 20 seconds without a reliable signal the location becomes unknown. Two fresh matching observations restore it.

## Screenshots

[![Hospital SDK · Studio](docs/screenshots/h01/nativeview.png)](docs/screenshots/README.md)

[Studio floor editor and shift review](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[Current hospital planning tools · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.md)

[MIT](LICENSE)
