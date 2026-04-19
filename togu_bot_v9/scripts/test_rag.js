import { StarRocksRetriever } from '../src/retriever.js';
async function test() {
  const query = "сколько мест на Прикладная математика и информатика?";
  const r = new StarRocksRetriever({ topK: 5 });
  const docs = await r._getDocuments(query);
  console.log("Raw docs found:", docs.length);
  docs.forEach((d, i) => {
    console.log(`\n--- Doc ${i + 1} (Score: ${d.metadata.score}) [${d.metadata.title}] ---`);
    console.log(d.pageContent.substring(0, 300) + '...');
  });
  process.exit(0);
}
test();
