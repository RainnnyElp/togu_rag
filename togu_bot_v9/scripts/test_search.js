import { OllamaEmbeddings } from '@langchain/ollama';
import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();
async function test() {
  const embeddings = new OllamaEmbeddings({ model: process.env.EMBED_MODEL || 'nomic-embed-text' });
  const embed = await embeddings.embedQuery("сколько мест на Прикладная математика и информатика");
  const vectorStr = `[${embed.join(',')}]`;
  const conn = await mysql.createConnection({ host: process.env.SR_HOST || '127.0.0.1',  port: 9030, user: 'root', database: 'togu_rag' });
  
  // Find highest score in general
  const [general] = await conn.query(`SELECT approx_cosine_similarity(embedding, ${vectorStr}) AS score, content FROM togu_chunk ORDER BY score DESC LIMIT 1`);
  console.log("Top general match score:", general[0].score, general[0].content.substring(0, 100));
  
  // Find highest score specifically in the xlsx file
  const [xlsx] = await conn.query(`SELECT approx_cosine_similarity(embedding, ${vectorStr}) AS score, content FROM togu_chunk WHERE url LIKE '%Количество мест%' ORDER BY score DESC LIMIT 1`);
  console.log("Top xlsx match score:", xlsx[0].score, xlsx[0].content.substring(0, 100));
  
  process.exit(0);
}
test();
