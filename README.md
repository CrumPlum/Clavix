# Clavix

<img src="logo.jpeg" alt="Clavix logo" width="220">

GUI-редактор конфігурації [keyd](https://github.com/rvaiya/keyd) для Linux.

> EN: Clavix is a PySide6 GUI for editing `/etc/keyd/default.conf`. It is primarily prepared for the author's Nobara 44 / KDE Plasma 6 / Wayland setup. Other distributions can use it after adapting the machine-specific parts described below.

## Цільова система

Проєкт створений і перевірений на такій системі:

| Параметр | Значення |
|---|---|
| ОС | Nobara Linux 44, KDE Plasma Desktop Edition |
| Сесія | KDE Plasma 6, Wayland |
| Ядро | Linux 7.3.1-202.nobara.fc44.x86_64 |
| Python | 3.14.10 |
| PySide6 | 6.11.2 (`python3-pyside6-6.11.2-1.fc44.x86_64`) |
| keyd | v2.6.0 (`keyd-2.6.0-2.fc44.x86_64`) |
| wl-clipboard | 2.2.1 |
| polkit | 127 |
| desktop-file-utils | 0.28 |

Початковий профіль також враховує ASUS ROG Zephyrus G14 (GA403UI): у `[ids]` виключено ASUS ITE-клавіатуру `0b05:19b6:e310cb4d`, а частина біндингів розрахована на KWin (`M-pagedown`, `F13`, `F14`).

## Що робить

- редагує шари keyd у таблицях, додає/копіює/видаляє біндинги та шари;
- захоплює клавіші через Qt і перетворює їх у назви keyd (`C-left`, `leftmeta`, `f14` тощо);
- підтримує типи дій: `key`, `macro`, `command`, `insert-text`, `layer`, `system`;
- валідує профіль через `keyd check`, перевіряє дублі клавіш, наявність ключів входу в шари та виконувачів команд;
- показує unified diff між `/etc/keyd/default.conf` і staged-конфігом;
- застосовує конфіг через `pkexec`, атомарно замінюючи `/etc/keyd/default.conf`;
- дозволяє відкат до останньої резервної копії, відновлення оригіналу та перезапуск `keyd`;
- зберігає користувацький профіль у `~/.config/clavix/profile.json`;
- містить хелпер вставки тексту `keyd-insert-text`.

## Залежності

Для Nobara 44:

```sh
sudo dnf install python3 python3-pyside6 keyd polkit wl-clipboard desktop-file-utils
```

Також потрібні:

- `systemd` і активний сервіс `keyd`;
- `pkexec` для застосування конфігурації;
- Wayland-сесія для вставки тексту через `keyd-insert-text`;
- KDE Plasma DBus (`org.kde.keyboard`) для визначення активної розкладки;
- `runuser`, `wl-copy`, `wl-paste`, `date`, `qdbus`, `python3`, `keyd`, `sleep` у `/usr/bin`.

## Встановлення

```sh
git clone <repo-url> Clavix
cd Clavix
sudo ./install.sh
```

`install.sh` можна запустити й як root іншим способом, наприклад через `pkexec ./install.sh`, якщо `sudo` не встановлено.

Після встановлення запустіть `Clavix` у меню застосунків або:

```sh
clavix
```

## Що встановлюється

| Файл репозиторію | Шлях у системі |
|---|---|
| `app.py`, `core.py`, `keyd_keys.py`, `default_profile.json` | `/usr/local/lib/clavix/` |
| `launcher.py` | `/usr/local/bin/clavix` |
| `keyd-insert-text` | `/usr/local/bin/keyd-insert-text` |
| `clavix-apply` | `/usr/local/libexec/clavix-apply` |
| `net.local.clavix.apply.policy` | `/usr/share/polkit-1/actions/net.local.clavix.apply.policy` |
| `net.local.clavix.desktop` | `/usr/local/share/applications/net.local.clavix.desktop` |
| `keyd-restart.conf` | `/etc/systemd/system/keyd.service.d/10-restart.conf` |

`install.sh` additionally створює `/etc/keyd/default.conf.orig`, якщо його ще немає, і оновлює desktop-базу.

## Використання

1. Запустіть `clavix`.
2. На першому запуску виберіть `Почати з дефолтів`, `Відкрити редактор` або `Посилання`.
3. Редагуйте шари на вкладках. Зміни одразу зберігаються у `~/.config/clavix/profile.json`.
4. Натисніть `Перевірити`, потім `Diff`, потім `Застосувати`.
5. Для повернення використайте `Відкатити` або `Оригінал`.

Резервні копії конфіга зберігаються у `/var/lib/clavix/backups/`.

Відновлення вручну:

```sh
pkexec /usr/local/libexec/clavix-apply --rollback
pkexec /usr/local/libexec/clavix-apply --restore-original
pkexec /usr/local/libexec/clavix-apply --restart
```

## Вставка тексту

`insert-text` у профілі перетворюється у `command(/usr/local/bin/keyd-insert-text <args>)`.

Підтримувані аргументи у поточному хелпері:

| Аргумент | Результат |
|---|---|
| `email` | `sviraka@gmail.com` |
| `date` | `YYYY.MM.DD HH:MM` |
| hex-код, наприклад `0040`, `2014`, `044b` | відповідний символ; кириличні коди — з урахуванням розкладки |

Некириличні значення (`email`, `date`, символи, `—`) вставляються через Wayland clipboard: затримка 0.35 с → `wl-copy` → `keyd do C-v` → відновлення попереднього clipboard у фоновому процесі через 30 мс. Це дає саме той символ, який заданий hex-кодом у таблиці, незалежно від активної розкладки (`us`/`ua` перевірено). `keyd input`, `keyd listen` і `~/.XCompose` не використовуються.

Кириличні `ы`, `ё`, `э`, `ъ` та їхні великі форми обробляються окремо. Хелпер визначає активну розкладку через KDE DBus (`org.kde.keyboard`):

| Hex | UA | EN |
|---|---|---|
| `044b` / `042b` | `ы` / `Ы` | нічого |
| `0451` / `0401` | `ё` / `Ё` | нічого |
| `044d` / `042d` | `э` / `Э` | нічого |
| `044a` / `042a` | `ъ` / `Ъ` | нічого |

Під `ua` символ вставляється тим самим clipboard-механізмом. Під `us` хелпер завершується без вставки, тому можна просто надрукувати англійську літеру. Якщо визначити розкладку не вдалося, кириличні значення не вставляються.

## Сумісність з іншими дистрибутивами

Код і шляхи встановлення в цілому Linux-загальні, але перевірено лише на Nobara 44. Для іншого дистрибутива або користувача потрібно адаптувати:

1. `keyd-insert-text` — зараз жорстко вказані користувач `sandr`, `HOME=/home/sandr`, runtime `/run/user/<uid>`, Wayland-сокет `wayland-0`, KDE DBus `org.kde.keyboard` і шляхи `/usr/bin/*`. Замініть їх на поточного користувача/сесію або зробіть ці значення конфігурованими через змінні оточення.
2. `default_profile.json` — містить `sviraka@gmail.com`, ASUS-ід `0b05:19b6:e310cb4d`, Plasma/KWin-комбінації та шляхи до `/usr/local/bin/keyd-*`.
3. `core.py` — константи `EMAIL_DESCRIPTION`, `DATE_DESCRIPTION` і `INSERT_HELPER`.
4. `net.local.clavix.apply.policy` — шлях до `/usr/local/libexec/clavix-apply`; якщо змінити префікс встановлення, оновіть policy.
5. `keyd-restart.conf` і `clavix-apply` — передбачають systemd та `/usr/bin/systemctl`. Системи без systemd потребують окремої адаптації.
6. Desktop-іконка `input-keyboard` залежить від теми іконок.

## Розробка

Перевірка без встановлення:

```sh
python3 -m py_compile app.py core.py keyd_keys.py launcher.py clavix-apply
sh -n install.sh keyd-insert-text
python3 -c 'import json; json.load(open("default_profile.json", encoding="utf-8"))'
```

Повторне встановлення після змін:

```sh
sudo ./install.sh
```

## Ліцензія

Файл `LICENSE` навмисно не додано: ліцензію слід вибрати явно перед публікацією репозиторію.
