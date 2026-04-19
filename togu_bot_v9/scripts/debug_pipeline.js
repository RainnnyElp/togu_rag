import { llm, retriever, systemTemplate, HumanMessage, SystemMessage } from '../src/chain.js';
import dotenv from 'dotenv';
dotenv.config();

async function debugPipeline() {
  const query = "сколько мест на Прикладная математика и информатика?";
  
  console.log("=== STEP 1: RETRIEVER ===");
  const rawDocs = await retriever._getDocuments(query);
  console.log(`Found ${rawDocs.length} docs`);
  for (const [i, d] of rawDocs.entries()) {
    console.log(`  Doc ${i+1} (score: ${d.metadata.score}): ${d.pageContent.substring(0, 120).replace(/\n/g, '|')}...`);
  }

  console.log("\n=== STEP 2: CONTEXT BUILDING ===");
  const context = rawDocs.map(d => d.pageContent).join("\n\n");
  console.log(`Context length: ${context.length} chars`);
  console.log(`Context preview (first 500 chars):\n${context.substring(0, 500)}`);

  // Check for escaped newlines bug
  const contextBugged = rawDocs.map(d => d.pageContent).join("\\n\\n");
  console.log(`\nBugged context length: ${contextBugged.length} chars`);
  console.log(`Contains literal backslash-n: ${contextBugged.includes('\\n')}`);
  console.log(`Normal context contains literal backslash-n: ${context.includes('\\n')}`);
  
  console.log("\n=== STEP 3: SYSTEM MESSAGE ===");
  const sysMsgText = systemTemplate.replace('{context}', context);
  console.log(`System message length: ${sysMsgText.length} chars`);
  console.log(`System message contains context: ${sysMsgText.includes(context.substring(0, 50))}`);

  console.log("\n=== STEP 4: LLM CALL ===");
  const messages = [
    new SystemMessage(sysMsgText),
    new HumanMessage(query)
  ];
  
  try {
    const response = await llm.invoke(messages);
    console.log(`LLM response: ${response.content}`);
  } catch (err) {
    console.error(`LLM ERROR: ${err.message}`);
    console.error(`Full error:`, err);
  }
  
  process.exit(0);
}

debugPipeline();
