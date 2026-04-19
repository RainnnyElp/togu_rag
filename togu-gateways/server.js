import express from 'express';
import cors from 'cors';
import path from 'path';
import { fileURLToPath } from 'url';
import dotenv from 'dotenv';

dotenv.config();

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
const PORT = Number(process.env.PORT || 3000);

app.use(cors());
app.use(express.json());
app.use(express.static(path.join(__dirname, 'public')));

const sessions = new Map();

function buildReply(message, channel = 'web') {
  const text = String(message || '').trim();
  const normalized = text.toLowerCase();

  const common = {
    sessionMeta: {
      channel,
      timestamp: new Date().toISOString()
    }
  };

  if (!text) {
    return {
      ...common,
      reply: 'Напишите вопрос о поступлении, направлениях, документах или общежитии.',
      suggestions: ['Документы для поступления', 'Стоимость обучения', 'Контакты'],
      sources: []
    };
  }

  if (normalized.includes('документ')) {
    return {
      ...common,
      reply:
        'Для точного ответа по документам нужен официальный источник ТОГУ. В этом демо-шлюзе я специально показываю правильное поведение: если нет подтверждённой базы знаний, бот отвечает «нужно уточнить» и предлагает открыть источник.',
      suggestions: ['Что нужно загрузить в базу знаний?', 'Контакты приёмной комиссии', 'Как встроить виджет на сайт?'],
      sources: [
        {
          title: 'Пример: правила приёма (замените на реальный URL)',
          url: 'https://example.org/togu/admission-rules.pdf',
          label: 'PDF · пример источника'
        }
      ],
      chips: ['Нужно уточнить', 'Открыть источник']
    };
  }

  if (normalized.includes('контакт')) {
    return {
      ...common,
      reply:
        'Это демонстрационный ответ шлюза. Здесь удобно показывать карточки контактов, режим работы и кнопки быстрого действия. Подставьте реальные данные после подключения базы знаний или справочника.',
      suggestions: ['Показать быстрые кнопки', 'Как сделать /contacts в Telegram', 'Сценарий для сайта'],
      sources: [
        {
          title: 'Пример: страница контактов (замените на реальный URL)',
          url: 'https://example.org/togu/contacts',
          label: 'HTML · пример источника'
        }
      ],
      cards: [
        {
          title: 'Приёмная комиссия',
          lines: ['Телефон: подставьте реальный номер', 'Email: подставьте реальный email', 'Режим: подставьте расписание']
        }
      ]
    };
  }

  if (normalized.includes('общежит')) {
    return {
      ...common,
      reply:
        'Для темы общежития виджет и Telegram показывают одинаковую механику: короткий ответ, источник и быстрые продолжения диалога. На стороне backend вы позже подключите RAG или справочник.',
      suggestions: ['Порядок заселения', 'Нужны ли льготы?', 'Где взять официальный документ?'],
      sources: [
        {
          title: 'Пример: положение об общежитии',
          url: 'https://example.org/togu/dormitory-policy.pdf',
          label: 'PDF · пример источника'
        }
      ]
    };
  }

  if (normalized.includes('telegram')) {
    return {
      ...common,
      reply:
        'Telegram-шлюз уже подготовлен: бот работает через long polling, поддерживает /start, /help, /reset, quick reply-кнопки и отправку сообщений в общий API /api/chat.',
      suggestions: ['Как запустить Telegram-бота?', 'Где вставить токен?', 'Как сменить polling на webhook?'],
      sources: []
    };
  }

  if (normalized.includes('сайт') || normalized.includes('виджет') || normalized.includes('widget')) {
    return {
      ...common,
      reply:
        'Виджет сайта — это плавающая кнопка в правом нижнем углу, раскрывающаяся в компактное окно чата. Он уже поддерживает сохранение истории, индикатор печати, быстрые кнопки, адаптивную вёрстку и отдельные карточки источников.',
      suggestions: ['Как встроить на любой сайт?', 'Как поменять цвета?', 'Как подключить реальный backend?'],
      sources: []
    };
  }

  if (normalized.includes('погод') || normalized.includes('политик') || normalized.includes('математик')) {
    return {
      ...common,
      reply:
        'Я помощник по вопросам ТОГУ и поступления. Вне этой темы шлюз корректно возвращает пользователя к профильным сценариям: документы, направления, стоимость, общежитие, контакты.',
      suggestions: ['Поступление', 'Направления', 'Стоимость', 'Контакты'],
      sources: []
    };
  }

  return {
    ...common,
    reply:
      'Это рабочий mock-ответ общего API. Сейчас он нужен только для проверки механики двух шлюзов. Позже вы подключите сюда ваш реальный router / script engine / RAG.',
    suggestions: ['Документы для поступления', 'Контакты', 'Telegram', 'Виджет сайта'],
    sources: []
  };
}

app.get('/api/health', (_req, res) => {
  res.json({ ok: true, service: 'togu-gateways-demo', time: new Date().toISOString() });
});

app.post('/api/chat', (req, res) => {
  const { message, sessionId, channel = 'web', user = {} } = req.body || {};
  const id = sessionId || `session_${Math.random().toString(36).slice(2, 10)}`;
  const history = sessions.get(id) || [];

  const answer = buildReply(message, channel);

  history.push(
    { role: 'user', text: String(message || ''), at: new Date().toISOString(), user },
    { role: 'assistant', text: answer.reply, at: new Date().toISOString() }
  );
  sessions.set(id, history.slice(-50));

  res.json({
    sessionId: id,
    ...answer,
    historySize: sessions.get(id).length
  });
});

app.post('/api/reset', (req, res) => {
  const { sessionId } = req.body || {};
  if (sessionId) {
    sessions.delete(sessionId);
  }
  res.json({ ok: true });
});

app.get('/embed.js', (_req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'embed.js'));
});

app.get('*', (req, res, next) => {
  if (req.path.startsWith('/api/')) return next();
  res.sendFile(path.join(__dirname, 'public', 'index.html'));
});

app.listen(PORT, () => {
  console.log(`TOGU gateways demo running on http://localhost:${PORT}`);
});
