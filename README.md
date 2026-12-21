# Giveaway Bot

Telegram-бот для розыгрышей в каналах: проверка подписок, автозавершение по таймеру,
переигровка победителя, рассылка. Розыгрыш создаётся в Mini App (`webapp/`) или пошагово в чате.

Стек: Python 3.11+, aiogram 3, SQLAlchemy 2 (async) + SQLite, APScheduler, pydantic-settings.

## Языки

Бот говорит по-русски с теми, у кого Telegram на русском (а также украинском, белорусском,
казахском), и по-английски со всеми остальными. Все тексты — в `bot/i18n.py`, тексты Mini App —
в словаре `I18N` в `webapp/index.html`. Пост в канале и итоги пишутся на языке создателя розыгрыша.

## Бренд

Маскот — кошка Клякса. Аватарка, баннеры описания (640×360) и позы лежат в `brand/`.

## Запуск

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # заполните BOT_TOKEN, ADMIN_IDS, WEBAPP_URL
python -m bot.main
```

## Mini App

`webapp/index.html` — статическая страница без своего сервера. Бот передаёт в неё список
каналов через параметр `?d=`, а форма возвращает данные боту через `Telegram.WebApp.sendData`.
Все данные заново проверяются на стороне бота.

Страница публикуется на GitHub Pages автоматически (`.github/workflows/pages.yml`) при каждом
изменении `webapp/`. Адрес вида `https://<user>.github.io/<repo>/` укажите в `WEBAPP_URL`.
Если `WEBAPP_URL` не задан, бот создаёт розыгрыши пошагово в чате.
