import { OllamaEmbeddings } from '@langchain/ollama';
import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();

async function test() {
  const query = "сколько мест на Прикладная математика и информатика?";
  const keywords = query.replace(/[^\wа-яА-ЯёЁ\s]/gi, '').split(/\s+/).filter(w => w.length > 4);
  const likeConditions = keywords.map(w => `(LOWER(c.content) LIKE LOWER('%${w}%'))`).join(' + ');
  const boost = likeConditions ? `+ ((${likeConditions}) * 0.05)` : '';
  
  const embeddings = new OllamaEmbeddings({ model: process.env.EMBED_MODEL || 'nomic-embed-text' });
  const embed = await embeddings.embedQuery(query);
  const vectorStr = `[${embed.join(',')}]`;
  
  const conn = await mysql.createConnection({ host: process.env.SR_HOST || '127.0.0.1', port: 9030, user: 'root', database: 'togu_rag' });
  
  const sql = `
    SELECT
      c.url,
      ${likeConditions} AS matched_keywords,
      approx_cosine_similarity(c.embedding, ${vectorStr}) AS base,
      (approx_cosine_similarity(c.embedding, ${vectorStr}) ${boost}) AS final_score,
      c.content
    FROM togu_chunk c
    ORDER BY final_score DESC
    LIMIT 10
  `;
  const [rows] = await conn.query(sql);
  rows.forEach(r => console.log(r.final_score.toFixed(3), "| matches:", r.matched_keywords, "| base:", r.base.toFixed(3), "| url:", r.url, "|", r.content.substring(0, 100).replace(/\n/g, ' ')));
  process.exit(0);
}
test();
