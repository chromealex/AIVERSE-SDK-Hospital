<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · [Русский](README.ru.md) · **Deutsch** · [Español](README.es.md) · [Français](README.fr.md) · [Português](README.pt-BR.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

**In Entwicklung** · [Katalog](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [Entwicklungsplan · RU](docs/hospital-sdk-plan.md)

Ein digitaler Zwilling des Krankenhauses zur Simulation von Stationsrufen, Gerätebewegungen und Schichtübergaben.

Noch kein Installationspaket verfügbar. Die erste Demo ist für den Offlinebetrieb mit fiktiven Daten vorgesehen.

**[Abhängigkeit](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · Erstes Szenario

Zwei virtuelle Gateways versorgen Zimmer 204 und den Flur. Ein Armband sendet einen Ruf, den eine Pflegekraft per Dienstausweis annimmt. Ein Rollstuhl trägt einen Ortungssender.

Ein doppelt zugestelltes Ereignis erzeugt nur einen Auftrag. Das Betreten des Zimmers beendet ihn nicht. Nach 20 Sekunden ohne zuverlässiges Signal ist der Standort unbekannt. Zwei neue übereinstimmende Messungen stellen ihn wieder her.

## Bildschirmfotos

[![Hospital SDK · Studio](docs/screenshots/h01/nativeview.png)](docs/screenshots/README.md)

[Grundriss und Schicht in Studio](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[Vorhandene Werkzeuge zur Krankenhausplanung · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.de.md)

[MIT](LICENSE)
