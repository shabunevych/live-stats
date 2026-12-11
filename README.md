# Живі перегляди — Telegram Mini App

Сторінка показує суму переглядів на всіх акаунтах і розбивку по кожному.
- **TikTok** — цифри з таблиці Notion «Live stats» (Claude вносить їх зі скрінів аналітики).
- **YouTube** — автоматично через YouTube Data API.
- Кожні 30 хвилин GitHub сам збирає дані й оновлює сторінку. Між оновленнями лічильник рахує за середнім темпом переглядів.

Усе безкоштовно.

## Що зробити людині (один раз)

1. **GitHub.** Зареєструйся на github.com і створи **публічний** репозиторій `live-stats`. Завантаж туди вміст цієї папки (або дай Claude зробити це у вбудованому браузері, коли ти увійдеш у GitHub).
2. **Notion-токен.** notion.so/profile/integrations → New integration → тип Internal → скопіюй **Internal Integration Secret**.
   Потім відкрий таблицю «Live stats» → «•••» вгорі праворуч → Connections → додай цю інтеграцію.
3. **YouTube-ключ.** console.cloud.google.com → створи проєкт → APIs & Services → Library → **YouTube Data API v3** → Enable → Credentials → Create credentials → API key. (Бажано обмежити ключ лише YouTube Data API v3.)
4. **Секрети в GitHub.** Репозиторій → Settings → Secrets and variables → Actions → New repository secret. Додай три:
   - `NOTION_TOKEN` — секрет з кроку 2
   - `NOTION_DB_ID` — `4270124e030681e1a693f524fc957d79`
   - `YOUTUBE_API_KEY` — ключ з кроку 3
5. **Увімкни сторінку.** Settings → Pages → Source: Deploy from a branch → Branch: `main`, папка `/docs` → Save. Через хвилину з'явиться адреса на кшталт `https://<логін>.github.io/live-stats/`.
6. **Бот.** У Telegram: @BotFather → `/newbot` → назва. Потім `/mybots` → твій бот → Bot Settings → Menu Button → вкажи адресу з кроку 5.
7. **Перший запуск.** Репозиторій → Actions → «Оновлення переглядів» → Run workflow.

Токени й ключі вводь лише сам: нікому їх не пересилай.

## Що робить Claude
- оновлює цифри TikTok у Notion зі скрінів;
- додає посилання на YouTube-канали в колонку «Посилання»;
- змінює вигляд сторінки, тексти й набір акаунтів.
