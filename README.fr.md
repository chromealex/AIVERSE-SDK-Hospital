<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · [Русский](README.ru.md) · [Deutsch](README.de.md) · [Español](README.es.md) · **Français** · [Português](README.pt-BR.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

**Préversion** · [Catalogue](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [Plan de développement · RU](docs/hospital-sdk-plan.md)

Jumeau numérique d’un hôpital pour simuler les appels, les déplacements du matériel et les relèves.

**Préversion 0.2.0** pour macOS · Apple Silicon — [télécharger](https://github.com/chromealex/AIVERSE-SDK-Hospital/releases/tag/v0.2.0). Données fictives uniquement, pas un dispositif médical. Installez d’abord [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3), quittez Studio et MCP, décompressez l’archive et lancez `install.command` (ou `python3 package.py install`), puis redémarrez. Nécessite une version de Studio prenant en charge les plugins dépendants, voir [engine.lock.json](engine.lock.json). Retirez Hospital avant Medical.

**[Dépendance](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · Premier scénario

Deux passerelles virtuelles couvrent la chambre 204 et le couloir. Un bracelet envoie un appel que le soignant accepte avec son badge. Une étiquette identifie un fauteuil roulant.

La réception en double laisse une seule demande ouverte. L’entrée dans la chambre ne la clôt pas. Après 20 secondes sans signal fiable, la position devient inconnue. Deux observations récentes concordantes la rétablissent.

## Captures d’écran

[![Hospital SDK · Studio](docs/screenshots/h01/soft/wide.png)](docs/screenshots/README.md)

[Plan et service dans Studio](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[Outils actuels de planification hospitalière · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.fr.md)

[MIT](LICENSE)
