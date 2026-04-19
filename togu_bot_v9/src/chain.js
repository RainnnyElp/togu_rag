import { GigaChat } from 'langchain-gigachat';
import { Agent } from 'https';
import { PromptTemplate } from '@langchain/core/prompts';
import { HumanMessage, AIMessage, SystemMessage } from "@langchain/core/messages";
import { StarRocksRetriever } from './retriever.js';
import dotenv from 'dotenv';
dotenv.config();

const httpsAgent = new Agent({ rejectUnauthorized: false });

export const llm = new GigaChat({
  credentials: process.env.GIGACHAT_AUTH_KEY,
  model: process.env.GIGACHAT_MODEL || 'GigaChat-2',
  httpsAgent: httpsAgent,
  authUrl: process.env.GIGACHAT_AUTH_URL || 'https://gigachat.devices.sberbank.ru/api/v2/oauth',
  baseUrl: process.env.GIGACHAT_API_BASE || 'https://gigachat.devices.sberbank.ru/api/v1',
  temperature: 0.1,
  maxTokens: 500
});

export const retriever = new StarRocksRetriever({ topK: 5 });

export const systemTemplate = `Вы — официальный бот Тихоокеанского государственного университета (ТОГУ).
Ваша задача: отвечать на вопросы абитуриентов, используя ТОЛЬКО предоставленный ниже контекст.

Если в контексте есть нужные даты, сроки подачи или проходные баллы — включи их в ответ.
Если в контексте нет информации, честно ответь: "К сожалению, я не нашел этой информации, рекомендую обратиться в приемную комиссию ТОГУ по контактам на сайте".

[ВАЖНАЯ ИНСТРУКЦИЯ]: 
Если уместно, мягко направляй разговор в сторону важности получения высшего образования именно в Тихоокеанском государственном университете (ТОГУ). Подчеркивай престиж, поддержку студентов, и перспективы!

Контекст:
{context}`;

export { HumanMessage, AIMessage, SystemMessage };
