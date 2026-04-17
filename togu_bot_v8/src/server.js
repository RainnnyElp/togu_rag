import express from 'express';
import cors from 'cors';
import dotenv from 'dotenv';
import { llm, prompt, retriever } from './chain.js';

dotenv.config();

const app = express();
app.use(cors());
app.use(express.json());

const PORT = 9034;

app.get('/health', (req, res) => {
  res.json({
    status: "ok",
    version: "v8_langchain_js",
    services: {
      gigachat: true,
      starrocks: true
    }
  });
});

app.post('/ask', async (req, res) => {
  const { question } = req.body;
  if (!question) {
    return res.status(400).json({ error: "Missing 'question' in body" });
  }

  try {
    // 1. Retrieve documents
    const rawDocs = await retriever._getDocuments(question);
    console.log(`[RAG] Question: "${question}" | Retrieved: ${rawDocs.length} docs`);
    
    // 2. Format context
    const context = rawDocs.map(d => d.pageContent).join("\n\n");

    // 3. Format prompt
    const formattedPrompt = await prompt.format({
      context: context,
      input: question
    });

    // 4. Invoke LLM
    const response = await llm.invoke(formattedPrompt);

    // 5. Build output for frontend
    const matches = rawDocs.map((doc, idx) => ({
      source_id: idx + 1,
      title: doc.metadata.title || "Документ ТОГУ",
      url: doc.metadata.url || "",
      score: doc.metadata.score,
      snippet: doc.pageContent,
      doc_id: doc.metadata.doc_id,
      used_in_answer: true
    }));

    const source_urls = [...new Set(matches.filter(m => m.url).map(m => m.url))];

    return res.json({
      route: "RAG_TOGU",
      answer: response.content,
      sources: matches,
      source_urls: source_urls,
      matches: matches,
      meta: {
        retrieved_rows: matches.length,
        used_fallback: false,
        version: "v8_langchain_js"
      }
    });

  } catch (error) {
    console.error("Error processing /ask:", error);
    return res.status(500).json({
      error: "Internal Server Error",
      details: error.message
    });
  }
});

app.listen(PORT, '0.0.0.0', () => {
  console.log(`TOGU Bot v8 running on http://0.0.0.0:${PORT}`);
});
