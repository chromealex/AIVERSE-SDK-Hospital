<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/on-dark.svg">
  <img src="docs/brand/on-light.svg" width="540" alt="Hospital SDK for AIVERSE ENGINE">
</picture>

[English](README.md) · [Русский](README.ru.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Français](README.fr.md) · [Português](README.pt-BR.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **简体中文**

**预览版** · [目录](https://github.com/chromealex/AIVERSE-PACKAGES/tree/main/plugins) · [开发计划 · RU](docs/hospital-sdk-plan.md)

医院数字孪生，用于模拟病房呼叫、设备移动和交接班。

适用于 macOS · Apple Silicon 的**预览版 0.2.0** — [下载](https://github.com/chromealex/AIVERSE-SDK-Hospital/releases/tag/v0.2.0)。仅使用虚构数据，不是医疗器械。请先安装 [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3)，退出 Studio 和 MCP，解压后运行 `install.command`（或 `python3 package.py install`），然后重启。需要支持依赖插件的 Studio 版本，见 [engine.lock.json](engine.lock.json)。卸载时先移除 Hospital，再移除 Medical。

**[依赖项](dependencies.json)** · [Medical SDK 1.5.3](https://github.com/chromealex/AIVERSE-SDK-Medical/releases/tag/v1.5.3) · [AIVERSE](https://github.com/chromealex/AIVERSE)

## H01 · 首个场景

两个虚拟网关覆盖 204 病房和走廊。手环发出呼叫，工作人员用胸牌接单。轮椅配有定位标签。

重复投递事件只保留一个请求。进入病房不会自动结束任务。可靠信号中断 20 秒后，位置变为未知。连续两次新的观测结果一致后恢复定位。

## 截图

[![Hospital SDK · Studio](docs/screenshots/h01/soft/wide.png)](docs/screenshots/README.md)

[Studio 楼层平面图和班次](docs/screenshots/README.md) · [AiverseGame](docs/screenshots/h01/player.png) · [SMAA](docs/screenshots/h01/warddetail.png)

[现有医院规划工具 · Hospital Lab ↗](https://github.com/chromealex/AIVERSE-SDK-Medical/blob/main/README.zh-CN.md)

[MIT](LICENSE)
