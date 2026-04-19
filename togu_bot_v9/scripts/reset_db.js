import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();
async function test() {
  const conn = await mysql.createConnection({ host: process.env.SR_HOST || '127.0.0.1', port: 9030, user: 'root', database: 'togu_rag' });
  await conn.query("TRUNCATE TABLE togu_chunk");
  await conn.query("TRUNCATE TABLE togu_document");
  console.log("Database cleared.");
  process.exit(0);
}
test();
