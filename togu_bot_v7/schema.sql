ADMIN SET FRONTEND CONFIG ("enable_experimental_vector" = "true");

CREATE DATABASE IF NOT EXISTS togu_rag;
USE togu_rag;

-- Новый слой документов/версий. Поддерживает active/deprecated и review_state.
CREATE TABLE IF NOT EXISTS togu_document (
    doc_id VARCHAR(64) NOT NULL,
    title VARCHAR(512) NULL,
    source_type VARCHAR(32) NOT NULL,
    source_url VARCHAR(2048) NULL,
    source_owner VARCHAR(128) NULL,
    fetched_at DATETIME NULL,
    published_at DATETIME NULL,
    effective_from DATETIME NULL,
    effective_to DATETIME NULL,
    version_label VARCHAR(128) NULL,
    content_hash VARCHAR(64) NOT NULL,
    audience VARCHAR(64) NULL,
    topic_tags VARCHAR(512) NULL,
    org_units VARCHAR(512) NULL,
    language VARCHAR(16) NULL,
    status VARCHAR(32) NOT NULL,
    review_state VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
) ENGINE=OLAP
PRIMARY KEY(doc_id)
DISTRIBUTED BY HASH(doc_id) BUCKETS 4
PROPERTIES ("replication_num" = "1");

-- ВАЖНО: dim должен соответствовать embedding-модели.
CREATE TABLE IF NOT EXISTS togu_chunk (
    chunk_id BIGINT AUTO_INCREMENT,
    doc_id VARCHAR(64) NOT NULL,
    url VARCHAR(2048) NULL,
    title VARCHAR(512) NULL,
    source_type VARCHAR(32) NOT NULL,
    section_path VARCHAR(512) NULL,
    page_start INT NULL,
    page_end INT NULL,
    char_start INT NULL,
    char_end INT NULL,
    chunk_hash VARCHAR(64) NOT NULL,
    content TEXT NOT NULL,
    embedding ARRAY<FLOAT> NOT NULL,

    INDEX vec_idx (embedding) USING VECTOR (
        "index_type" = "hnsw",
        "dim" = "768",
        "metric_type" = "cosine_similarity",
        "M" = "16",
        "efconstruction" = "40"
    )
) ENGINE=OLAP
PRIMARY KEY(chunk_id)
DISTRIBUTED BY HASH(chunk_id) BUCKETS 4
PROPERTIES ("replication_num" = "1");

CREATE TABLE IF NOT EXISTS togu_rag_log (
    id BIGINT AUTO_INCREMENT,
    user_id VARCHAR(64),
    route VARCHAR(32) NOT NULL,
    question TEXT NOT NULL,
    retrieved_urls TEXT,
    retrieved_doc_ids TEXT,
    retrieved_content TEXT,
    generated_answer TEXT,
    meta_json TEXT,
    ts DATETIME NOT NULL
) ENGINE=OLAP
PRIMARY KEY(id)
DISTRIBUTED BY HASH(id) BUCKETS 1
PROPERTIES ("replication_num" = "1");

-- Legacy-таблица оставлена для быстрой обратной совместимости.
CREATE TABLE IF NOT EXISTS togu_knowledge (
    id BIGINT AUTO_INCREMENT,
    url VARCHAR(2048) NOT NULL,
    title VARCHAR(512) NULL,
    source_type VARCHAR(32) NOT NULL,
    chunk_hash VARCHAR(64) NOT NULL,
    content TEXT NOT NULL,
    embedding ARRAY<FLOAT> NOT NULL,

    INDEX vec_idx_legacy (embedding) USING VECTOR (
        "index_type" = "hnsw",
        "dim" = "768",
        "metric_type" = "cosine_similarity",
        "M" = "16",
        "efconstruction" = "40"
    )
) ENGINE=OLAP
PRIMARY KEY(id)
DISTRIBUTED BY HASH(id) BUCKETS 4
PROPERTIES ("replication_num" = "1");
