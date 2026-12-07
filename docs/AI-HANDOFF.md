# AI handoff — Yaesu Web Pult

Обновлено: **07.12.2026**. Это рабочий контекст для следующего AI-агента/себя,
чтобы не восстанавливать историю заново. Секреты здесь не хранятся.

## Проект

- Локальная папка: `C:\Users\bayan\Documents\yaesu-web-pult-release`
- GitHub: <https://github.com/Evgeny161rus/yaesu-web-pult>
- Ветка: `main`, изменения — только через PR (main защищён).
- На момент написания файла `main` — `c8f7ff1` (PR #39–#49 уже в main);
  после коммита этого файла он станет новее — всегда проверяй
  `git log --oneline -1`.
- Релизы: `windows-latest`, `pi-latest`; старый тег `latest` — только legacy.
- Версия в коде: `3.2-preview`.

Веб-пульт для Yaesu: FTX-1 — native backend, другие трансиверы — Hamlib/CAT.
Есть звук RX/TX, водопад (audio / FT4222 / RTL-SDR / SoapySDR), FT8/FT4,
CW/RTTY/PSK31/SSTV/NAVTEX/WEFAX, DX-споты, темы/компоновки, Windows Setup и
headless Raspberry Pi. Поддерживаются только эти два способа установки;
альтернативные упаковки не добавлять без реального теста USB и звука.

## Актуальные релизы и проверка

Проверять так:

```powershell
gh release view windows-latest
gh release view pi-latest
git log --oneline -1
```

На момент обновления файла (хеши после следующей сборки будут другими —
бери актуальные из `SHA256.txt`/`SHA256-pi.txt`):

- Windows Setup: `Yaesu-Web-Pult-Setup.exe`
- Pi tar: `yaesu-web-pult-pi.tar.gz`
- Теги обоих релизов указывали на `c8f7ff1` (PR #49). После docs-PR хеш
  сменится на docs-коммит, код при этом не меняется — сверяй SHA256.
- CI build (`Build Windows + Raspberry Pi releases`) — success.
- Локально: `pytest` — **119 passed, 7 skipped** (Linux-only/Hamlib/hardware
  тесты могут пропускаться; Node-тесты требуют Node.js).
- Полный Windows-прогон release-exe с FTX-1: см.
  [TEST-WINDOWS-2026-12-07.md](TEST-WINDOWS-2026-12-07.md).

Setup/EXE/архивы в `windows-latest` **перезаписываются каждой сборкой**;
download_count сбрасывается. Для честной статистики нужны версионные релизы.

## Где что лежит

### Сервер

- `server/main.py` — `Station`, панель, сервер, WebSocket, запуск/остановка,
  автоподключение, SDR, selftest.
- `server/app_paths.py` — выбор каталога данных:
  - Windows installed (маркер `installed-mode.txt`) → `%LOCALAPPDATA%\Yaesu Web Pult`;
  - portable/исходники → рядом с EXE/корень проекта;
  - миграция старых данных из папки установки без перезаписи.
- `server/cat.py` — native FTX-1 CAT, очередь команд, RTS/DTR PTT.
- `server/hamlib_backend.py` — `rigctld`, любые модели; ищет bundled
  `tools/hamlib/hamlib-w64-4.7.2/bin/rigctld.exe` через `sys.executable`.
- `server/audio.py` — PortAudio, отдельные RX/TX устройства, водопад.
- `server/rtlsdr_scope.py`, `ft710_scope.py`, `ft4222_transport.py` — SDR/scope.
- `server/ft8.py` + `server/ftx/` + `_ftx` — FT8/FT4; `_ftx` собирается
  per-platform (`python server/setup_ftx.py build_ext --inplace`).
- `server/dxcluster.py` — DX-споты: telnet DXSpider/AR-Cluster и публичный
  SpotRadio JSON (`spots.php?limit=200`, опрос раз в 20 с), только приём,
  дедупликация, дельты, защита от переполнения частоты, перестройка только RX VFO.
- `web/` — пульт; `web/app.js` — FT8/FT4 и фильтры/сортировка списка
  слышимых станций; `web/dx.js`, `web/dx.css` — DX; `web/appearance.js` —
  темы/компоновки; `web/sw.js` — PWA-кэш.
- `docs/` — актуальные инструкции; `docs/CONTEXT.md` и `docs/ROADMAP.md` —
  исторические заметки (в них есть пометки). `docs/archive/` — архив.

### Windows

- `deploy/windows/Yaesu-Web-Pult.iss` — Inno Setup.
- `deploy/windows/build-installer.ps1` — сборка Setup из onedir.
- `deploy/windows/test-installer.ps1` — smoke-тест в GitHub Actions:
  Program Files, ACL, миграция данных, selftest, uninstall.
- `drivers/` — FTDI (CDM 2.12.36.20), CP210x (11.0.0.509), Zadig.
- Setup ставит в `C:\Program Files\Yaesu Web Pult`, данные — в LocalAppData;
  `Users:Modify` в Program Files больше не выдаётся; приложение запускается
  без администратора (`runasoriginaluser`).
- При обновлении старые данные копируются один раз; оригиналы сохраняются.
- `[UninstallDelete]` удаляет `drivers/install.log` и пустые папки.

### Raspberry Pi

- `deploy/rpi/install-rpi.sh` — установка/обновление, зависимости, venv,
  сборка `_ftx`, меню `whiptail`, systemd, USB-группы `dialout,audio,plugdev`.
- `deploy/rpi/configure.py` — консольный настройщик; `server/config_cli.py` —
  CLI для whiptail (get/set/setraw, ports/audio/hamlib).
- Сервис: `yaesu-web-pult`; данные: `/opt/yaesu-web-pult`; пульт `:8443`,
  локальная панель `127.0.0.1:8080`; конфиг `/opt/yaesu-web-pult/config.json`.
- `cty.dat` включён в релизный tar; `server/cty.dat` не должен исключаться
  установщиком.
- RTL-SDR требует группу `plugdev`; blacklist DVB ставится установщиком.
- Автоподключение: при отсутствии `/dev/ttyUSB0` повторяет попытки 2→4→8→16→30 с;
  кнопка «Запустить»/сохранение настроек будят цикл, «Стоп» отменяет.

## CI/CD

`.github/workflows/build.yml`:

- Windows: onefile EXE, onedir ZIP, Hamlib/RTL download, Inno Setup,
  установщик, `test-installer.ps1`, selftest, релиз `windows-latest`.
- Pi: tar.gz из `git archive` + `cty.dat`, релиз `pi-latest`.
- Теги `windows-latest`/`pi-latest` принудительно переводятся на коммит сборки;
  concurrency `releases-${{ github.ref }}` сериализует публикации.
- `tests.yml` / `lint.yml` — PR-проверки; flake8 с `--exit-zero`, критичные
  ошибки E9/F63/F7/F82.
- CI собирает только Windows и Raspberry Pi; других упаковок нет.

## Проверенное состояние (на момент файла)

- Windows release-exe проверен 07.12.2026 на FTX-1 Optima/SPA-1 FW 1.13:
  CAT, звук 48 кГц, WF 400 бинов/500 кГц, навигация, настройки, визард,
  запись WAV, PTT/CAT TX и восстановление после потери связи. Подробности —
  [TEST-WINDOWS-2026-12-07.md](TEST-WINDOWS-2026-12-07.md).
- PR #42: RF-водопад больше не теряет подшаговые перестройки, панель сохраняет
  CAT-2 baud и пункт «Авто»; проверено на release-exe, есть регрессионные
  Node-тесты.
- PR #43: RTTY — «Реверс TX» перенесён в панель, убрана лишняя прокрутка;
  проверено 1920…1024 px и на release-exe.
- PR #45: список звука сжат до USB Audio Device (остальные — по галочке),
  показываются API/задержка/потери. На FTX-1 USB-кодеке стабилен MME (40/200 мс),
  DirectSound 20/240, WASAPI/WDM-KS не открываются. На телефоне мастер больше
  не перекрывает водопад; сервер с `auto_connect=true` сам поднимает связь.
- PR #47: сохранённый `rfWf=false` на телефоне мигрирует в `true`, RF-источник
  запрашивается даже при устаревшем `wf_scope`, кнопка называется «Включить RF»;
  PWA-кэш `ftx1-v56-rf`. Проверено: старый `rfWf=false` → RF, кадры обновляются.
- PR #49: watchdog больше не сбрасывает RF на звук, пока идёт TX (FTX-1 штатно
  молчит); после TX даёт 6 с. Ошибка ping CAT-2 не убивает поток. Авто-звук:
  WASAPI → MME → DirectSound, WASAPI в UI — «лучшее качество».
- Windows Setup реально установлен/удалён на этом ПК; данные ушли в
  `%LOCALAPPDATA%`, Program Files только для чтения; selftest OK; драйверы
  FTDI/CP210x ставятся, лог удаляется при uninstall.
- TX проверен на эквиваленте (14.200 МГц, установка 5 Вт): PTT, TX-индикатор,
  ALC, PO/SWR, возврат в RX. На реальной антенне TX не проверялся. Не включать
  передачу «просто проверить» без разрешения владельца станции.
- Микрофон в тестовом браузере был запрещён: PTT с микрофоном не проверен,
  отказ обработан корректно. Для полного теста разрешить микрофон для пульта.
- На Pi (192.168.8.167, пользователь `user`) сервис был active; конфиг и
  DX-настройки сохранены (пароль панели — у пользователя, в репозитории его нет);
  после переноса трансивера на ПК устройства на Pi исчезали, автоподключение
  ждало порт. Пароли в репозиторий не писать.
- SpotRadio проверен живым запросом к `spots.php?limit=200`: публичный JSON,
  ~135 актуальных спотов за час, опрос раз в 20 с; повторный опрос не раздувает
  счётчики (дедупликация по spotter+call+frequency+time).

## Грабли

- После копирования Python-файлов на Pi удалять `server/__pycache__`, иначе
  старый `.pyc` может маскировать новый код.
- `config.json` может быть UTF-8 с BOM: загрузчик использует `utf-8-sig`.
- Windows установщик нельзя проверять локально `test-installer.ps1` (он
  ограничен `GITHUB_ACTIONS=true`); обычная сборка — `build-installer.ps1`.
- Не возвращать `Users:Modify` на Program Files: данные должны жить в
  LocalAppData; иначе приложение снова потребует прав.
- Не перезаписывать релизы без необходимости, если нужна статистика скачиваний.
- Windows: дочерние консольные утилиты (`rtl_sdr`, `rx_sdr`, `hackrf_transfer`,
  `rigctld` и т.п.) запускать только с `CREATE_NO_WINDOW`. GUI-сборка
  (`--windowed`) без этого флага открывает мигающее DOS-окно на каждый
  запуск/переподключение. RTL-SDR-путь исправлен в
  `server/rtlsdr_scope.py` (`_popen_window_flags`).
- FT8: шапка таблицы (`#ftHead`) лежит внутри прокручиваемого `#ftList` и
  sticky. Не выносить её наружу — из-за ширины скроллбара колонки разъезжаются.
  На узких экранах страна/метки скрываются, на широких страна — отдельная колонка.
- **Альтернативные упаковки удалены**; не добавлять их без полноценного
  теста USB-COM/USB-audio, `_ftx`, `cty.dat` и SDR.

## Измеритель

`web/app.js`: `meterGauge`, `renderMeters`, `applyMeterMode`. RX показывает S;
TX выбирается кнопками PO/SWR (`opts.meterTx`, localStorage). PO использует
существующую PO_CAL и диапазон 12/120 W для Field/SPA-1; SWR — SWR_CAL.
Без подключения или показаний отображается «—», стрелка возвращается влево.
По умолчанию — компактные полосы (`opts.meterMode = 'bars'`); аналоговая шкала
включается в настройках. Для старых профилей однократная миграция: без
`opts.meterChoice` прибор переключается на полосы, явный выбор пользователя
(`meterChoice = true`) сохраняется. Поля «Размер» и «Цифровое значение» видны
только для аналоговой шкалы. Canvas учитывает CSS-zoom (backing store по
`getBoundingClientRect`), иначе на 27–34″ шкала мылится.
Тест `tests/meter-ui.cjs` запускается через `tests/test_meter_ui.py` (Node.js).

## FT8: рабочий стол

`web/ft8-workspace.css` (подключён после `dx.css`):

- компактная строка частоты 52 px, высота водопада 100–900 px (`--ft-wf-height`,
  по умолчанию 18vh, сверху ограничение `100vh − 340px`), перетаскивается
  сплиттером или стрелками/Home на нём, сохраняется в `ftWfHeight`;
- списки и управление — две колонки с 1180 px (на 14″ видно ~15 строк декодов),
  уже/ниже — одна колонка с прокруткой;
- журнал, PSK Reporter и настройки FT8 — в свёрнутом `<details class="ft-extra">`;
- скорость строк водопада (`wfRow`) считается по фактической высоте холста,
  иначе на низком водопаде подписи позывных (строка начала периода, 15 с назад)
  уходят за кадр и удаляются;
- авто-масштаб в FT8 принудительно 1:1 (`z = 1`), на 34″ интерфейс мельче, чем
  в «Радио» — это осознанный выбор Codex, при желании убрать одну строку.

## Оболочка (v47+)

- Рабочих пространств два: `classic` и `dx`. «Передняя панель» и «управление справа»
  удалены; темы (`original`, `heritage`, `daylight`) меняют только цвета.
- Верхняя панель: бренд, переключатель режимов `.mode-switch` — **Радио · FT8 ·
  Цифра · CW**, справа — звук, запись, громкость, компоновка, клавиши, настройки,
  полный экран. На телефоне режимы в первой строке, инструменты во второй; кнопки
  компоновки, клавиш и панели сервера на телефоне скрыты.
- `#tab-ft8`, `#tab-digi`, `#tab-cw` — полноценные рабочие экраны (`body.mode-screen`,
  `data-op="ft8|digi|cw"`). `.mode-switch` включает экран, «Радио» возвращает на ту
  вкладку, с которой уходили (`lastRadioTab`); вкладки и PTT при этом скрыты,
  остаются частота, диапазон, UTC, приборы (S на RX, PO/SWR/ALC на TX) и водопад.
  Окна поверх интерфейса не используются. CW убран из `#tabs` — это режим,
  а не вкладка; сохранённая вкладка `cw` при загрузке приводится к `rx`.
  Настройки (`#tab-opts`) живут в модальном окне `#settingsModal` (`#btnSettings`).
- Режим «Компоновка» (`#btnLayout`): ручки `.panel-grip` на радио/водопаде/функциях;
  перетаскивание меняет сторону радио и порядок водопад/функции. Сохраняется в
  `layoutMirror`/`layoutSwap`, описан CSS-классами `layout-mirror`/`layout-swap`
  (только `classic`).
- `open_window()` в `server/main.py` открывает браузер по умолчанию, без `--app` Edge.
- Старые `console-layout.css/js` удалены.

## Следующие шаги

1. Проверить `main`/CI/релизы (`gh run list`, `gh release view`).
2. Windows: установить свежий Setup, включить водопад RTL-SDR и убедиться,
   что DOS-окно `RTL_SDR` больше не мигает при старте, перестройке и
   переподключениях (несколько минут).
3. Если менялся код приложения — обновить Pi из `pi-latest` и проверить:
   CAT, звук, SDR, DX, FT8, автоподключение. Конфиг сохранять.
4. Подключить трансивер/SDR к Pi (сейчас на последней проверке их нет) и
   проверить только RX.
5. При появлении VPS — `docs/REMOTE-VPS.md`: WireGuard + Nginx + TLS.
6. Для точной статистики скачиваний — версионные релизы, а не перезапись
   `windows-latest`/`pi-latest`.
