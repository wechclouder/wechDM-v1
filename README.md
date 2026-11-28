# wech DM

**Telegram Desktop Management Toolkit** для Windows 10/11.
Python 3.12+ · PySide6 · Telethon · SQLAlchemy 2.0 · SQLite · asyncio (qasync).

## Описание

wech DM — настольное приложение для управления Telegram-аккаунтами (до 15 независимых
сессий), чатами, контактами и коммуникационными кампаниями, работающими **только с
получателями, давшими согласие (Opt-in)**. Получатели со статусом Opt-out и Blocked
никогда не получают сообщения. Никакого спама и обхода лимитов Telegram: FloodWait
корректно приостанавливает задачу на указанное время.

## Функциональность

| Модуль | Возможности |
|---|---|
| Dashboard | метрики, графики активности, состояние системы и соединений |
| Accounts | до 15 аккаунтов, авторизация (код + 2FA), профили, статусы, переподключение |
| Chats Manager | диалоги/группы/каналы, поиск, фильтры, сортировка, избранные, инфо |
| Contacts | CRUD, теги, заметки, категории, согласие (Unknown/Opt-in/Opt-out/Blocked), CSV |
| Message Studio | шаблоны, переменные `{name} {username} {chat_name} {date} {time}`, варианты, эмодзи, вложения, автосохранение, история, импорт/экспорт |
| Campaign Manager | consent-only кампании, предпросмотр, запуск/пауза/стоп, статистика, FloodWait-aware |
| Audience Manager | работа с согласившейся аудиторией (Opt-in) |
| Invitations | invite-ссылки: создание, копирование, срок, использования, удаление |
| Task Queue | asyncio-очередь: Pending/Running/Completed/Paused/Failed/Cancelled, приоритеты, retry |
| Analytics | статистика, графики, фильтры по аккаунту и периоду |
| Activity Center | централизованный журнал с поиском, фильтрами и экспортом |
| Notifications | компактные тосты + журнал уведомлений |
| Ghost Workspace | компактный минималистичный режим с сохранением состояния |
| Theme Studio | Dark/Light/Custom, акцент, фон (цвет/фото/видео), Brightness 0–200%, Darkness 0–100%, Blur 0–30px, Opacity, Saturation, Contrast, Scale, Position, прозрачность панелей, видео-контроль, пресеты (Pure Black, Dark Graphite, Midnight, Deep Shadow, Soft Blur, Custom Image/Video), импорт/экспорт |
| WCH CORE | состояние модулей, БД, диагностика, бэкап |
| Command Palette | `Ctrl+K` — навигация, поиск, быстрые действия |
| Privacy Shield | пароль приложения, авто-блокировка, маскирование, DPAPI-шифрование секретов, очистка данных |
| Vault | зашифрованные заметки/секреты, импорт/экспорт, бэкапы БД |
| Plugin System | обнаружение в `/plugins`, вкл/выкл, удаление, ограниченный API |

## Установка

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Настройка Telegram API

1. Откройте <https://my.telegram.org> → **API development tools**.
2. Создайте приложение, скопируйте **api_id** и **api_hash**.
3. В приложении: **Settings → Telegram API** — введите их. API hash шифруется
   через Windows DPAPI и не хранится в открытом виде.
4. **Accounts → + Add account** — введите номер телефона, код подтверждения и,
   если включена, пароль 2FA.

## Запуск

```bat
python main.py
```

Данные хранятся в `%LOCALAPPDATA%\wech_dm` (в dev-режиме — в `.\data`):
база SQLite, сессии Telethon, темы, логи, бэкапы.

## Тестирование

```bat
python -m pytest tests -q
```

Тесты не требуют реального Telegram-аккаунта (Telegram API не используется).

## Сборка .exe (PyInstaller)

```bat
pip install pyinstaller
pyinstaller wech_dm.spec
```

Готовый файл: `dist\wech DM\wech DM.exe` (onedir). Подробности — в
`build/BUILD.md`. Пользовательские данные при этом продолжают сохраняться в
`%LOCALAPPDATA%\wech_dm`.

## Структура

```text
wech_dm/
├── main.py              # точка входа (qasync loop)
├── requirements.txt
├── alembic.ini          # миграции
├── app/context.py       # DI-контейнер сервисов
├── core/                # paths, config, logging, security (DPAPI), eventbus
├── models/              # 16 SQLAlchemy-моделей
├── services/            # база, настройки, аккаунты, telegram, чаты, контакты,
│                        # шаблоны, кампании, приглашения, очередь, аналитика,
│                        # активность, уведомления, темы, vault, плагины
├── modules/campaigns/   # исполнитель кампаний (FloodWait-aware)
├── migrations/          # Alembic environment + автогенерированная миграция
├── ui/                  # main_window, sidebar, палитра команд, компоненты,
│                        # фон (фото/видео с фильтрами), QSS-генератор, 19 страниц
├── plugins/             # локальные плагины
├── tests/               # pytest + GUI smoke test
└── build/               # инструкция сборки
```

## Решение проблем

| Проблема | Решение |
|---|---|
| Не приходит код | Проверьте номер в международном формате `+<код><номер>` |
| `Connection failed` | Проверьте api_id/api_hash в Settings и интернет; статус будет Error |
| FloodWait | Задача автоматически ставится на паузу на указанное Telegram время |
| Окно заблокировано | Введите пароль (Privacy Shield); снимается после ввода |
| Фон-видео не играет | Нужны кодеки MP4/WEBM (стандартны в Windows 10/11); проверьте громкость |
| База повреждена | WCH CORE → Backup database; восстановление копией файла из `backups/` |
| Логи | `%LOCALAPPDATA%\wech_dm\logs\wech_dm.log` (или `data\logs\` в dev) |
