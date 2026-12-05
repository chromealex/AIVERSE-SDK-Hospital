<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · **Русский** · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Português](README.pt-BR.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

**Предварительная версия** · [Каталог](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [План разработки · RU](docs/hospital-sdk-plan.md)

[Valley · вся больница](docs/valley.md) · [Скачать 3D-проекты для Studio](examples/Valley-Studio.zip) · [Ocean · блок B](docs/ocean-b.md)

Цифровой двойник больницы для моделирования вызовов, перемещения оборудования и передачи смены.

**Предварительная версия 0.1.0** для macOS · Apple Silicon — [скачать](https://github.com/chromealex/AIVERSE-SDK-Hospital/releases/tag/v0.1.0). Только вымышленные данные, не медицинское изделие. Сначала установите [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3), закройте Studio и MCP, распакуйте архив и запустите `install.command` (или `python3 package.py install`), затем перезапустите Studio. Нужна сборка Studio с поддержкой зависимых плагинов, см. [engine.lock.json](engine.lock.json). Удаляйте Hospital раньше Medical.

**[Зависимость](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · Первый сценарий

Два виртуальных шлюза обслуживают палату 204 и коридор. Браслет отправляет вызов, сотрудник принимает его с бейджа. На кресле установлена метка.

При повторной доставке события остаётся один запрос. Вход в палату его не закрывает. Через 20 секунд без надёжного сигнала позиция становится неизвестной. Для восстановления нужны два свежих согласованных наблюдения.

## Скриншоты

[![Hospital SDK · Studio](docs/screenshots/h01/soft/wide.png)](docs/screenshots/README.md)

[План этажа и смена в Studio](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[Доступные инструменты планирования больницы · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.ru.md)

[MIT](LICENSE)
