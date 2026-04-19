import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();
async function test() {
  const conn = await mysql.createConnection({ host: process.env.SR_HOST, port: 9030, user: 'root', database: 'togu_rag' });
  const [rows] = await conn.query(`
    SELECT content
    FROM togu_chunk
    WHERE content LIKE '%Информатика и вычислительная техника%'
    AND url LIKE '%Количество мест%'
  `);
  console.log(rows[0].content);
  console.log("Matches 'бюджетн':", rows[0].content.toLowerCase().includes('бюджетн'));
  process.exit(0);
}
test();
