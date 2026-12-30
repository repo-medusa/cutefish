# Cutefish для Arch Linux

Русский · [English](readme.en-en.md)

Cutefish можно установить рядом с текущим рабочим окружением в **Arch Linux** и дистрибутивах на его основе. Подключите репозиторий, установите `cutefish-desktop` через pacman, перезагрузитесь и выберите Cutefish на экране входа. Скачивать ISO и переустанавливать систему не нужно.

В `repo-medusa/cutefish` мы собираем и публикуем готовые пакеты для pacman. Если вы собираете свой ISO, подключите репозиторий в сборочном окружении и добавьте `cutefish-desktop` в `packages.x86_64`.

## Пакеты

Ниже перечислены 27 пакетов в порядке сборки с учётом зависимостей. Большинство из них соответствуют отдельным проектам CMake в апстриме. Всего таких проектов 22. Библиотеку `lzfse` мы упаковываем отдельно.

| Пакет | Источник | Назначение |
|---|---|---|
| `lzfse` | lzfse/lzfse | Библиотека для файлового менеджера. В официальных репозиториях Arch её нет |
| `cutefish-toolkit` | os-medusa/cutefish-toolkit | Нативный интерфейс Wayland/Skia, включая сравнение изображений HDR. Дольше всех собирается из-за сборки **Skia из исходников** |
| `cutefish-framework` | os-medusa/cutefish-framework | Основа системных служб. Включает сборку **PDFium из исходников** |
| `cutefish-ghostty-vt` | Выпуск ghostty 1.0.1 | Статическая библиотека для терминала. Требуется Zig 0.17.1 |
| `cutefish-icon-theme` / `-wallpapers` / `-plymouth-theme` | icons / wallpapers / plymouth-theme | Значки, обои и тема загрузочного экрана |
| `cutefish-core` | cutefish-core | Службы сеанса и D-Bus |
| `cutefish-qt-plugins` | qt-plugins | Плагин платформенной темы Qt 6 |
| `cutefish-compositor` | cutefishos/cutefish-compositor | Композитор Wayland из upstream (по умолчанию) |
| `cutefish-dm` | cutefish-dm | Менеджер входа. Конфигурации PAM и sysusers поставляются из этого репозитория |
| `cutefish-filemanager` / `-terminal` / `-settings` / `-system-monitor` / `-text-editor` / `-calculator` / `-clock` / `-disk-utility` / `-preview` / `-video-player` / `-calendar` | Отдельные репозитории, включая os-medusa/settings | Приложения рабочего стола |
| `xdg-desktop-portal-cutefish` | xdg-desktop-portal-cutefish | Выбор файлов, снимки экрана и демонстрация экрана |
| `cutefish-desktop` | Этот репозиторий | Метапакет для установки рабочего окружения |
| `cutefish-computer-use` | cutefish-computer-use | MCP-сервер на Rust, через который агенты управляют рабочим столом |
| `cutefish-installer` | cutefish-installer | Установщик системы |
| `cutefish-compositor-test` | os-medusa/cutefish-compositor | Тестовая сборка композитора Medusa из PR #252, те же файлы и сеанс |

Обычное обновление `sudo pacman -Syu` переведёт ранее установленный пакет `cutefish-compositor` на upstream. Для контролируемых замеров явно выберите тестовую сборку Medusa:

```bash
sudo pacman -Syu cutefish-compositor-test
```

Для сопоставимых замеров ожидаются версии `1.0.23.rf1c5c57c-1` (upstream) и `1.0.23.rf46b35e5-1` (PR #252). Обе собраны без дистрибутивных патчей; тестовый исходник закреплён вручную и не отслеживает `main` форка. Перед каждым замером проверьте фактические версии пакетов; изменения зависимостей могут потребовать пересборки. Отдельные изменения форка (например, нативные раскладки) не входят в эту сборку PR.

Вернуться к upstream: `sudo pacman -Syu cutefish-compositor`. Подтвердите замену конфликтующего пакета и перезапустите сеанс. Оба варианта одновременно не устанавливаются; остальные зависимости рабочего стола сохраняются.

## Сборка пакетов

Для сборки используется контейнер с Arch Linux. На основной системе Arch не требуется:

```bash
mkdir -p incoming
docker run --rm \
  -v "$PWD/packaging:/src/packaging:ro" \
  -v "$PWD/ci:/src/ci:ro" \
  -v "$PWD/incoming:/out" \
  archlinux:base bash /src/ci/build-packages.sh
```

В контейнере пакеты попадают в `/out`, на основной системе — в `incoming/`. Перед публикацией `ci/sign.sh` подписывает пакеты и базы репозитория, затем помещает их в `site/` вместе с `install.sh`, `cutefish-key.asc` и `index.html`. Содержимое этого каталога публикуется на GitHub Pages.

В `build-packages.yml` по умолчанию включена **инкрементальная сборка** при пуше в `main`, по расписанию и при ручном запуске. В режиме `INCREMENTAL=true` готовый пакет используется повторно, если имя файла совпадает с ожидаемым и подпись проходит проверку. Чтобы пересобрать все пакеты, при ручном запуске отметьте **Force rebuild**.

Ежедневное задание проверяет, появились ли новые коммиты Toolkit, Framework, upstream-композитора, Core, файлового менеджера и настроек. Если да, оно обновляет закреплённые версии в репозитории. Если версии не изменились и опубликованная ревизия совпадает с `main`, сборка пропускается.

Toolkit, Framework и их зависимые компоненты публикуются только вместе: у каждого должна быть собрана или взята из подписанного кеша именно закреплённая версия. Проверка перед публикацией требует SONAME 2 библиотеки дисплея, отсутствие старых ELF-зависимостей, Little CMS в композиторе, заголовок и нативный движок сравнения HDR в Toolkit, использование его API в Settings и наличие полноэкранного HDR-просмотрщика. Публичного API без нативного движка (stub) недостаточно. При провале проверки прежний опубликованный репозиторий остаётся без изменений. При изменении закреплённой версии Toolkit или Framework повышается pkgrel соответствующего набора прямых и транзитивных потребителей, включая сборочные зависимости. Если меняются оба, объединённый набор повышается один раз; пакеты с собственной новой исходной версией уже получают новый pkgver.

## Способы установки

Во всех случаях устанавливаются одни и те же готовые пакеты. Объём загрузки — около 300 МБ. **Собирать Skia и PDFium на своём компьютере не нужно.**

| Способ | Команда | Когда выбрать |
|---|---|---|
| Скрипт установки | `curl -fsSL https://repo-medusa.github.io/cutefish/install.sh \| sudo bash` | Для установки одной командой без AUR |
| Настройка вручную | [Пошаговая инструкция](#ручная-установка) | Для полного контроля или автоматизации развёртывания |
| Пакет подключения репозитория из AUR (ещё не опубликован) | После публикации: `yay -S cutefish-arch-repo`, затем `sudo pacman -Syy && sudo pacman -S cutefish-desktop` | Чтобы управлять настройками репозитория как пакетом через `yay` и `pacman -Q` |

Пакет из AUR проверяет и импортирует открытый ключ, добавляет секцию `[cutefish]` в `/etc/pacman.conf` и задаёт `SigLevel = Required`. Само окружение по-прежнему устанавливается из нашего бинарного репозитория. Похожим образом работают `archlinuxcn-keyring` и `chaotic-keyring`. Подробнее — в [`aur/README.md`](aur/README.md).

## Ручная установка

### Требования

- **Система:** Arch Linux или дистрибутив на его основе, например Manjaro, EndeavourOS или Garuda.
- **Архитектура:** базовая x86_64, включая процессоры с поддержкой v3 и v4.
- **Место на диске:** около 2–3 ГБ после установки и примерно 5 ГБ для временных файлов во время установки.
- **Сеть:** доступ к GitHub Pages по адресу `repo-medusa.github.io`.

### 1. Подключите репозиторий

Добавьте в конец `/etc/pacman.conf`:

```ini
[cutefish]
SigLevel = Required
Server = https://repo-medusa.github.io/cutefish/x86_64
```

У каждого файла `.pkg.tar.zst` есть подпись `.sig`, а у базы `cutefish.db` — подпись `cutefish.db.sig`. Настройка `SigLevel = Required` обязывает pacman проверять подписи и пакетов, и баз. Ни установщик, ни пакет подключения репозитория не меняют это значение на `Never`.

Импортируйте ключ **до обновления баз**, иначе `pacman -Syy` может сообщить об ошибке `signature is unknown trust`.

### 2. Импортируйте открытый ключ GPG

Ключ опубликован на GitHub Pages, но его нет на серверах ключей. **Не используйте `pacman-key --recv-keys`.** Скачайте ключ и выведите его отпечаток:

```bash
curl -fsSLO https://repo-medusa.github.io/cutefish/cutefish-key.asc
gpg --show-keys --with-fingerprint cutefish-key.asc
```

Продолжайте только при полном совпадении отпечатка с `DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF`. Импортируйте ключ и подпишите его локально:

```bash
sudo pacman-key --add cutefish-key.asc
sudo pacman-key --lsign-key DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF
```

### 3. Обновите базы pacman

```bash
sudo pacman -Syy
```

Команда загрузит список пакетов и проверит подпись `cutefish.db`.

### 4. Установите рабочее окружение

```bash
sudo pacman -S cutefish-desktop
```

### 5. Перезагрузитесь и выберите Cutefish

```bash
sudo reboot
```

На экране входа SDDM, GDM или LightDM откройте меню сеансов и выберите **Cutefish (Wayland)** или **Cutefish**.

**Текущее рабочее окружение останется в системе.** Пакет `cutefish-dm` устанавливается, но не включается автоматически. Можно оставить действующий менеджер входа. Если хотите перейти на менеджер Cutefish, сначала отключите текущий, а затем включите новый:

```bash
sudo systemctl enable cutefish-dm
```

### 6. Войдите в систему

1. При первом входе выберите часовой пояс, раскладку клавиатуры и язык.
2. Если установлен `xdg-user-dirs`, названия пользовательских папок будут на выбранном языке.
3. Если доступен магазин приложений Cutefish, через него можно установить дополнительные программы.

### Проверка установки

Откройте терминал из списка приложений или сочетанием `Ctrl+Alt+T`. Проверьте композитор, службу сеанса и файловый менеджер:

```bash
pgrep -af '^([^ ]*/)?cutefish-compositor( |$)'
systemctl --user status cutefish-session
pgrep -af '^([^ ]*/)?cutefish-filemanager( |$)'
```

Первая и последняя команды показывают запущенные процессы. В выводе второй проверьте, что служба сеанса активна.

### Частые операции

Установка отдельных приложений без всего рабочего окружения:

```bash
sudo pacman -S cutefish-filemanager    # Файловый менеджер
sudo pacman -S cutefish-terminal       # Терминал
sudo pacman -S cutefish-calculator     # Калькулятор
sudo pacman -S cutefish-settings       # Настройки
```

Список установленных пакетов Cutefish:

```bash
pacman -Q | grep cutefish
```

Обновление Cutefish вместе с остальной системой:

```bash
sudo pacman -Syu
```

### Удаление

Удалить метапакет и зависимости, которые больше не нужны другим пакетам:

```bash
sudo pacman -Rns cutefish-desktop
```

Чтобы удалить только метапакет и сохранить зависимости, используйте `-R`:

```bash
sudo pacman -R cutefish-desktop
```

Можно явно указать и основные компоненты. Если установлен тестовый композитор, укажите `cutefish-compositor-test` вместо `cutefish-compositor` в следующей команде. Перед подтверждением проверьте список удаляемых пакетов:

```bash
sudo pacman -Rns cutefish-desktop cutefish-compositor cutefish-core \
  cutefish-toolkit cutefish-framework cutefish-qt-plugins
```


Затем удалите секцию `[cutefish]` из `/etc/pacman.conf`.

### Сборка из исходников

Команда запуска контейнера Arch, расположение готовых пакетов и порядок подписания описаны в разделе [«Сборка пакетов»](#сборка-пакетов).

## Решение проблем

### `target not found`

Проверьте, что в секции `[cutefish]` файла `/etc/pacman.conf` указан адрес `https://repo-medusa.github.io/cutefish/x86_64`. Убедитесь, что открытый ключ импортирован, и выполните `sudo pacman -Syy`.

### `dependency cycle` или `cannot resolve dependency`

Обновите систему, затем повторите `sudo pacman -S cutefish-desktop`:

```bash
sudo pacman -Syu
```

### Cutefish нет в меню сеансов

Проверьте, установлены ли файлы сеансов:

```bash
ls /usr/share/xsessions/ | grep cutefish
ls /usr/share/wayland-sessions/ | grep cutefish
```

Если файл сеанса Wayland есть, убедитесь, что менеджер входа поддерживает такие сеансы. Можно также перейти на `cutefish-dm`, как описано в шаге 5.

### После выбора Cutefish виден чёрный экран с мигающим курсором

Сначала посмотрите журнал сеанса. Если используется SDDM, откройте его `wayland-session.log`:

```bash
cat ~/.local/share/plasmalogin/wayland-session.log
```

Проверьте, нет ли в конце журнала таких строк:

```text
cutefish.drm: critical: No DRM devices found
cutefish.session: critical: Compositor did not confirm startup
```

Они означают, что композитор не нашёл графическое устройство. В Hyper-V драйвер `hyperv_drm` работает через VMBus, а не PCI. Если libdrm сканирует sysfs без udev, `drmGetDevices2()` может вернуть пустой список.

Для точного сравнения с upstream тестовая сборка PR #252 не применяет патч
обхода Hyper-V. Если список устройств пуст, укажите устройство вручную:

```bash
cutefish-compositor --drm-device /dev/dri/card1
```

Проверьте, появились ли в журнале строки `DRM device: /dev/dri/card1` и `KMS-commits`.

После неудачного запуска сеанса менеджер входа иногда продолжает работать, хотя его графический интерфейс уже закрылся. На экране остаётся пустая виртуальная консоль. Чтобы вернуться к экрану входа, перезапустите свой менеджер:

```bash
sudo systemctl restart plasmalogin    # Или sddm / gdm
```

### Чёрный экран после перехода на `cutefish-dm`

Экран входа работает вне сеанса logind и получает доступ к видеокарте через `seatd`. Для сокета заданы права `0770 root:seat`, поэтому учётная запись экрана входа должна состоять в группе `seat`:

```bash
getent group seat    # В списке должен быть cutefish-greeter
```

Если учётной записи нет в группе, обновите систему и повторно примените конфигурацию sysusers. В `cutefish-greeter.conf` пакет `cutefish-dm` задаёт членство в группе начиная с ревизии `-3`.

```bash
sudo pacman -Syu
sudo systemd-sysusers
getent group seat
```

Убедитесь, что обязательная служба `seatd` запущена, и посмотрите журнал менеджера входа:

```bash
systemctl is-active seatd
journalctl -u cutefish-dm -n 50 -b
```

### Рабочий стол загружается, но приложения не открываются

Возможно, не запустилась служба D-Bus `cutefish-framework`. Перезапустите её и проверьте журнал:

```bash
systemctl --user restart cutefish-framework
journalctl --user -u cutefish-framework -n 50
```

### Не удаётся собрать Skia или PDFium локально

Обе библиотеки собираются из исходников, и для этого может не хватить памяти. Выделите контейнеру хотя бы 4 ГБ оперативной памяти. Для сборки на GitHub Actions обычно хватает 7 ГБ.

### Рабочий стол перестал работать после обновления

Прежде чем переустанавливать систему, выполните полное обновление:

```bash
sudo pacman -Syu
```

Если композитор аварийно завершился, перейдите в консоль сочетанием `Ctrl+Alt+F3` и выполните:

```bash
systemctl --user restart cutefish-compositor
```

Вернитесь на рабочий стол с помощью `Ctrl+Alt+F2` или `Ctrl+Alt+F1`.

### Ошибка `Could not activate remote peer 'org.freedesktop.PackageKit'` в конце установки

```text
( 9/14) Refreshing PackageKit...
Error: GDBus.Error:org.freedesktop.DBus.Error.NameHasNoOwner: Could not activate
remote peer 'org.freedesktop.PackageKit': startup job failed
error: command failed to execute correctly
```

**Сама по себе эта ошибка не означает, что установка сорвалась.** `cutefish-core` зависит от `packagekit`, который устанавливает хук `/usr/share/libalpm/hooks/90-packagekit-refresh.hook`. Хук обновляет кеш PackageKit **после** записи пакетов на диск.

На новой системе, внутри `arch-chroot` или до запуска графического сеанса D-Bus не всегда может запустить `packagekitd`. Проверьте установленные пакеты:

```bash
pacman -Q cutefish-desktop
pacman -Q | grep -c cutefish
```

Если пакеты на месте, перезагрузитесь и выберите Cutefish. Чтобы избежать предупреждения, в работающей системе можно запустить PackageKit перед установкой:

```bash
sudo systemctl start packagekit
```

Другой вариант — временно отключить хук. При обновлении `packagekit` он восстановится:

```bash
sudo mv /usr/share/libalpm/hooks/90-packagekit-refresh.hook{,.disabled}
```

## Подписи пакетов и баз

Отпечаток основного ключа GPG: `DD1EA343BAFB854EF34E0C581E2775ADCC91BDEF`. Перед публикацией `ci/sign.sh` создаёт подписи `.sig` для каждого файла `.pkg.tar.zst`, а также для `cutefish.db` и `cutefish.files`. Затем скрипт проверяет все подписи открытым ключом.

Ключ доступен на [GitHub Pages](https://repo-medusa.github.io/cutefish/cutefish-key.asc) и в файле [`ci/cutefish-key.asc`](ci/cutefish-key.asc). На серверах ключей его нет. Порядок проверки и импорта описан в [шаге 2](#2-импортируйте-открытый-ключ-gpg).

## Особенности сборки

**Почему не используется `-march=native`?** В некоторых дистрибутивах `makepkg.conf` настроен на процессоры v3 или v4. На старых компьютерах установка пакета с архитектурой `x86_64_v3` может завершиться ошибкой `package architecture is not valid`. Мы используем базовый набор инструкций `-march=x86-64`, чтобы одни и те же пакеты подходили для всех систем x86_64.

**Почему `plymouth` необязателен?** Для установки файлов темы сам Plymouth не нужен. В `cutefish-plymouth-theme` он указан в `optdepends`, а метапакет его не требует. Подключать AUR ради темы загрузочного экрана не придётся.

**Зачем в `cutefish-dm` свои файлы PAM?** В апстриме настройки локали читаются из `/etc/default/locale`, а в Arch — из `/etc/locale.conf`. Учётную запись экрана входа создаёт `sysusers.d`, а не скрипт с `useradd`. Записи `backup=` защищают изменённые пользователем конфигурации от перезаписи при обновлении.

**Почему у `cutefish-desktop` указано `arch=any`?** Метапакет содержит только зависимости и файл политик Firefox. В нём нет двоичных файлов, привязанных к архитектуре процессора.

**Зачем в `build()` передаётся `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`?** CMake 4 больше не поддерживает значения `cmake_minimum_required()` ниже 3.5. В `lzfse 1.0` выпуска 2017 года по-прежнему указана версия 3.0. Повышение нижней границы позволяет настроить старые проекты и не влияет на те, которым уже требуется версия 3.22.

## Состояние проекта

- [x] В контейнере CI впервые собраны `lzfse`, `cutefish-icon-theme`, `cutefish-wallpapers` и `cutefish-plymouth-theme` (04.12.2026).
- [x] В `ci/packages.sh` перечислены 27 пакетов. Скрипт `ci/sign.sh` подписывает и проверяет пакеты и базы.
- [x] При инкрементальной сборке подписи `.sig` опубликованных пакетов проверяются перед повторным использованием.
- [x] Настроена публикация на [GitHub Pages](https://repo-medusa.github.io/cutefish/).
- [x] Открытый ключ GPG опубликован в корне сайта как `cutefish-key.asc`.
- [x] Базы `cutefish.db` и `cutefish.files` подписываются. Для репозитория задано `SigLevel = Required`.
- [x] Подготовлен патч Hyper-V/VMBus для поиска `/dev/dri/card*` (не применяется в сборках для сравнительных замеров).
- [x] Подготовлен пакет `cutefish-computer-use` с MCP-сервером на Rust.
- [x] Подготовлен пакет системного установщика `cutefish-installer`.
- [ ] Подготовить пакет `cutefish-webkit`. Полная сборка WebKit требует около 13 процессорных часов, что не подходит для текущей конфигурации CI.
- [x] Создан `repo-medusa/cutefish` с репозиторием `[cutefish]` и каталогом x86_64 на Pages.
- [x] Скрипт `ci/bump-pins.sh` ежедневно отслеживает новые коммиты отслеживаемых форков os-medusa.
- [ ] Повторить сквозную проверку `cutefish-arch-repo` в виртуальной машине после перехода на `repo-medusa/cutefish` и обязательную проверку подписей.
- [ ] Опубликовать `aur/cutefish-arch-repo` в AUR. Потребуется учётная запись AUR для `git push`. Инструкция — в [`aur/README.md`](aur/README.md).

## Лицензия

Для каждого пакета действует лицензия исходного проекта. Скрипты сборки распространяются по лицензии MIT.
