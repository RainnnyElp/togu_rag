import json, pathlib
from docx import Document

files = ["Приёмная комиссия.docx", "Подача документов.docx"]
result = {}
for f in files:
    path = pathlib.Path(f).resolve()
    doc = Document(str(path))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    result[f] = paragraphs[:20]  # first 20 paragraphs
print(json.dumps(result, ensure_ascii=False, indent=2))
