import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();
async function test() {
  const conn = await mysql.createConnection({ host: process.env.SR_HOST, port: 9030, user: 'root', database: 'togu_rag' });
  const [rows] = await conn.query(`
    SELECT 
      url,
      ((c.content LIKE '%направлен%') + (c.content LIKE '%бюджетн%') + (c.content LIKE '%мест%') + (c.content LIKE '%информатик%')) as matches,
      LEFT(content, 100) AS preview
    FROM togu_chunk c
    ORDER BY matches DESC
    LIMIT 10
  `);
  console.log(rows);
  process.exit(0);
}
test();
