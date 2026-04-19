import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();
async function test() {
  const conn = await mysql.createConnection({ host: process.env.SR_HOST || '127.0.0.1',  port: 9030, user: 'root', database: 'togu_rag' });
  const [rows] = await conn.query("SELECT * FROM togu_chunk WHERE content LIKE '%Прикладная математика%'");
  console.log("Docs found:", rows.length);
  rows.forEach(r => console.log(r.url || 'null-url', r.content.substring(0, 100)));
  process.exit(0);
}
test();
