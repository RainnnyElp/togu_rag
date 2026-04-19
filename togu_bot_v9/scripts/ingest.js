import fs from 'fs';
import path from 'path';
import crypto from 'crypto';
import mammoth from 'mammoth';
import * as xlsx from 'xlsx';
import mysql from 'mysql2/promise';
import { OllamaEmbeddings } from '@langchain/ollama';
import dotenv from 'dotenv';
dotenv.config();

const docsDir = path.join(process.cwd(), '..', 'documents');
const embeddings = new OllamaEmbeddings({
  model: process.env.EMBED_MODEL || 'nomic-embed-text',
  baseUrl: process.env.OLLAMA_BASE || 'http://localhost:11434'
});

function sha256(text) {
  return crypto.createHash('sha256').update(text).digest('hex');
}

function cleanText(text) {
  return text.replace(/\s+/g, ' ').trim();
}

async function extractDocx(filePath) {
  const result = await mammoth.convertToHtml({ path: filePath });
  const html = result.value;
  const chunks = [];

  // Split HTML into table vs non-table segments
  const parts = html.split(/(<table[\s\S]*?<\/table>)/gi);

  for (const part of parts) {
    if (part.startsWith('<table')) {
      // Parse table: extract headers, then each row as a structured chunk
      const headerMatch = part.match(/<tr>([\s\S]*?)<\/tr>/i);
      const allRows = [...part.matchAll(/<tr>([\s\S]*?)<\/tr>/gi)];

      // Extract header cell texts
      const headers = [];
      if (headerMatch) {
        const headerCells = [...headerMatch[1].matchAll(/<t[hd][^>]*>([\s\S]*?)<\/t[hd]>/gi)];
        for (const cell of headerCells) {
          headers.push(stripHtml(cell[1]));
        }
      }

      // Process data rows (skip first = header)
      for (let ri = 1; ri < allRows.length; ri++) {
        const cells = [...allRows[ri][1].matchAll(/<t[hd][^>]*>([\s\S]*?)<\/t[hd]>/gi)];
        const values = cells.map(c => stripHtml(c[1]));

        // Build key: value pairs
        const rowItems = [];
        for (let ci = 0; ci < values.length; ci++) {
          const key = headers[ci] || `Колонка ${ci + 1}`;
          const val = values[ci];
          if (val && val.trim()) {
            rowItems.push(`${key}: ${val.trim()}`);
          }
        }
        if (rowItems.length > 0) {
          chunks.push(rowItems.join('. '));
        }
      }
    } else {
      // Non-table HTML: strip tags, split into paragraph blocks
      const text = stripHtml(part);
      const textBlocks = text.split(/\n\s*\n/).map(t => cleanText(t)).filter(t => t.length > 50);

      let currentChunk = '';
      for (const block of textBlocks) {
        if ((currentChunk.length + block.length) > 1500) {
          chunks.push(currentChunk);
          currentChunk = block;
        } else {
          currentChunk += (currentChunk ? '\n' : '') + block;
        }
      }
      if (currentChunk && currentChunk.length > 30) chunks.push(currentChunk);
    }
  }

  return chunks;
}

function stripHtml(html) {
  return html
    .replace(/<br\s*\/?>/gi, ' ')
    .replace(/<[^>]+>/g, '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&nbsp;/g, ' ')
    .replace(/&quot;/g, '"')
    .replace(/\s+/g, ' ')
    .trim();
}

function extractXlsx(filePath) {
  const chunks = [];
  const fileBuffer = fs.readFileSync(filePath);
  const workbook = xlsx.read(fileBuffer, { type: 'buffer' });

  for (const sheetName of workbook.SheetNames) {
    const sheet = workbook.Sheets[sheetName];
    const data = xlsx.utils.sheet_to_json(sheet, { raw: false, defval: null });

    for (const row of Object.values(data)) {
      const rowItems = [];
      for (const [key, value] of Object.entries(row)) {
        if (value !== null && value !== undefined && value !== '') {
          rowItems.push(`${key}: ${value}`);
        }
      }
      if (rowItems.length > 0) {
        chunks.push(`Таблица: ${sheetName}. ` + rowItems.join('. '));
      }
    }
  }
  return chunks;
}

const TOPIC_MAP = {
  "прием": "admission",
  "срок": "admission_deadlines",
  "места": "programs",
  "общежитие": "dormitory",
  "баллы": "programs",
  "документы": "admission_docs"
};

function detectTopic(filename) {
  const lower = filename.toLowerCase();
  for (const [key, val] of Object.entries(TOPIC_MAP)) {
    if (lower.includes(key)) return val;
  }
  return "general";
}

async function processFile(conn, filePath) {
  const filename = path.basename(filePath);
  const ext = path.extname(filename).toLowerCase();
  let chunks = [];
  let source_type = '';

  console.log(`Processing: ${filename}`);

  if (ext === '.docx') {
    chunks = await extractDocx(filePath);
    source_type = 'docx';
  } else if (ext === '.xlsx') {
    chunks = extractXlsx(filePath);
    source_type = 'xlsx';
  } else {
    console.log(`Skipping unsupported file: ${filename}`);
    return;
  }

  if (chunks.length === 0) {
    console.log(`No content found in ${filename}`);
    return;
  }

  const fullText = chunks.join('\n\n');
  const contentHash = sha256(fullText);
  const topic = detectTopic(filename);

  // Create document entry
  const docId = sha256(`${filename}|${contentHash}`).substring(0, 40);
  const now = new Date();

  // Try to clear ancient active docs (For simplicity based on url)
  await conn.query("UPDATE togu_document SET status='deprecated' WHERE source_url=?", [filename]);

  await conn.query(`
    INSERT INTO togu_document (
        doc_id, title, source_type, source_url, source_owner, fetched_at,
        version_label, content_hash, topic_tags, status, review_state, created_at, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `, [
    docId, filename.replace(ext, ''), source_type, filename, "v9 Ingester", now,
    `${source_type}-${now.getTime()}`, contentHash, topic, "active", "reviewed", now, now
  ]);

  console.log(`  -> Depositing ${chunks.length} chunks`);

  for (let i = 0; i < chunks.length; i++) {
    // Truncate oversized chunks to avoid exceeding Ollama context length
    let chunkText = chunks[i];
    if (chunkText.length > 2000) {
      chunkText = chunkText.substring(0, 2000);
    }
    if (chunkText.length < 10) continue; // Skip trivially short chunks

    const chunkHash = sha256(`${docId}\n${i}\n${chunkText}`);

    // Get embedding with error handling
    let embedArray;
    try {
      embedArray = await embeddings.embedQuery(chunkText);
    } catch (embErr) {
      console.warn(`  [WARN] Skipping chunk ${i + 1} (${chunkText.length} chars): ${embErr.message}`);
      continue;
    }
    const vectorStr = `[${embedArray.join(',')}]`;

    await conn.query(`
      INSERT INTO togu_chunk (
          doc_id, url, title, source_type, chunk_hash, content, embedding
      ) VALUES (?, ?, ?, ?, ?, ?, ${vectorStr})
    `, [
      docId, filename, `${filename.replace(ext, '')} | Раздел ${i + 1}`, source_type, chunkHash, chunkText
    ]);
  }

  console.log(`  -> Completed ${filename}`);
}

async function run() {
  let conn;
  try {
    conn = await mysql.createConnection({
      host: process.env.SR_HOST || '127.0.0.1',
      port: parseInt(process.env.SR_PORT || '9030', 10),
      user: process.env.SR_USER || 'root',
      password: process.env.SR_PASS || '',
      database: process.env.SR_DB || 'togu_rag'
    });

    console.log("Connected to StarRocks.");

    const files = fs.readdirSync(docsDir);
    for (const file of files) {
      if (file.startsWith('~')) continue; // Skip temp files
      await processFile(conn, path.join(docsDir, file));
    }

    // Print active docs
    const [docs] = await conn.query("SELECT title, source_url FROM togu_document WHERE status='active'");
    console.log(`\nActive documents in KB: ${docs.length}`);
    for (const d of docs) {
      console.log(` - ${d.title}`);
    }

  } catch (e) {
    console.error("Fatal Error:", e);
  } finally {
    if (conn) await conn.end();
  }
}

run();
