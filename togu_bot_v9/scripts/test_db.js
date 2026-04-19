import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();
async function test() {
  const conn = await mysql.createConnection({
    host: process.env.SR_HOST || '127.0.0.1',  port: parseInt(process.env.SR_PORT || '9030', 10), user: process.env.SR_USER || 'root', password: process.env.SR_PASS || '', database: process.env.SR_DB || 'togu_rag'
  });
  const [rows] = await conn.query("SELECT url, content FROM togu_chunk WHERE url LIKE '%мест%' LIMIT 5");
  console.log("Docs found:", rows.length);
  rows.forEach(r => console.log(r.url, "|", r.content.substring(0, 150)));
  process.exit(0);
}
test();
