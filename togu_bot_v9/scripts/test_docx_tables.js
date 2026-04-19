import mammoth from 'mammoth';
import path from 'path';
import fs from 'fs';

const docsDir = path.join(process.cwd(), '..', 'documents');
const files = fs.readdirSync(docsDir).filter(f => f.endsWith('.docx'));

for (const file of files.slice(0, 3)) {
  console.log(`\n=== ${file} ===`);
  
  // Method 1: extractRawText (current)
  const raw = await mammoth.extractRawText({ path: path.join(docsDir, file) });
  const rawLines = raw.value.split('\n').filter(l => l.trim());
  console.log(`  extractRawText: ${rawLines.length} lines, ${raw.value.length} chars`);
  console.log(`  First 200 chars: ${raw.value.substring(0, 200).replace(/\n/g, '|')}`);
  
  // Method 2: convertToHtml (preserves tables)
  const html = await mammoth.convertToHtml({ path: path.join(docsDir, file) });
  const tableCount = (html.value.match(/<table/g) || []).length;
  console.log(`  convertToHtml: ${html.value.length} chars, ${tableCount} tables found`);
  
  if (tableCount > 0) {
    // Show first table snippet
    const tableStart = html.value.indexOf('<table');
    const tableSnippet = html.value.substring(tableStart, tableStart + 500);
    console.log(`  First table HTML: ${tableSnippet.substring(0, 300)}...`);
  }
}

process.exit(0);
