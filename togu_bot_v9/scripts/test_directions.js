import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();

async function test() {
  const conn = await mysql.createConnection({ host: process.env.SR_HOST, port: 9030, user: 'root', database: 'togu_rag' });
  
  // 1. Check what directions exist in "Количество мест"
  const [rows] = await conn.query("SELECT content FROM togu_chunk WHERE url LIKE '%Количество мест%' AND content LIKE '%бюджет%' LIMIT 5");
  console.log("=== Chunks with 'бюджет' from places table ===");
  rows.forEach((r, i) => console.log(`${i+1}: ${r.content.substring(0, 200)}`));

  // 2. What does a typical "Информатика" chunk look like?
  const [info] = await conn.query("SELECT content FROM togu_chunk WHERE content LIKE '%Информатика%' AND url LIKE '%Количество мест%' LIMIT 3");
  console.log("\n=== 'Информатика' chunks from places table ===");
  info.forEach((r, i) => console.log(`${i+1}: ${r.content.substring(0, 250)}`));

  // 3. Total chunk count
  const [cnt] = await conn.query("SELECT COUNT(*) as total FROM togu_chunk");
  console.log(`\nTotal chunks in DB: ${cnt[0].total}`);

  process.exit(0);
}
test();
