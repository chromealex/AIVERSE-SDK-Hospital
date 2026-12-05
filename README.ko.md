<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · [Русский](README.ru.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Português](README.pt-BR.md) · [日本語](README.ja.md) · **한국어** · [简体中文](README.zh-CN.md)

**프리뷰** · [카탈로그](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [개발 계획 · RU](docs/hospital-sdk-plan.md)

병동 호출, 장비 이동, 근무 인수인계를 시뮬레이션하는 병원 디지털 트윈입니다.

macOS · Apple Silicon용 **프리뷰 0.1.0** — [다운로드](https://github.com/chromealex/AIVERSE-SDK-Hospital/releases/tag/v0.1.0). 가상 데이터 전용이며 의료기기가 아닙니다. 먼저 [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3)을 설치하고 Studio와 MCP를 종료한 뒤 압축을 풀어 `install.command`(또는 `python3 package.py install`)를 실행하고 다시 시작하세요. 종속 플러그인을 지원하는 Studio 빌드가 필요합니다([engine.lock.json](engine.lock.json) 참고). 제거할 때는 Hospital을 먼저 제거하세요.

**[의존성](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · 첫 시나리오

두 가상 게이트웨이가 204호 병실과 복도를 담당합니다. 팔찌가 호출을 보내면 직원이 배지로 수락합니다. 휠체어에는 태그가 부착됩니다.

이벤트가 중복 전달되어도 요청은 한 건만 유지됩니다. 입실만으로는 요청이 종료되지 않습니다. 신뢰할 수 있는 신호가 20초 동안 없으면 위치를 알 수 없게 됩니다. 새 관측 결과가 연속 두 번 일치하면 위치가 복구됩니다.

## 스크린샷

[![Hospital SDK · Studio](docs/screenshots/h01/soft/wide.png)](docs/screenshots/README.md)

[Studio 평면도 및 근무 시나리오](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[기존 병원 계획 도구 · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.ko.md)

[MIT](LICENSE)
