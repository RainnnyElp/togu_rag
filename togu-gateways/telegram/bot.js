import dotenv from 'dotenv';

dotenv.config();

const token = process.env.TELEGRAM_BOT_TOKEN;
const apiUrl = process.env.CHAT_API_URL || 'http://localhost:3000/api/chat';
const pollInterval = Number(process.env.BOT_POLL_INTERVAL_MS || 1500);

if (!token) {
  console.error('Missing TELEGRAM_BOT_TOKEN in .env');
  process.exit(1);
}

const tgApi = `https://api.telegram.org/bot${token}`;
let offset = 0;
const sessions = new Map();

function keyboard(rows) {
  return {
    keyboard: rows,
    resize_keyboard: true,
    one_time_keyboard: false,
    input_field_placeholder: 'Напишите вопрос о ТОГУ'
  };
}

function inlineButtons(labels) {
  return {
    inline_keyboard: labels.map((label) => [{ text: label, callback_data: `ask:${label}` }])
  };
}

async function tg(method, body = {}) {
  const response = await fetch(`${tgApi}/${method}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });

  const data = await response.json();
  if (!data.ok) {
    throw new Error(`Telegram API error in ${method}: ${JSON.stringify(data)}`);
  }
  return data.result;
}

async function sendText(chatId, text, extra = {}) {
  return tg('sendMessage', {
    chat_id: chatId,
    text,
    parse_mode: 'HTML',
    ...extra
  });
}

async function answerCallback(id, text = '') {
  return tg('answerCallbackQuery', {
    callback_query_id: id,
    text,
    show_alert: false
  });
}

async function sendTyping(chatId) {
  return tg('sendChatAction', { chat_id: chatId, action: 'typing' });
}

async function resetSession(chatId) {
  sessions.delete(chatId);
}

function mainKeyboard() {
  return keyboard([
    ['Документы', 'Контакты'],
    ['Общежитие', 'Как работает бот?'],
    ['/help', '/reset']
  ]);
}

async function callChatApi(chatId, text, user) {
  const sessionId = sessions.get(chatId) || null;
  const response = await fetch(apiUrl, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      message: text,
      sessionId,
      channel: 'telegram',
      user
    })
  });
  const payload = await response.json();
  if (payload.sessionId) sessions.set(chatId, payload.sessionId);
  return payload;
}

function formatSources(payload) {
  const sources = Array.isArray(payload.sources) ? payload.sources : [];
  if (!sources.length) return '';
  return '\n\n<b>Источники:</b>\n' + sources.map((item, i) => `${i + 1}. <a href="${item.url}">${item.title}</a>`).join('\n');
}

async function handleTextMessage(message) {
  const chatId = message.chat.id;
  const text = (message.text || '').trim();

  if (!text) return;

  if (text === '/start') {
    await sendText(
      chatId,
      'Здравствуйте! Это Telegram‑шлюз для вашего бота ТОГУ. Сейчас он подключён к общему demo API и нужен для теста UX и механики.',
      { reply_markup: mainKeyboard() }
    );
    await sendText(chatId, 'Попробуйте кнопку ниже или просто отправьте свой вопрос.', {
      reply_markup: inlineButtons(['Документы', 'Контакты', 'Общежитие'])
    });
    return;
  }

  if (text === '/help') {
    await sendText(
      chatId,
      'Команды:\n/start — приветствие\n/help — подсказка\n/reset — очистить сессию\n\nКнопки и обычные сообщения уходят в единый backend API /api/chat.',
      { reply_markup: mainKeyboard() }
    );
    return;
  }

  if (text === '/reset') {
    await resetSession(chatId);
    await sendText(chatId, 'Сессия очищена. Можете начать заново.', { reply_markup: mainKeyboard() });
    return;
  }

  try {
    await sendTyping(chatId);
    const payload = await callChatApi(chatId, text, {
      username: message.from?.username || null,
      first_name: message.from?.first_name || null,
      last_name: message.from?.last_name || null
    });

    await sendText(chatId, `${payload.reply}${formatSources(payload)}`, {
      disable_web_page_preview: true,
      reply_markup: payload.suggestions?.length ? inlineButtons(payload.suggestions.slice(0, 4)) : mainKeyboard()
    });
  } catch (error) {
    console.error(error);
    await sendText(chatId, 'Не удалось получить ответ от backend API. Проверьте, что локальный сервер запущен.', {
      reply_markup: mainKeyboard()
    });
  }
}

async function handleCallback(callback) {
  const chatId = callback.message.chat.id;
  const data = callback.data || '';
  await answerCallback(callback.id, 'Отправляю запрос');

  if (data.startsWith('ask:')) {
    const text = data.slice(4);
    try {
      await sendTyping(chatId);
      const payload = await callChatApi(chatId, text, {
        username: callback.from?.username || null,
        first_name: callback.from?.first_name || null
      });
      await sendText(chatId, `${payload.reply}${formatSources(payload)}`, {
        disable_web_page_preview: true,
        reply_markup: payload.suggestions?.length ? inlineButtons(payload.suggestions.slice(0, 4)) : mainKeyboard()
      });
    } catch (error) {
      console.error(error);
      await sendText(chatId, 'Ошибка запроса. Проверьте backend.', { reply_markup: mainKeyboard() });
    }
  }
}

async function poll() {
  while (true) {
    try {
      const updates = await tg('getUpdates', {
        offset,
        timeout: 30,
        allowed_updates: ['message', 'callback_query']
      });

      for (const update of updates) {
        offset = update.update_id + 1;
        if (update.message) {
          await handleTextMessage(update.message);
        }
        if (update.callback_query) {
          await handleCallback(update.callback_query);
        }
      }
    } catch (error) {
      console.error('Polling error:', error.message);
      await new Promise((resolve) => setTimeout(resolve, pollInterval));
    }
  }
}

console.log('Telegram gateway is running in long polling mode...');
poll();
