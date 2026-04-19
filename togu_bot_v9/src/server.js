import express from 'express';
import cors from 'cors';
import dotenv from 'dotenv';
import { v4 as uuidv4 } from 'uuid';
import { llm, retriever, systemTemplate, HumanMessage, AIMessage, SystemMessage } from './chain.js';
import path from 'path';
import { fileURLToPath } from 'url';

dotenv.config();

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
app.use(cors());
app.use(express.json());

// Serve static files from togu-gateways/public
app.use(express.static(path.join(__dirname, '../../togu-gateways/public')));

const PORT = process.env.PORT || 9034;

// Context Store: In-memory map (sessionID -> messages array)
const contextStore = new Map();
const MAX_HISTORY = 4;

function getContextHistory(sessionId) {
  if (!sessionId || !contextStore.has(sessionId)) {
    return [];
  }
  return contextStore.get(sessionId);
}

function addToHistory(sessionId, humanText, aiText) {
  if (!sessionId) return;
  if (!contextStore.has(sessionId)) {
    contextStore.set(sessionId, []);
  }
  const history = contextStore.get(sessionId);
  history.push(new HumanMessage(humanText));
  history.push(new AIMessage(aiText));

  // keep last MAX_HISTORY pairs (x2 = 8 messages)
  while (history.length > MAX_HISTORY * 2) {
    history.shift();
  }
}

// Scripted Fast Path
const FAQS = {
  dorm: "Для получения общежития необходимо указать об этом в заявлении при подаче документов. Места распределяются в порядке очереди и баллов.",
  contacts: "Приемная комиссия: Телефон: 8 (4212) 76-85-05, Email: pk@pnu.edu.ru, Сайт: https://pnu.edu.ru/ru/applicant/",
};

function checkFastPath(text) {
  const lower = text.toLowerCase().trim();
  if (lower === '/dorm' || lower === 'общежитие') {
    return { reply: FAQS.dorm, suggestions: ['Контакты', 'Сайт'] };
  }
  if (lower === '/contacts' || lower === 'контакты') {
    return { reply: FAQS.contacts, suggestions: ['Общежитие', 'Сайт'] };
  }
  if (lower === '/site' || lower === 'сайт') {
    return { reply: "Сайт для абитуриентов ТОГУ: https://pnu.edu.ru/ru/applicant/", suggestions: ['Контакты', 'Общежитие'] };
  }
  return null;
}

// SSE helper: write a single SSE data frame
function sseWrite(res, data) {
  if (typeof data === 'string') {
    res.write('data: ' + data + '\n\n');
  } else {
    res.write('data: ' + JSON.stringify(data) + '\n\n');
  }
}

// Ambiguity check
function checkAmbiguity(rawDocs) {
  if (rawDocs.length < 2) return [];
  const top1 = rawDocs[0].metadata.score;
  const top2 = rawDocs[1].metadata.score;
  if (top1 < 0.6 || Math.abs(top1 - top2) > 0.04) return [];

  let hasBak = false, hasMag = false;
  for (const d of rawDocs.slice(0, 3)) {
    const t = d.pageContent.toLowerCase();
    if (t.includes('бакалавриат')) hasBak = true;
    if (t.includes('магистратура')) hasMag = true;
  }
  if (hasBak && hasMag) return ['Сроки: Бакалавриат', 'Сроки: Магистратура'];
  return [];
}

app.post('/api/reset', (req, res) => {
  const { sessionId } = req.body;
  if (sessionId) contextStore.delete(sessionId);
  res.json({ success: true });
});

app.post('/api/chat', async (req, res) => {
  const { message, sessionId: incomingSessionId, channel } = req.body;
  if (!message) return res.status(400).json({ error: "Missing 'message'" });

  const sessionId = incomingSessionId || uuidv4();

  // Fast path / scripted commands
  const fastResult = checkFastPath(message);
  if (fastResult) {
    addToHistory(sessionId, message, fastResult.reply);
    if (channel === 'web_stream') {
      res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache', 'Connection': 'keep-alive' });
      sseWrite(res, { sessionId, reply: fastResult.reply, suggestions: fastResult.suggestions, sources: [] });
      sseWrite(res, '[DONE]');
      return res.end();
    }
    return res.json({ reply: fastResult.reply, sessionId, suggestions: fastResult.suggestions, sessionMeta: { timestamp: new Date().toISOString() } });
  }

  try {
    // 1. Retrieval
    const rawDocs = await retriever._getDocuments(message);
    const context = rawDocs.map(d => d.pageContent).join('\n\n');

    const sources = rawDocs.map(doc => ({
      title: doc.metadata.title || "Документ",
      url: doc.metadata.url || "#",
    }));

    // 2. Ambiguity check
    const ambiguityButtons = checkAmbiguity(rawDocs);
    if (ambiguityButtons.length > 0 && channel !== 'web_stream') {
      return res.json({ reply: "Уточните, пожалуйста. О каком уровне образования идет речь?", suggestions: ambiguityButtons, sessionId, sessionMeta: { timestamp: new Date().toISOString() } });
    }

    // 3. Format Messages
    const sysMsgText = systemTemplate.replace('{context}', context);
    const history = getContextHistory(sessionId);

    console.log(`[LLM] Request: "${message}" | Session: ${sessionId} | History: ${history.length} | Context: ${context.length} chars`);

    const messages = [
      new SystemMessage(sysMsgText),
      ...history,
      new HumanMessage(message)
    ];

    // 4. Respond
    if (channel === 'web_stream') {
      res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache', 'Connection': 'keep-alive' });
      sseWrite(res, { sessionId, sources, suggestions: [] });

      let fullResponse = "";
      const stream = await llm.stream(messages);
      for await (const chunk of stream) {
        const text = chunk.content;
        fullResponse += text;
        sseWrite(res, { chunk: text });
      }
      addToHistory(sessionId, message, fullResponse);
      sseWrite(res, '[DONE]');
      return res.end();
    }

    // Fallback: standard JSON
    const response = await llm.invoke(messages);
    addToHistory(sessionId, message, response.content);
    return res.json({ reply: response.content, sessionId, sources, suggestions: [], sessionMeta: { timestamp: new Date().toISOString() } });

  } catch (error) {
    console.error("Chat API error:", error.message || error);
    if (channel === 'web_stream') {
      try {
        sseWrite(res, { chunk: "Извините, произошла ошибка при обработке. Попробуйте еще раз.\n" });
        sseWrite(res, '[DONE]');
      } catch(_) {}
      return res.end();
    }
    return res.status(500).json({ reply: "Ошибка сервера.", error: error.message });
  }
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`TOGU Chat API running on http://0.0.0.0:${PORT}`);
});
