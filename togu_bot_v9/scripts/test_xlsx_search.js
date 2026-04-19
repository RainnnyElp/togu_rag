import { OllamaEmbeddings } from '@langchain/ollama';
import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();

async function test() {
  const conn = await mysql.createConnection({ host: process.env.SR_HOST, port: 9030, user: 'root', database: 'togu_rag' });
  
  // 1. Check if xlsx chunks exist at all
  const [xlsxChunks] = await conn.query("SELECT COUNT(*) as cnt FROM togu_chunk WHERE url LIKE '%Количество мест%'");
  console.log("XLSX chunks in DB:", xlsxChunks[0].cnt);

  // 2. Find the specific chunk with Прикладная математика
  const [specific] = await conn.query("SELECT content FROM togu_chunk WHERE content LIKE '%Прикладная математика и информатик%' LIMIT 3");
  console.log("\nChunks mentioning 'Прикладная математика и информатика':", specific.length);
  specific.forEach((r, i) => console.log(`  Chunk ${i+1}: ${r.content.substring(0, 200)}`));

  // 3. Now test vector similarity for that specific question
  const embeddings = new OllamaEmbeddings({ model: process.env.EMBED_MODEL || 'nomic-embed-text' });
  const embed = await embeddings.embedQuery("сколько мест на Прикладная математика и информатика");
  const vectorStr = `[${embed.join(',')}]`;
  
  const [ranked] = await conn.query(`
    SELECT 
      approx_cosine_similarity(embedding, ${vectorStr}) AS score,
      url,
      LEFT(content, 150) AS preview
    FROM togu_chunk 
    WHERE url LIKE '%Количество мест%'
    ORDER BY score DESC
    LIMIT 3
  `);
  console.log("\nTop XLSX matches by vector similarity:");
  ranked.forEach(r => console.log(`  Score: ${r.score.toFixed(4)} | ${r.preview}`));

  // 4. Compare with overall top scores
  const [overall] = await conn.query(`
    SELECT 
      approx_cosine_similarity(embedding, ${vectorStr}) AS score,
      url,
      LEFT(content, 100) AS preview
    FROM togu_chunk
    ORDER BY score DESC
    LIMIT 3
  `);
  console.log("\nOverall top matches:");
  overall.forEach(r => console.log(`  Score: ${r.score.toFixed(4)} | ${r.url} | ${r.preview}`));

  process.exit(0);
}
test();
