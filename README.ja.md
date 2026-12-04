<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · [Русский](README.ru.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Português](README.pt-BR.md) · **日本語** · [한국어](README.ko.md) · [简体中文](README.zh-CN.md)

**開発中** · [カタログ](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [開発計画 · RU](docs/hospital-sdk-plan.md)

病棟での呼び出し、機器の移動、勤務の引き継ぎをシミュレーションする病院のデジタルツインです。

インストール可能な版はまだありません。最初のデモは架空のデータを使い、オフラインで動作する予定です。

**[依存関係](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · 最初のシナリオ

病室 204 と廊下を仮想ゲートウェイ 2 台でカバーします。リストバンドからの呼び出しに職員がバッジで応答します。車椅子にはタグを付けます。

イベントが重複しても依頼は 1 件のままです。入室だけでは完了しません。信頼できる信号が 20 秒間途絶えると位置は不明になり、新しい一致した観測が 2 回続くと復帰します。

## スクリーンショット

[![Hospital SDK · Studio](docs/screenshots/h01/nativeview.png)](docs/screenshots/README.md)

[Studio のフロア図とシフト](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[既存の病院計画ツール · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.ja.md)

[MIT](LICENSE)
