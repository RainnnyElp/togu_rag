import { BaseRetriever } from '@langchain/core/retrievers';
import { Document } from '@langchain/core/documents';
import { OllamaEmbeddings } from '@langchain/ollama';
import mysql from 'mysql2/promise';
import dotenv from 'dotenv';
dotenv.config();

export class StarRocksRetriever extends BaseRetriever {
  lc_namespace = ["langchain_community", "retrievers", "starrocks"];

  constructor(fields) {
    super(fields);
    this.topK = parseInt(process.env.TOPK || fields?.topK || '5', 10);
    this.embeddings = new OllamaEmbeddings({
      model: process.env.EMBED_MODEL || 'nomic-embed-text',
      baseUrl: process.env.OLLAMA_BASE || 'http://localhost:11434'
    });
  }

  async _getDocuments(query) {
    // 1. Get embedding for query
    let embedding;
    try {
      embedding = await this.embeddings.embedQuery(query);
    } catch (e) {
      console.error("Error generating embeddings with model:", process.env.EMBED_MODEL, e.message);
      return [];
    }

    // format vector for StarRocks: [0.1, 0.2, ...]
    const vectorStr = `[${embedding.join(',')}]`;

    // Extract keywords for lexical boosting (words longer than 4 chars)
    const keywords = query.replace(/[^\wа-яА-ЯёЁ\s]/gi, '').split(/\s+/).filter(w => w.length > 4);
    const likeConditions = keywords.map(w => `(c.content LIKE '%${w}%')`).join(' + ');
    const boost = likeConditions ? `+ ((${likeConditions}) * 0.05)` : '';

    console.log(`[Retriever] Query: "${query}" | Keywords for boost: [${keywords.join(', ')}] | Boost SQL: ${boost}`);

    // 2. Query StarRocks
    let conn;
    try {
      conn = await mysql.createConnection({
        host: process.env.SR_HOST || '127.0.0.1',
        port: parseInt(process.env.SR_PORT || '9030', 10),
        user: process.env.SR_USER || 'root',
        password: process.env.SR_PASS || '',
        database: process.env.SR_DB || 'togu_rag'
      });

      const sql = `
        SELECT /*+ SET_VAR(ann_params='{efsearch=64}') */
          c.doc_id,
          COALESCE(c.url, d.source_url, '') AS url,
          COALESCE(c.title, d.title, '') AS title,
          c.content,
          c.source_type,
          (approx_cosine_similarity(c.embedding, ${vectorStr}) ${boost}) AS score
        FROM togu_chunk c
        LEFT JOIN togu_document d ON d.doc_id = c.doc_id
        WHERE (d.status = 'active' OR d.status IS NULL)
          AND (d.review_state IN ('reviewed', 'approved') OR d.review_state IS NULL)
        ORDER BY score DESC
        LIMIT ${this.topK}
      `;

      const [rows] = await conn.query(sql);

      const docs = rows.map(r => new Document({
        pageContent: r.content,
        metadata: {
          title: r.title,
          url: r.url,
          score: r.score,
          doc_id: r.doc_id
        }
      }));

      console.log(`[Retriever] Found ${docs.length} docs, top score: ${docs[0]?.metadata?.score?.toFixed(4) || 'N/A'}`);
      return docs;
    } catch (e) {
      console.error("StarRocks Query Error:", e);
      return [];
    } finally {
      if (conn) await conn.end();
    }
  }
}
