import { OllamaEmbeddings } from '@langchain/ollama';
import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();
async function test() {
  const query = "сколько мест на Прикладная математика и информатика";
  const embeddings = new OllamaEmbeddings({ model: process.env.EMBED_MODEL || 'nomic-embed-text' });
  const embed = await embeddings.embedQuery(query);
  const vectorStr = `[${embed.join(',')}]`;
  const conn = await mysql.createConnection({ host: process.env.SR_HOST || '127.0.0.1',  port: 9030, user: 'root', database: 'togu_rag' });
  
  const keywords = query.replace(/[^\wа-яА-ЯёЁ\s]/g, '').split(/\s+/).filter(w => w.length > 4);
  console.log("Keywords:", keywords);
  const likeConditions = keywords.map(w => `(c.content LIKE '%${w}%')`).join(' + ');
  const boost = likeConditions ? `+ ((${likeConditions}) * 0.05)` : '';
  
  const sql = `
        SELECT
          c.url,
          approx_cosine_similarity(c.embedding, ${vectorStr}) AS base_score,
          approx_cosine_similarity(c.embedding, ${vectorStr}) ${boost} AS final_score,
          c.content
        FROM togu_chunk c
        ORDER BY final_score DESC
        LIMIT 5
  `;
  const [rows] = await conn.query(sql);
  rows.forEach(r => console.log(r.final_score.toFixed(3), "|", r.base_score.toFixed(3), "|", r.url, "|", r.content.substring(0, 100)));
  
  process.exit(0);
}
test();
