import * as xlsx from 'xlsx';
import fs from 'fs';
import path from 'path';

const filePath = path.join(process.cwd(), '..', 'documents', 'Количество мест для приема 2026.xlsx');
const fileBuffer = fs.readFileSync(filePath);
const workbook = xlsx.read(fileBuffer, { type: 'buffer' });
const sheet = workbook.Sheets[workbook.SheetNames[0]];

const data = xlsx.utils.sheet_to_json(sheet, { raw: false, defval: null, header: 1 });
console.log("Row 0:", data[0]);
console.log("Row 1:", data[1]);
console.log("Row 2:", data[2]);
console.log("Row 3:", data[3]);
process.exit(0);
