import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();
async function test() {
  const conn = await mysql.createConnection({ host: process.env.SR_HOST || '127.0.0.1', port: 9030, user: 'root', database: 'togu_rag' });
  const [rows] = await conn.query("SELECT title, COUNT(*) as cnt FROM togu_chunk GROUP BY title ORDER BY cnt DESC LIMIT 5");
  console.log("Chunk counts by title:");
  console.log(rows);
  const [docs] = await conn.query("SELECT source_url, status, COUNT(*) as cnt FROM togu_document GROUP BY source_url, status ORDER BY cnt DESC LIMIT 5");
  console.log("Docs:");
  console.log(docs);
  process.exit(0);
}
test();
