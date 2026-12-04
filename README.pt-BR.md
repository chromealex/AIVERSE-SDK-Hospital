<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · [Русский](README.ru.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · **Português** · [日本語](README.ja.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

**Em desenvolvimento** · [Catálogo](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [Plano de desenvolvimento · RU](docs/hospital-sdk-plan.md)

Gêmeo digital de um hospital para simular chamados, movimentação de equipamentos e passagem de plantão.

Ainda não há versão instalável. A primeira demonstração foi planejada para uso offline com dados fictícios.

**[Dependência](dependencies.json)** · [Medical SDK 1.5.2](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.2) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · Primeiro cenário

Dois gateways virtuais cobrem o quarto 204 e o corredor. Uma pulseira envia um chamado que um profissional aceita pelo crachá. Uma etiqueta identifica uma cadeira de rodas.

A entrega duplicada mantém apenas uma solicitação aberta. Entrar no quarto não a encerra. Após 20 segundos sem sinal confiável, a localização fica desconhecida. Duas observações recentes e coincidentes a restabelecem.

## Capturas de tela

Quando a demonstração estiver disponível, as primeiras capturas mostrarão o mapa, o aceite do chamado e o retorno do sinal.

[Ferramentas atuais de planejamento hospitalar · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.pt-BR.md)

[MIT](LICENSE)
