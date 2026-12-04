# H01 · Foundation · in progress

The editable project uses schema 1 and integer centimetres. One floor, deterministic seed 204, one virtual second per tick. Studio Plugin Manager, MCP and the headless runner share hospital_foundation. The project stores synthetic drafts and immutable runs separately. Only the demo source can write. No patient records or external services. Medical SDK 1.5.3 supplies the public Hospital Lab route operation. Legacy Studio can load Medical alone and requires the companion plugin host change to discover another package.

Acceptance follows the approved image, F1–F4 and C1–C3 in [the roadmap](hospital-sdk-plan.md). All checks deferred until the whole implementation is complete.

## Запуск H01

Для macOS arm64 используйте совместимую Studio из ветки `feature/studio-plugin-dependencies` и отдельный профиль с установленным Medical SDK 1.5.3. Для сборки нужны C++20, SQLite, Python 3.12 и установленные зависимости Studio Web. Запускайте команды из корня Hospital SDK. Значения ENGINE, OUT и STUDIO задайте в окружении.

```sh
export AIVERSE_STUDIO_PLUGIN_HOME="$OUT/profile"
python3 "$ENGINE/tools/medical-sdk/package.py" install "$MEDICAL_ZIP"
python3 build.py "$ENGINE" "$AIVERSE_STUDIO_PLUGIN_HOME"
"$STUDIO" --project "$DEMO_PROJECT"
```

В Window → Plugin Manager откройте Hospital SDK. Расширьте окно. Нажмите «Пресеты» и выберите «Палата 204». В режиме строительства перетаскивайте стены, меняйте размеры полей и назначение комнаты, ставьте дверь на общую стену. Для выбора нажмите стрелку или Escape, для поворота R. Колесо масштабирует план вокруг курсора, средняя кнопка перемещает его. Сохранение принимает незавершённые планы. При переходе в смену устраняйте замечания в инспекторе.

Нажмите «Смена», «Вызов», «Доставить», «Повтор пакета», «Вызов», «Принять с Badge», «В палату», «+5 с». Отключите шлюзы, добавьте 19 секунд и один шаг. Отправьте старый пакет, включите шлюзы, нажмите «Сигнал», затем «+5 с». Завершите вызов вручную. После перезапуска выберите «Вернуться к смене», затем «Проверить повтор». Время в журнале виртуальное, рядом с номером команды показана задержка интерфейса.

## API

`hospital_foundation` принимает одну команду. Вне Studio используйте `python3 tools/headless.py "$AIVERSE_STUDIO_PLUGIN_HOME" "$DEMO_PROJECT"` и подавайте JSONL в stdin. Примеры проектов находятся в examples. Команда read возвращает последнюю смену и черновик. Для save, template и start передайте plan и revision (0 для нового проекта). Команды смены содержат run и уникальный commandId, необязательный seq защищает от устаревшего состояния. Для event ключом служит пара source и eventId внутри прогона. Внешняя оболочка содержит action, run, role и event. Типы событий — device.health, device.button, device.receipt и rtls.zone. Пример синтетического события в начале первой смены приведён ниже.

```json
{"action":"event","run":1,"role":"tester","event":{"schema":1,"source":"demo","siteId":"demo","eventId":"p1","entity":"device","id":"Band","version":1,"occurredAt":"2026-01-01T00:00:00Z","type":"device.button","value":{"pressId":"press-1"}}}
```

Устройства и события используют только демоданные. Роли задаёт локальный испытатель, эти переключатели не обеспечивают аутентификацию. История читает отдельный мир из журнала выбранного прогона. Источники пилота отключены. Эмулятор передаёт наблюдения каждые 5 секунд. Интервалы 5/20 с относятся к положению, 15/60 с к телеметрии. Все идентификаторы локальны для прогона. Хранилище проекта .hospital-demo/foundation.sqlite содержит документы, команды, контрольные точки и позицию чтения. Удаление пакета оставляет файл на месте. Каталог и окно менеджера используют проверенные хостом пакеты. Публичного установщика Hospital SDK до приёмки нет.

AIVERSE Replay v1 хранит команды игровой симуляции с целым tick и контрольными суммами. В H01 события устройств содержат произвольный JSON, UTC и номер потока. Для сохранения этих данных плагин ведёт собственный транзакционный журнал входа, воспроизводит его с тем же seed и сравнивает полное состояние. Файл не предназначен для импорта как игровой RTRP.
