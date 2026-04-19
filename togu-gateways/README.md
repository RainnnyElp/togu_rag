# TOGU gateways demo

Готовый прототип **двух пользовательских шлюзов** для вашего бота:

1. **Сайт-виджет** — раскрывающийся чат в правом нижнем углу.
2. **Telegram-бот** — отдельный канал, подключённый к тому же backend API.

Важно: в этом наборе **нет реального “мозга” бота**. Вместо него есть **mock API**, чтобы вы могли проверить механику, UX и визуал. Дальше вы просто замените mock на свой router / script engine / RAG.

---

## Что входит

- `server.js` — локальный demo-server + mock API `/api/chat`
- `public/widget.js` — логика веб-виджета
- `public/widget.css` — стили веб-виджета
- `public/embed.js` — готовый встраиваемый loader
- `telegram/bot.js` — Telegram gateway через long polling
- `public/index.html` — демо-страница, где виджет уже подключён

---

## Быстрый запуск

### 1) Установить Node.js
Нужен Node.js 18+.

### 2) Установить зависимости

```bash
cd togu-gateways
npm install
```

### 3) Подготовить `.env`

```bash
cp .env.example .env
```

Если вы на Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

### 4) Запустить demo-server

```bash
npm run dev
```

Откройте в браузере:

```text
http://localhost:3000
```

Справа внизу увидите готовый виджет.

---

## Что проверить в виджете

### Базовая механика
- плавающая кнопка в правом нижнем углу
- раскрытие / сворачивание
- сохранение истории в `localStorage`
- индикатор “печатает…”
- отправка по Enter
- перенос строки по Shift+Enter
- сброс сессии

### UX
- стартовый экран с быстрыми действиями
- пузыри сообщений user / assistant
- карточки источников
- карточки контактов
- быстрые продолжения диалога после ответа
- мобильная адаптация

### Тестовые фразы
- `Документы`
- `Контакты`
- `Общежитие`
- `Telegram`
- `Как встроить виджет на сайт?`
- `Какая погода завтра?`

---

## Как встроить виджет на реальный сайт

На любой странице сайта вставьте:

```html
<script>
  window.TOGU_CHAT_CONFIG = {
    apiBaseUrl: 'https://your-domain.ru/api',
    title: 'Помощник ТОГУ',
    subtitle: 'Онлайн-консультант',
    accentColor: '#1d4ed8',
    quickActions: ['Документы', 'Контакты', 'Общежитие', 'Стоимость'],
    welcomeMessage: 'Здравствуйте! Я помогу с вопросами о поступлении и сервисах ТОГУ.'
  };
</script>
<script src="https://your-domain.ru/embed.js" defer></script>
```

### Что нужно заменить
- `apiBaseUrl` → URL вашего backend
- `title`, `subtitle`, `accentColor` → под ваш бренд
- quick actions → под ваш MVP

---

## API-контракт между шлюзами и backend

### POST `/api/chat`

Запрос:

```json
{
  "message": "Документы",
  "sessionId": "session_123",
  "channel": "web",
  "user": {
    "page": "https://site/page"
  }
}
```

Ответ:

```json
{
  "sessionId": "session_123",
  "reply": "Текст ответа",
  "sources": [
    {
      "title": "Правила приёма",
      "url": "https://example.org/doc.pdf",
      "label": "PDF"
    }
  ],
  "suggestions": ["Контакты", "Стоимость"],
  "cards": [
    {
      "title": "Приёмная комиссия",
      "lines": ["Телефон: ...", "Email: ..."]
    }
  ],
  "sessionMeta": {
    "channel": "web",
    "timestamp": "2026-01-01T10:00:00.000Z"
  }
}
```

Оба шлюза уже работают именно с таким форматом.

---

## Telegram: как протестировать

### 1) Создайте бота у @BotFather
Получите токен.

### 2) Запишите токен в `.env`

```env
TELEGRAM_BOT_TOKEN=ваш_токен_сюда
CHAT_API_URL=http://localhost:3000/api/chat
```

### 3) Запустите backend

```bash
npm run dev
```

### 4) В другом терминале запустите Telegram gateway

```bash
npm run bot
```

### 5) Откройте бота в Telegram
Проверьте:
- `/start`
- `/help`
- `/reset`
- кнопки `Документы`, `Контакты`, `Общежитие`
- обычный ввод текста

---

## Что уже продумано в механике

### Для сайта
- независимый виджет, не привязанный к фреймворку
- можно подключать на чистый HTML, PHP, WordPress, Tilda, SSR-проект и т.д.
- единый API-контракт
- расширяемые карточки ответа
- локальное хранение истории
- легко заменить REST на stream/WebSocket позже

### Для Telegram
- один и тот же backend-контракт с сайтом
- long polling для простой локальной отладки
- inline-кнопки + reply keyboard
- отдельные Telegram-сессии по chat id
- легко заменить на webhook в production

---

## Что я рекомендую сделать следующим шагом

1. Оставить этот UI как клиентский слой.
2. Вместо mock-логики в `server.js` подключить ваш реальный backend:
   - router
   - script engine
   - RAG
3. В `sources` отдавать только реальные официальные ссылки.
4. Для Telegram в production перейти на webhook.
5. Вынести виджет на отдельный поддомен, например `chat.togu.ru`.

---

## Где менять визуал

### Основные настройки
- `public/widget.css` — стили
- `window.TOGU_CHAT_CONFIG` — бренд, тексты, кнопки

### Ключевые точки
- радиус, тени, цвета → `widget.css`
- стартовые кнопки → `quickActions`
- приветствие → `welcomeMessage`
- заголовок и статус → `title`, `subtitle`

---

## Где менять механику

### Сайт
- `public/widget.js`
  - отправка сообщений
  - сброс сессии
  - рендер карточек
  - localStorage

### Telegram
- `telegram/bot.js`
  - команды
  - inline buttons
  - polling
  - проксирование в API

### Backend mock
- `server.js`
  - логика `/api/chat`
  - сценарии demo-ответов
  - хранение сессий

---

## Минимальный production-план

### Сайт-виджет
- разместить `embed.js`, `widget.js`, `widget.css` на вашем домене
- backend перевести на HTTPS
- включить rate limit и логирование
- добавить consent/banner при необходимости

### Telegram
- перевести с polling на webhook
- запускать как отдельный process/service
- добавить retry/logging/monitoring

---

## Если хотите быстро довести до следующего этапа

Следующий логичный шаг — я могу на базе этого прототипа сделать вам уже **боевой backend-слой**:
- единый `router`
- script commands
- подключение вашей базы знаний
- ответы с источниками
- admin upload flow

