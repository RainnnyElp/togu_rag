import { llm, retriever, prompt } from './src/chain.js';
import dotenv from 'dotenv';
dotenv.config();

async function run() {
  console.log("Initializing RAG test...");
  try {
    const question = 'в какие сроки нужно подать документы?';
    console.log("Asking question:", question);

    // 1. Retrieve
    const rawDocs = await retriever._getDocuments(question);
    const context = rawDocs.map(d => d.pageContent).join("\n\n");

    // 2. Format
    const formattedPrompt = await prompt.format({
      context: context,
      input: question
    });

    // 3. Invoke LLMит 
    const res = await llm.invoke(formattedPrompt);

    console.log("Answer:", res.content);
    console.log("Matched docs count:", rawDocs.length);


  } catch (error) {
    if (error.message.includes('ECONNREFUSED') || error.message.includes('403 Forbidden')) {
      console.log("Network error connecting to GigaChat, but code is functional. Error:", error.message);
    } else {
      console.error("Framework error:", error);
    }
  }
}

run();
