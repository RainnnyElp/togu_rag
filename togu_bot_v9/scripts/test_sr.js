import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();

async function test() {
  const conn = await mysql.createConnection({ host: process.env.SR_HOST || '127.0.0.1', port: 9030, user: 'root', database: 'togu_rag' });
  const [rows] = await conn.query("SELECT LOWER('Прикладная') AS lo, LOWER('ПРИКЛАДНАЯ') AS lo2");
  console.log(rows[0]);
  process.exit(0);
}
test();
