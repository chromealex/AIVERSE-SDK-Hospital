<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · [Русский](README.ru.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · **Português** · [日本語](README.ja.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

**Prévia** · [Catálogo](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [Plano de desenvolvimento · RU](docs/hospital-sdk-plan.md)

Gêmeo digital de um hospital para simular chamados, movimentação de equipamentos e passagem de plantão.

**Prévia 0.2.0** para macOS · Apple Silicon — [baixar](https://github.com/chromealex/AIVERSE-SDK-Hospital/releases/tag/v0.2.0). Apenas dados fictícios, não é um dispositivo médico. Instale primeiro o [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3), feche o Studio e o MCP, descompacte o arquivo e execute `install.command` (ou `python3 package.py install`); depois reinicie. Requer uma versão do Studio com suporte a plugins dependentes, veja [engine.lock.json](engine.lock.json). Remova o Hospital antes do Medical.

**[Dependência](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · Primeiro cenário

Dois gateways virtuais cobrem o quarto 204 e o corredor. Uma pulseira envia um chamado que um profissional aceita pelo crachá. Uma etiqueta identifica uma cadeira de rodas.

A entrega duplicada mantém apenas uma solicitação aberta. Entrar no quarto não a encerra. Após 20 segundos sem sinal confiável, a localização fica desconhecida. Duas observações recentes e coincidentes a restabelecem.

## Capturas de tela

[![Hospital SDK · Studio](docs/screenshots/h01/soft/wide.png)](docs/screenshots/README.md)

[Planta e turno no Studio](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[Ferramentas atuais de planejamento hospitalar · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.pt-BR.md)

[MIT](LICENSE)
