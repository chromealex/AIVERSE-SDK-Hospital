# H01 · Foundation · owner review

[H01 · Свет в дверных проёмах, отражения окон и светильники над кроватями](screenshots/h01/daylight/README.md)

[H01 · проверка опор и контактных теней в Studio и плеере](screenshots/h01/contacts/README.md)

H01 · проверить прилегание ваз к столешницам, контактную тень у основания и полутень от листвы в Studio и плеере.

[H01 · тени мебели и растений в редактируемом плане](screenshots/h01/approved.png)

[H01.6 · временная недоступность хранилища и восстановление смены](screenshots/h01/reconnect/README.md)

[H01.6 · Два окна Studio и одна локальная смена](screenshots/h01/pair/README.md)

[H01 · тени от цветов и стойки в Studio и плеере](screenshots/h01/soft/README.md)

[Прозрачные двери и затенение · проверка в Studio и плеере](screenshots/h01/glass/README.md)

[Проход через дверь · испытатель и координатор в Studio](screenshots/h01/walk/README.md)

[Стыки стен, окон и пола · сравнение и запись Studio](screenshots/h01/joints/README.md)


[Построить палату с нуля, исправить ошибки и провести смену в Studio](screenshots/h01/scratch/README.md)

В «Мебели» есть отдельные модели для ожидания, отдыха, кабинетов и кафе. Палитра Valley собрана по фотографиям здания.

В разделе «Оборудование» доступны предметы для диагностики, реабилитации и вспомогательных помещений. Для просмотра примера откройте Valley.

[Valley · вся больница](valley.md) объединяет два уровня. Главный вход ведёт в вестибюль, второй — в отделение неотложной помощи.

В «Пресетах» выберите [Ocean · блок B](ocean-b.md) для редактирования учебного отделения на 12 коек.

Для теней в плане выполните `python tools/plan_shadows.py` после настройки ENGINE в окружении с bpy 4.3 и Pillow, если меняете модели каталога. Готовые проекции уже входят в панель. Направление света в них фиксировано. Тень поворачивается вместе с моделью с учётом направления света и обрезается по границе комнаты.

Свет в плане вычисляется по проёмам и предметам как двумерная проекция. В экспортированной сцене Studio и плеере работают материалы GLB, отражения PRISMA и локальные объёмы света.

В режиме строительства выберите раздел на нижней панели или найдите предмет по названию. Стрелка сворачивает каталог. Правый клик или Escape отменяет размещение.

Повторная проверка H01 охватывает покрытие пола в Studio и плеере, размеры комнат и независимость пресетов.

The editable project uses schema 1 and integer centimetres. Existing plans default to the main level. Valley includes a linked lower level. Deterministic seed 204, one virtual second per tick. Studio Plugin Manager, MCP and the headless runner share hospital_foundation. The project stores synthetic drafts and immutable runs separately. Only the demo source can write. No patient records or external services. Medical SDK 1.5.3 supplies the public Hospital Lab route operation. Legacy Studio can load Medical alone and requires the companion plugin host change to discover another package.

Acceptance follows the approved image, F1–F4 and C1–C3 in [the roadmap](hospital-sdk-plan.md). See [capture and test evidence](screenshots/README.md) and the [latest engineering handoff](agent-handoffs/h01-foundation.md).

## Нативная сцена в Studio и плеере

[Готовый проект](../examples/Foundation) содержит модели, карту и общий профиль PRISMA. Откройте Foundation.aiverse в Studio из [совместимой ревизии](../engine.lock.json), затем карту maps/floor.json. Для отдельного запуска задайте переменную PLAYER с именем исполняемого файла AiverseGame и выполните из корня SDK

```sh
AIVERSE_EAGER_LOADING=1 AIVERSE_CAM=32,32,16.6,48,-8 "$PLAYER" --project "$PWD/examples/Foundation" --map 0 --spectate --size 1280x800
```

Можно работать с примером без установки Blender. Для собственной планировки сохраните черновик в плагине. Для подготовки моделей нужны Python 3.11, bpy 4.3, Pillow и NumPy. Укажите корень исходников движка в ENGINE и новый каталог вывода в OUT. Запускать из корня Hospital SDK

```sh
export ENGINE
python3 tools/model.py "$DEMO_PROJECT/.hospital-demo/foundation.sqlite" "$OUT"
```

Вместо базы можно передать examples/mini.json. Откройте полученный Foundation/Foundation.aiverse. Промежуточный GLB служит источником геометрии. Проект загружает локальные ассеты без подключения к сети. Каждый экспорт содержит один уровень с двумя или более помещениями. Все окна получают источники света, первые восемь — также локальные объёмы. Изменения черновика требуют повторного экспорта. Демо плеера показывает геометрию и свет. Сценарий вызовов выполняется в плагине Studio.

## Запуск H01

Для macOS arm64 используйте совместимую Studio из ветки `feature/studio-plugin-dependencies` и отдельный профиль с установленным Medical SDK 1.5.3. Для сборки нужны C++20, SQLite, Python 3.12 и установленные зависимости Studio Web. Запускайте команды из корня Hospital SDK. Значения ENGINE, OUT и STUDIO задайте в окружении.

```sh
export AIVERSE_STUDIO_PLUGIN_HOME="$OUT/profile"
python3 "$ENGINE/tools/medical-sdk/package.py" install "$MEDICAL_ZIP"
python3 build.py "$ENGINE" "$AIVERSE_STUDIO_PLUGIN_HOME"
"$STUDIO" --project "$DEMO_PROJECT/Foundation.aiverse"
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

При восстановлении смены испытателю нужны последние команды с виртуальным временем. При нескольких активных вызовах действия панели относятся к выбранному taskId.

Для старых проектов заново выполните экспорт из плана. Встроенные карты окклюзии относятся к жёстким сборкам. При изменении их внутренней геометрии пересоберите модели. Нативный экспорт использует направление солнца из карты и дополнительное размытие на рабочих поверхностях на уровнях Medium и High.
