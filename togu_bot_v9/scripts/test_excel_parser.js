import * as xlsx from 'xlsx';
import fs from 'fs';
import path from 'path';

function extractXlsxBetter(filePath) {
  const chunks = [];
  const fileBuffer = fs.readFileSync(filePath);
  const workbook = xlsx.read(fileBuffer, { type: 'buffer' });
  
  for (const sheetName of workbook.SheetNames) {
    const sheet = workbook.Sheets[sheetName];
    const data = xlsx.utils.sheet_to_json(sheet, { raw: false, defval: null, header: 1 });
    
    // Find where data starts and build composite headers
    let dataStartIdx = 0;
    const headers = [];
    
    // First, scan down to find the first row that actually has "Код" or similar, usually row 0, but could be nested.
    // In our file, rows 0,1,2 are headers. Data starts at row 4.
    for (let i = 0; i < Math.min(5, data.length); i++) {
        // if row starts with numbers like 09.03.01, it's data
        if (data[i] && data[i][0] && typeof data[i][0] === 'string' && data[i][0].match(/^\d{2}\.\d{2}\.\d{2}|^\d\/\d\/\d{2}/)) {
            dataStartIdx = i;
            break;
        }
    }
    
    if (dataStartIdx === 0) dataStartIdx = 1; // Fallback
    
    // Build composite headers by looking upwards
    for (let c = 0; c < 20; c++) {
        let hParts = [];
        for (let r = 0; r < dataStartIdx; r++) {
            if (data[r] && data[r][c]) {
                hParts.push(String(data[r][c]).trim());
            } else if (r === 0 && c > 0) {
               // propagate merged cell header from left
               let leftC = c;
               while (leftC >= 0 && (!data[r] || !data[r][leftC])) leftC--;
               if (leftC >= 0 && data[r] && data[r][leftC]) hParts.push(String(data[r][leftC]).trim());
            } else if (r === 1 && c > 0) {
               // propagate merged cell header from left
               let leftC = c;
               while (leftC >= 0 && (!data[r] || !data[r][leftC])) leftC--;
               if (leftC >= 0 && data[r] && data[r][leftC]) hParts.push(String(data[r][leftC]).trim());
            }
        }
        // Deduplicate
        headers[c] = [...new Set(hParts)].join(' -> ');
    }
    
    // Process data rows
    for (let r = dataStartIdx; r < data.length; r++) {
        const row = data[r];
        if (!row || !row[0]) continue;
        
        const rowItems = [];
        for (let c = 0; c < row.length; c++) {
            if (row[c] !== null && row[c] !== undefined && row[c] !== '') {
                rowItems.push(`${headers[c] || 'Col'+c}: ${String(row[c]).trim()}`);
            }
        }
        if (rowItems.length > 0) {
            chunks.push(`Таблица: ${sheetName}. ` + rowItems.join('. '));
        }
    }
  }
  return chunks;
}

const filePath = path.join(process.cwd(), '..', 'documents', 'Количество мест для приема 2026.xlsx');
const res = extractXlsxBetter(filePath);
console.log(res[0]);
console.log(res[1]);
process.exit(0);
