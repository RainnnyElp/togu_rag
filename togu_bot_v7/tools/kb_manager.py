import argparse
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

# Add project root to sys.path so we can import from app
import sys
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.rag_service import sr_conn, get_embedding
from docx import Document

FILENAME_TOPIC_MAP = {
    "приёмная_комиссия": "contacts",
    "приемная_комиссия": "contacts",
    "контакты":          "contacts",
    "общежитие":         "dormitory",
    "стоимость":         "fees",
    "документы":         "admission_docs",
    "направления":       "programs",
    "программы":         "programs",
    "сроки":             "admission_deadlines",
    "расписание":        "schedule",
    "о_университете":    "about",
    "льготы":            "benefits",
}

def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def detect_topic(filename: str) -> str:
    basename = Path(filename).stem.lower().replace(" ", "_")
    for key, topic in FILENAME_TOPIC_MAP.items():
        if key in basename:
            return topic
    return "general"

def read_docx_paragraphs(filepath: str) -> list[str]:
    doc = Document(filepath)
    paragraphs = []
    # Combine lines until we hit a heading or empty line to form larger chunks (or just take each non-empty p)
    # The prompt says: Чанковать по параграфам/разделам (заголовок = граница чанка)
    curr_chunk = []
    for p in doc.paragraphs:
        text = clean_text(p.text)
        if not text:
            continue
        # We can use p.style.name to check if it's a heading
        is_heading = 'Heading' in p.style.name
        if is_heading and curr_chunk:
            paragraphs.append("\n".join(curr_chunk))
            curr_chunk = [text]
        else:
            curr_chunk.append(text)
            # If the current chunk is getting too big, split it
            if len("\n".join(curr_chunk)) > 1500:
                paragraphs.append("\n".join(curr_chunk))
                curr_chunk = []
    if curr_chunk:
        paragraphs.append("\n".join(curr_chunk))
    return paragraphs

def read_xlsx_chunks(filepath: str) -> list[str]:
    import pandas as pd
    chunks = []
    xls = pd.ExcelFile(filepath)
    for sheet_name in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet_name)
        # Convert each row to a textual statement with its headers
        # E.g. "Таблица: [sheet_name]. Код специальности: 09.03.01. Направление: Информатика. Бюджетные места: 20"
        for _, row in df.iterrows():
            row_items = []
            for col in df.columns:
                val = row[col]
                if pd.notna(val):
                    row_items.append(f"{col}: {val}")
            
            if row_items:
                chunk_text = f"Таблица: {sheet_name}. " + ". ".join(row_items)
                chunks.append(chunk_text)
    return chunks


def _mark_doc_deprecated(db_conn, doc_id: str):
    with db_conn.cursor() as cur:
        cur.execute("UPDATE togu_document SET status='deprecated', updated_at=NOW() WHERE doc_id=%s", (doc_id,))

def _delete_doc(db_conn, doc_id: str):
    with db_conn.cursor() as cur:
        cur.execute("DELETE FROM togu_chunk WHERE doc_id=%s", (doc_id,))
        cur.execute("DELETE FROM togu_document WHERE doc_id=%s", (doc_id,))

def doc_version_exists(db_conn, filename: str, content_hash: str) -> str | None:
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT doc_id FROM togu_document WHERE source_url=%s AND content_hash=%s LIMIT 1",
            (filename, content_hash)
        )
        row = cur.fetchone()
        return row[0] if row else None

def get_active_doc(db_conn, filename: str) -> str | None:
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT doc_id FROM togu_document WHERE source_url=%s AND status='active' LIMIT 1",
            (filename,)
        )
        row = cur.fetchone()
        return row[0] if row else None

def add_document(filepath: str, topic: str | None = None, update: bool = False):
    path = Path(filepath)
    if not path.is_file():
        print(f"Error: {filepath} not found.")
        return

    filename = path.name
    if topic is None:
        topic = detect_topic(filename)

    if filepath.lower().endswith('.xlsx'):
        paragraphs = read_xlsx_chunks(str(path))
        source_type = "xlsx"
    elif filepath.lower().endswith('.docx'):
        paragraphs = read_docx_paragraphs(str(path))
        source_type = "docx"
    else:
        print(f"Unsupported file format: {filepath}")
        return

    full_text = "\n\n".join(paragraphs)
    content_hash = sha256(full_text)
    
    conn = sr_conn()
    try:
        active_id = get_active_doc(conn, filename)
        if update and active_id:
            # Check if hash matches
            existing_doc_id = doc_version_exists(conn, filename, content_hash)
            if existing_doc_id == active_id:
                print(f"Document {filename} is already up to date.")
                return
            elif existing_doc_id:
                # Same content was uploaded before but might not be active
                # In this system, easier to just delete old active and insert again or update status
                pass
            
            _mark_doc_deprecated(conn, active_id)

        now = datetime.utcnow()
        doc_id = sha256(f"{filename}|{content_hash}")[:40]
        
        # Insert document
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO togu_document (
                    doc_id, title, source_type, source_url, source_owner, fetched_at,
                    version_label, content_hash, topic_tags, status, review_state, created_at, updated_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                doc_id, path.stem, source_type, filename, "KB Manager", now,
                f"{source_type}-{now.strftime('%Y%m%d%H%M%S')}", content_hash, topic, "active", "reviewed", now, now
            ))

        # Insert chunks
        for i, chunk_text in enumerate(paragraphs):
            if not chunk_text.strip():
                continue
            chunk_hash = sha256(f"{doc_id}\n{i}\n{chunk_text}")
            emb = get_embedding(chunk_text)
            emb_str = "[" + ",".join(f"{float(x)}" for x in emb) + "]"
            
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO togu_chunk (
                        doc_id, url, title, source_type, chunk_hash, content, embedding
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (
                    doc_id, filename, f"{path.stem} | Раздел {i+1}", "docx", chunk_hash, chunk_text, emb_str
                ))
        
        print(f"[{'UPDATED' if update else 'ADDED'}] {filename} -> doc_id={doc_id}, chunks={len(paragraphs)}")

    finally:
        conn.close()
    
    build_scripts()

def list_documents():
    conn = sr_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT doc_id, title, source_url, topic_tags, status FROM togu_document WHERE status='active'")
            rows = cur.fetchall()
            print(f"{'DOC_ID':<42} | {'TITLE':<30} | {'TOPIC':<15} | {'URL':<20}")
            print("-" * 115)
            for row in rows:
                print(f"{row[0]:<42} | {row[1]:<30} | {row[3] if row[3] else 'none':<15} | {row[2]:<20}")
    finally:
        conn.close()

def show_document(doc_id: str):
    conn = sr_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT chunk_hash, content FROM togu_chunk WHERE doc_id=%s", (doc_id,))
            rows = cur.fetchall()
            print(f"Chunks for DOC_ID: {doc_id}")
            for i, row in enumerate(rows):
                print(f"\n--- Chunk {i+1} [{row[0][:8]}...] ---")
                print(row[1])
    finally:
        conn.close()

def delete_document(doc_id: str):
    conn = sr_conn()
    try:
        _delete_doc(conn, doc_id)
        print(f"Deleted doc_id: {doc_id}")
    finally:
        conn.close()
    build_scripts()

def build_scripts():
    conn = sr_conn()
    try:
        # Extract script_facts.json from KB
        facts = {"contacts": [], "dorm_faq": []}
        
        # We find chunks for contacts and dorm manually
        with conn.cursor() as cur:
            cur.execute("""
                SELECT c.content, d.source_url, d.topic_tags 
                FROM togu_chunk c 
                JOIN togu_document d ON c.doc_id = d.doc_id 
                WHERE d.status='active' AND d.topic_tags IN ('contacts', 'dormitory')
            """)
            rows = cur.fetchall()
            
            for content, source_url, topic in rows:
                if topic == 'contacts':
                    # Heuristic parsing for contacts
                    # we extract lines that might have phone numbers
                    lines = content.split('\n')
                    for line in lines:
                        if re.search(r'\d{2}-\d{2}-\d{2}|\(\d{3,4}\)|\+7|8[ \-]\d{3}', line):
                            facts["contacts"].append({
                                "unit": line.split(":")[0][:50] if ":" in line else line[:50],
                                "role": "Подразделение",
                                "phone": line, # put full line to phone to simplify
                                "email": "",
                                "hours": "",
                                "address": "",
                                "source_url": source_url,
                                "status": "active"
                            })
                elif topic == 'dormitory':
                    # Heuristic parsing for dormitory
                    facts["dorm_faq"].append({
                        "question": "Информация об общежитии",
                        "answer": content[:200] + "...",
                        "source_url": source_url,
                        "status": "active"
                    })
        
        script_facts_path = PROJECT_ROOT / "build" / "script_facts.json"
        
        script_facts_path.parent.mkdir(parents=True, exist_ok=True)
        with open(script_facts_path, "w", encoding="utf-8") as f:
            json.dump(facts, f, ensure_ascii=False, indent=2)
        print(f"Rebuilt script_facts.json with {len(facts['contacts'])} contacts and {len(facts['dorm_faq'])} dorm FAQs.")
    finally:
        conn.close()

def print_stats():
    conn = sr_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM togu_document WHERE status='active'")
            doc_cnt = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM togu_chunk")
            chunk_cnt = cur.fetchone()[0]
            print("=== Knowledge Base Stats ===")
            print(f"Active Documents: {doc_cnt}")
            print(f"Total Chunks: {chunk_cnt}")
    finally:
        conn.close()

def main():
    parser = argparse.ArgumentParser(description="KB Manager CLI")
    subparsers = parser.add_subparsers(dest="command")

    add_parser = subparsers.add_parser("add", help="Add a document")
    add_parser.add_argument("filepath", type=str)
    add_parser.add_argument("--topic", type=str, default=None)

    add_dir_parser = subparsers.add_parser("add-dir", help="Add all DOCX files from a directory")
    add_dir_parser.add_argument("dirpath", type=str)

    subparsers.add_parser("list", help="List all active documents")

    show_parser = subparsers.add_parser("show", help="Show document content")
    show_parser.add_argument("doc_id", type=str)

    delete_parser = subparsers.add_parser("delete", help="Delete a document")
    delete_parser.add_argument("doc_id", type=str)

    update_parser = subparsers.add_parser("update", help="Update a document")
    update_parser.add_argument("filepath", type=str)

    subparsers.add_parser("build-scripts", help="Rebuild script_facts.json from KB")

    subparsers.add_parser("stats", help="Show database statistics")

    args = parser.parse_args()

    if args.command == "add":
        add_document(args.filepath, args.topic, update=False)
    elif args.command == "add-dir":
        d = Path(args.dirpath)
        if d.is_dir():
            for f in sorted(d.glob("*.docx")):
                add_document(str(f), update=False)
        else:
            print(f"Directory not found: {args.dirpath}")
    elif args.command == "list":
        list_documents()
    elif args.command == "show":
        show_document(args.doc_id)
    elif args.command == "delete":
        delete_document(args.doc_id)
    elif args.command == "update":
        add_document(args.filepath, update=True)
    elif args.command == "build-scripts":
        build_scripts()
    elif args.command == "stats":
        print_stats()
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
