import sqlite3
import json
import os
import time
import logging
from contextlib import contextmanager
from pathlib import Path

DB_PATH = str(Path(__file__).parent / 'pageindex.db')
UPLOADS_ROOT = str(Path(__file__).parent / 'uploads')

log = logging.getLogger('db')

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS folders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    parent_id  INTEGER REFERENCES folders(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS documents (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    folder_id         INTEGER REFERENCES folders(id) ON DELETE SET NULL,
    original_filename TEXT NOT NULL,
    stored_filename   TEXT NOT NULL,
    file_path         TEXT NOT NULL,
    file_size         INTEGER,
    page_count        INTEGER,
    status            TEXT NOT NULL DEFAULT 'pending',
    error_message     TEXT,
    uploaded_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    processed_at      TEXT
);

CREATE TABLE IF NOT EXISTS document_trees (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      INTEGER NOT NULL UNIQUE REFERENCES documents(id) ON DELETE CASCADE,
    tree_json   TEXT NOT NULL,
    node_count  INTEGER,
    depth       INTEGER,
    doc_name    TEXT,
    description TEXT,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS tree_nodes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id         INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    tree_id        INTEGER NOT NULL REFERENCES document_trees(id) ON DELETE CASCADE,
    node_id        TEXT,
    parent_node_id TEXT,
    title          TEXT,
    summary        TEXT,
    start_page     INTEGER,
    end_page       INTEGER,
    level          INTEGER DEFAULT 0,
    path           TEXT
);

CREATE INDEX IF NOT EXISTS idx_tree_nodes_doc ON tree_nodes(doc_id);

CREATE VIRTUAL TABLE IF NOT EXISTS search_fts USING fts5(
    title,
    summary,
    content='tree_nodes',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS tree_nodes_ai AFTER INSERT ON tree_nodes BEGIN
    INSERT INTO search_fts(rowid, title, summary)
    VALUES (new.id, new.title, new.summary);
END;

CREATE TRIGGER IF NOT EXISTS tree_nodes_ad AFTER DELETE ON tree_nodes BEGIN
    INSERT INTO search_fts(search_fts, rowid, title, summary)
    VALUES ('delete', old.id, old.title, old.summary);
END;

CREATE TRIGGER IF NOT EXISTS tree_nodes_au AFTER UPDATE ON tree_nodes BEGIN
    INSERT INTO search_fts(search_fts, rowid, title, summary)
    VALUES ('delete', old.id, old.title, old.summary);
    INSERT INTO search_fts(rowid, title, summary)
    VALUES (new.id, new.title, new.summary);
END;

CREATE TABLE IF NOT EXISTS query_history (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    query_text       TEXT NOT NULL,
    doc_ids_searched TEXT,
    result_node_ids  TEXT,
    session_id       TEXT,
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS node_access_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    node_db_id  INTEGER REFERENCES tree_nodes(id) ON DELETE CASCADE,
    doc_id      INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    query_id    INTEGER REFERENCES query_history(id) ON DELETE SET NULL,
    accessed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS document_pages (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id   INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    page_num INTEGER NOT NULL,
    text     TEXT    NOT NULL DEFAULT '',
    UNIQUE(doc_id, page_num)
);

CREATE INDEX IF NOT EXISTS idx_document_pages_doc ON document_pages(doc_id);

CREATE TABLE IF NOT EXISTS document_analysis (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id           INTEGER NOT NULL UNIQUE REFERENCES documents(id) ON DELETE CASCADE,
    facts_json       TEXT,
    citations_json   TEXT,
    issues_json      TEXT,
    prayers_json     TEXT,
    analysis_status  TEXT NOT NULL DEFAULT 'pending',
    analysed_at      TEXT
);

CREATE INDEX IF NOT EXISTS idx_document_analysis_doc ON document_analysis(doc_id);

CREATE TABLE IF NOT EXISTS annotations (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id       INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    anchor_page  INTEGER NOT NULL,
    anchor_title TEXT,
    anchor_path  TEXT,
    body         TEXT NOT NULL DEFAULT '',
    node_id      TEXT,
    is_orphan    INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_annotations_doc ON annotations(doc_id);

-- ============================================================
-- Generic Workspaces (Shell Layer)
-- ============================================================

CREATE TABLE IF NOT EXISTS workspaces (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    description TEXT,
    status      TEXT    NOT NULL DEFAULT 'active',
    meta_json   TEXT    NOT NULL DEFAULT '{}',
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS workspace_documents (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    doc_id       INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    role         TEXT    NOT NULL DEFAULT 'document',
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    UNIQUE(workspace_id, doc_id)
);

CREATE INDEX IF NOT EXISTS idx_workspace_docs_ws  ON workspace_documents(workspace_id);
CREATE INDEX IF NOT EXISTS idx_workspace_docs_doc ON workspace_documents(doc_id);

-- ============================================================
-- GROBID Annotations (4th panel - slide-in when content panel collapsed)
-- ============================================================

CREATE TABLE IF NOT EXISTS grobid_annotations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    type        TEXT NOT NULL,
    text        TEXT NOT NULL,
    page        INTEGER NOT NULL,
    x           REAL NOT NULL,
    y           REAL NOT NULL,
    w           REAL NOT NULL,
    h           REAL NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_grobid_annotations_doc ON grobid_annotations(doc_id);
CREATE INDEX IF NOT EXISTS idx_grobid_annotations_type ON grobid_annotations(type);

-- ============================================================
-- Resolution Plan Verification Platform (Phase 1)
-- ============================================================

CREATE TABLE IF NOT EXISTS rp_matters (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    corporate_debtor_name  TEXT    NOT NULL,
    cirp_ref               TEXT,
    ip_name                TEXT,
    liquidation_value      REAL,
    status                 TEXT    NOT NULL DEFAULT 'pending',
    model                  TEXT    NOT NULL DEFAULT 'ollama/qwen3-coder-next:cloud',
    notes                  TEXT,
    is_archived            INTEGER NOT NULL DEFAULT 0,
    created_at             TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at             TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS rp_plans (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    matter_id           INTEGER NOT NULL REFERENCES rp_matters(id) ON DELETE CASCADE,
    applicant_name      TEXT    NOT NULL,
    doc_id              INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    status              TEXT    NOT NULL DEFAULT 'pending',
    bid_amount          REAL,
    verification_score  REAL,
    notes               TEXT,
    created_at          TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at          TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_rp_plans_matter ON rp_plans(matter_id);

CREATE TABLE IF NOT EXISTS rp_matter_documents (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    matter_id  INTEGER NOT NULL REFERENCES rp_matters(id) ON DELETE CASCADE,
    doc_id     INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    doc_type   TEXT    NOT NULL DEFAULT 'information_memorandum',
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    UNIQUE(matter_id, doc_id)
);

CREATE INDEX IF NOT EXISTS idx_rp_matter_docs_matter ON rp_matter_documents(matter_id);

CREATE TABLE IF NOT EXISTS rp_creditor_claims (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    matter_id       INTEGER NOT NULL REFERENCES rp_matters(id) ON DELETE CASCADE,
    creditor_name   TEXT    NOT NULL,
    creditor_class  TEXT    NOT NULL DEFAULT 'financial',
    claim_amount    REAL    NOT NULL DEFAULT 0,
    admitted_amount REAL,
    is_secured      INTEGER NOT NULL DEFAULT 0,
    security_value  REAL,
    notes           TEXT,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_rp_creditor_claims_matter ON rp_creditor_claims(matter_id);

CREATE TABLE IF NOT EXISTS rp_verification_results (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id               INTEGER NOT NULL UNIQUE REFERENCES rp_plans(id) ON DELETE CASCADE,
    section_29a_report    TEXT,
    reg38_report          TEXT,
    section_30_2_report   TEXT,
    financial_assessment  TEXT,
    waterfall_json        TEXT,
    eligibility_score     REAL,
    compliance_score      REAL,
    financial_score       REAL,
    overall_score         REAL,
    recommendation        TEXT,
    is_eligible           INTEGER,
    updated_at            TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS rp_comparison_results (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    matter_id            INTEGER NOT NULL UNIQUE REFERENCES rp_matters(id) ON DELETE CASCADE,
    scoring_matrix_json  TEXT,
    best_plan_id         INTEGER REFERENCES rp_plans(id) ON DELETE SET NULL,
    comparison_report    TEXT,
    recommendation       TEXT,
    reasoning            TEXT,
    updated_at           TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

"""


# ---------------------------------------------------------------------------
# Schema migrations (add columns to existing tables without data loss)
# Each statement is attempted once; OperationalError means column already exists.
# ---------------------------------------------------------------------------

_MIGRATIONS = [
    # Note Builder Agent — source/type/severity columns on annotations
    "ALTER TABLE annotations ADD COLUMN source TEXT NOT NULL DEFAULT 'human'",
    "ALTER TABLE annotations ADD COLUMN note_type TEXT",
    "ALTER TABLE annotations ADD COLUMN severity TEXT",
    # Note Builder status on documents (pending | generating | done | failed)
    "ALTER TABLE documents ADD COLUMN notes_status TEXT NOT NULL DEFAULT 'pending'",
    # Scanned PDF detection + OCR tracking
    "ALTER TABLE documents ADD COLUMN is_scanned INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE documents ADD COLUMN ocr_status TEXT",
    # Highlight / pin annotation columns
    "ALTER TABLE annotations ADD COLUMN annotation_type TEXT NOT NULL DEFAULT 'note'",
    "ALTER TABLE annotations ADD COLUMN highlight_color TEXT",
    "ALTER TABLE annotations ADD COLUMN x_pct REAL",
    "ALTER TABLE annotations ADD COLUMN y_pct REAL",
    "ALTER TABLE annotations ADD COLUMN selected_text TEXT",
    "ALTER TABLE annotations ADD COLUMN rect_json TEXT",
    # Richer NodeAnalysis fields on tree_nodes
    "ALTER TABLE tree_nodes ADD COLUMN section_type TEXT",
    "ALTER TABLE tree_nodes ADD COLUMN importance_score INTEGER",
    "ALTER TABLE tree_nodes ADD COLUMN key_facts_json TEXT",
    "ALTER TABLE tree_nodes ADD COLUMN citations_json TEXT",
    "ALTER TABLE tree_nodes ADD COLUMN timeline_json TEXT",
    # Document Analysis (Option B — 4-pass extraction) — create table for existing DBs
    """CREATE TABLE IF NOT EXISTS document_analysis (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id           INTEGER NOT NULL UNIQUE REFERENCES documents(id) ON DELETE CASCADE,
    facts_json       TEXT,
    citations_json   TEXT,
    issues_json      TEXT,
    prayers_json     TEXT,
    analysis_status  TEXT NOT NULL DEFAULT 'pending',
    analysed_at      TEXT
)""",
    "CREATE INDEX IF NOT EXISTS idx_document_analysis_doc ON document_analysis(doc_id)",
    # Extraction quality score per page (0.0–1.0)
    "ALTER TABLE document_pages ADD COLUMN extraction_quality REAL NOT NULL DEFAULT 1.0",
    # Phase 1 — RP Platform tables (idempotent CREATE IF NOT EXISTS)
    """CREATE TABLE IF NOT EXISTS rp_matters (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    corporate_debtor_name  TEXT    NOT NULL,
    cirp_ref               TEXT,
    ip_name                TEXT,
    liquidation_value      REAL,
    status                 TEXT    NOT NULL DEFAULT 'pending',
    model                  TEXT    NOT NULL DEFAULT 'ollama/qwen3-coder-next:cloud',
    notes                  TEXT,
    is_archived            INTEGER NOT NULL DEFAULT 0,
    created_at             TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at             TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
)""",
    """CREATE TABLE IF NOT EXISTS rp_plans (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    matter_id           INTEGER NOT NULL REFERENCES rp_matters(id) ON DELETE CASCADE,
    applicant_name      TEXT    NOT NULL,
    doc_id              INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    status              TEXT    NOT NULL DEFAULT 'pending',
    bid_amount          REAL,
    verification_score  REAL,
    notes               TEXT,
    created_at          TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at          TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
)""",
    "CREATE INDEX IF NOT EXISTS idx_rp_plans_matter ON rp_plans(matter_id)",
    """CREATE TABLE IF NOT EXISTS rp_matter_documents (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    matter_id  INTEGER NOT NULL REFERENCES rp_matters(id) ON DELETE CASCADE,
    doc_id     INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    doc_type   TEXT    NOT NULL DEFAULT 'information_memorandum',
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    UNIQUE(matter_id, doc_id)
)""",
    "CREATE INDEX IF NOT EXISTS idx_rp_matter_docs_matter ON rp_matter_documents(matter_id)",
    """CREATE TABLE IF NOT EXISTS rp_creditor_claims (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    matter_id       INTEGER NOT NULL REFERENCES rp_matters(id) ON DELETE CASCADE,
    creditor_name   TEXT    NOT NULL,
    creditor_class  TEXT    NOT NULL DEFAULT 'financial',
    claim_amount    REAL    NOT NULL DEFAULT 0,
    admitted_amount REAL,
    is_secured      INTEGER NOT NULL DEFAULT 0,
    security_value  REAL,
    notes           TEXT,
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
)""",
    "CREATE INDEX IF NOT EXISTS idx_rp_creditor_claims_matter ON rp_creditor_claims(matter_id)",
    # Generic workspace tables
    """CREATE TABLE IF NOT EXISTS workspaces (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    description TEXT,
    status      TEXT    NOT NULL DEFAULT 'active',
    meta_json   TEXT    NOT NULL DEFAULT '{}',
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
)""",
    """CREATE TABLE IF NOT EXISTS workspace_documents (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    doc_id       INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    role         TEXT    NOT NULL DEFAULT 'document',
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    UNIQUE(workspace_id, doc_id)
)""",
    "CREATE INDEX IF NOT EXISTS idx_workspace_docs_ws  ON workspace_documents(workspace_id)",
    "CREATE INDEX IF NOT EXISTS idx_workspace_docs_doc ON workspace_documents(doc_id)",
    """CREATE TABLE IF NOT EXISTS rp_verification_results (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id               INTEGER NOT NULL UNIQUE REFERENCES rp_plans(id) ON DELETE CASCADE,
    section_29a_report    TEXT,
    reg38_report          TEXT,
    section_30_2_report   TEXT,
    financial_assessment  TEXT,
    waterfall_json        TEXT,
    eligibility_score     REAL,
    compliance_score      REAL,
    financial_score       REAL,
    overall_score         REAL,
    recommendation        TEXT,
    is_eligible           INTEGER,
    updated_at            TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
)""",
    """CREATE TABLE IF NOT EXISTS rp_comparison_results (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    matter_id            INTEGER NOT NULL UNIQUE REFERENCES rp_matters(id) ON DELETE CASCADE,
    scoring_matrix_json  TEXT,
    best_plan_id         INTEGER REFERENCES rp_plans(id) ON DELETE SET NULL,
    comparison_report    TEXT,
    recommendation       TEXT,
    reasoning            TEXT,
    updated_at           TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
)""",
    # GROBID Annotations table
    """CREATE TABLE IF NOT EXISTS grobid_annotations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    type        TEXT NOT NULL,
    text        TEXT NOT NULL,
    page        INTEGER NOT NULL,
    x           REAL NOT NULL,
    y           REAL NOT NULL,
    w           REAL NOT NULL,
    h           REAL NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
)""",
    "CREATE INDEX IF NOT EXISTS idx_grobid_annotations_doc ON grobid_annotations(doc_id)",
    "CREATE INDEX IF NOT EXISTS idx_grobid_annotations_type ON grobid_annotations(type)",
    # Notes on Grobid annotations
    "ALTER TABLE grobid_annotations ADD COLUMN note TEXT NOT NULL DEFAULT ''",
    # Raw TEI XML stored against the document
    "ALTER TABLE documents ADD COLUMN grobid_tei_xml TEXT",
    # Grobid sections (replaces annotation-based view)
    """CREATE TABLE IF NOT EXISTS grobid_sections (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    title       TEXT NOT NULL DEFAULT '',
    body_text   TEXT NOT NULL DEFAULT '',
    page        INTEGER NOT NULL DEFAULT 0,
    x           REAL NOT NULL DEFAULT 0,
    y           REAL NOT NULL DEFAULT 0,
    w           REAL NOT NULL DEFAULT 0,
    h           REAL NOT NULL DEFAULT 0,
    level       INTEGER NOT NULL DEFAULT 0,
    note        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
)""",
    "CREATE INDEX IF NOT EXISTS idx_grobid_sections_doc ON grobid_sections(doc_id)",
]


def _run_migrations(conn):
    for sql in _MIGRATIONS:
        try:
            conn.execute(sql)
            log.debug("Migration applied: %s", sql[:60])
        except sqlite3.OperationalError:
            pass  # Column already exists — idempotent


def init_db():
    log.info("Initializing database | path=%s", DB_PATH)
    log.debug("Ensuring uploads directory exists | path=%s", UPLOADS_ROOT)
    os.makedirs(UPLOADS_ROOT, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript(SCHEMA)
        conn.execute("PRAGMA journal_mode=WAL;")
        _run_migrations(conn)
        conn.commit()
        log.info("Database initialized successfully | WAL mode enabled")
    finally:
        conn.close()


@contextmanager
def get_db():
    t0 = time.perf_counter()
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
        ms = (time.perf_counter() - t0) * 1000
        log.debug("DB transaction committed (%.1fms)", ms)
    except Exception as exc:
        conn.rollback()
        ms = (time.perf_counter() - t0) * 1000
        log.error("DB transaction rolled back after %.1fms | error=%s", ms, exc)
        raise
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# LRU in-memory cache (short-term memory for recently loaded trees)
# ---------------------------------------------------------------------------

_cache: dict = {}        # doc_id -> tree dict
_cache_order: list = []  # LRU order
_CACHE_MAX = 10


def cache_get(doc_id):
    if doc_id in _cache:
        _cache_order.remove(doc_id)
        _cache_order.append(doc_id)
        log.debug("Cache HIT | doc_id=%s | cache_size=%d/%d", doc_id, len(_cache), _CACHE_MAX)
        return _cache[doc_id]
    log.debug("Cache MISS | doc_id=%s | cache_size=%d/%d", doc_id, len(_cache), _CACHE_MAX)
    return None


def cache_put(doc_id, tree):
    if doc_id in _cache:
        _cache_order.remove(doc_id)
        log.debug("Cache UPDATE | doc_id=%s | refreshing existing entry", doc_id)
    elif len(_cache) >= _CACHE_MAX:
        oldest = _cache_order.pop(0)
        del _cache[oldest]
        log.debug("Cache EVICT (LRU full) | evicted doc_id=%s | inserting doc_id=%s", oldest, doc_id)
    else:
        log.debug("Cache INSERT | doc_id=%s | cache_size=%d→%d/%d", doc_id, len(_cache), len(_cache) + 1, _CACHE_MAX)
    _cache[doc_id] = tree
    _cache_order.append(doc_id)


def cache_evict(doc_id):
    if doc_id in _cache:
        _cache_order.remove(doc_id)
        del _cache[doc_id]
        log.debug("Cache EVICT (explicit) | doc_id=%s | cache_size=%d/%d", doc_id, len(_cache), _CACHE_MAX)
    else:
        log.debug("Cache EVICT (noop) | doc_id=%s not in cache", doc_id)


# ---------------------------------------------------------------------------
# Folders
# ---------------------------------------------------------------------------

def create_folder(name, parent_id=None):
    log.info("Creating folder | name=%r | parent_id=%s", name, parent_id)
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO folders (name, parent_id) VALUES (?, ?)",
            (name, parent_id)
        )
        row = conn.execute("SELECT * FROM folders WHERE id = ?", (cur.lastrowid,)).fetchone()
        result = dict(row)
    log.info("Folder created | id=%s | name=%r | parent_id=%s", result['id'], name, parent_id)
    return result


def get_folders():
    log.debug("Fetching all folders")
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM folders ORDER BY name").fetchall()
        results = [dict(r) for r in rows]
    log.debug("Fetched %d folder(s)", len(results))
    return results


def delete_folder(folder_id):
    log.info("Deleting folder | folder_id=%s (cascade will remove child folders + documents)", folder_id)
    with get_db() as conn:
        cur = conn.execute("DELETE FROM folders WHERE id = ?", (folder_id,))
        affected = cur.rowcount
    if affected:
        log.info("Folder deleted | folder_id=%s | rows_affected=%d", folder_id, affected)
    else:
        log.warning("Folder delete noop | folder_id=%s not found", folder_id)


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------

def create_document(folder_id, original_filename, stored_filename, file_path, file_size, page_count=None):
    log.info(
        "Creating document record | folder_id=%s | filename=%r | stored=%r | size=%s bytes | pages=%s",
        folder_id, original_filename, stored_filename, file_size, page_count
    )
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO documents
               (folder_id, original_filename, stored_filename, file_path, file_size, page_count, status)
               VALUES (?, ?, ?, ?, ?, ?, 'pending')""",
            (folder_id, original_filename, stored_filename, file_path, file_size, page_count)
        )
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (cur.lastrowid,)).fetchone()
        result = dict(row)
    log.info(
        "Document record created | doc_id=%s | filename=%r | pages=%s | status=pending",
        result['id'], original_filename, page_count
    )
    return result


def get_documents(folder_id=None):
    if folder_id is not None:
        log.debug("Fetching documents for folder_id=%s", folder_id)
    else:
        log.debug("Fetching all documents (no folder filter)")
    with get_db() as conn:
        if folder_id is not None:
            rows = conn.execute(
                "SELECT * FROM documents WHERE folder_id = ? ORDER BY uploaded_at DESC",
                (folder_id,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM documents ORDER BY uploaded_at DESC"
            ).fetchall()
        results = [dict(r) for r in rows]
    log.debug("Fetched %d document(s) | folder_id=%s", len(results), folder_id)
    return results


def get_document(doc_id):
    log.debug("Fetching document | doc_id=%s", doc_id)
    with get_db() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        result = dict(row) if row else None
    if result:
        log.debug(
            "Document found | doc_id=%s | filename=%r | status=%s",
            doc_id, result.get('original_filename'), result.get('status')
        )
    else:
        log.warning("Document not found | doc_id=%s", doc_id)
    return result


def update_document_status(doc_id, status, error_message=None, page_count=None, processed_at=None):
    log.info(
        "Updating document status | doc_id=%s | status=%s | page_count=%s",
        doc_id, status, page_count
    )
    if error_message:
        log.warning("Document error | doc_id=%s | error=%s", doc_id, error_message)
    with get_db() as conn:
        if status == 'done':
            conn.execute(
                """UPDATE documents
                   SET status = ?, page_count = ?,
                       processed_at = COALESCE(?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))
                   WHERE id = ?""",
                (status, page_count, processed_at, doc_id)
            )
        elif status == 'failed':
            conn.execute(
                "UPDATE documents SET status = ?, error_message = ? WHERE id = ?",
                (status, error_message, doc_id)
            )
        else:
            conn.execute(
                "UPDATE documents SET status = ? WHERE id = ?",
                (status, doc_id)
            )
    log.info("Document status updated | doc_id=%s | new_status=%s", doc_id, status)


def update_document_scan_status(doc_id: int, is_scanned: bool, ocr_status: str | None = None):
    """Store scan detection result and OCR processing status on the document row."""
    with get_db() as conn:
        conn.execute(
            "UPDATE documents SET is_scanned = ?, ocr_status = ? WHERE id = ?",
            (1 if is_scanned else 0, ocr_status, doc_id),
        )


def delete_document(doc_id):
    """Delete DB record (cascade handles trees/nodes/logs). Caller removes file."""
    log.info("Deleting document record | doc_id=%s (cascade: trees, nodes, access_log)", doc_id)
    with get_db() as conn:
        cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        affected = cur.rowcount
    if affected:
        log.info("Document record deleted | doc_id=%s | rows_affected=%d", doc_id, affected)
        cache_evict(doc_id)
    else:
        log.warning("Document delete noop | doc_id=%s not found", doc_id)


# ---------------------------------------------------------------------------
# Trees
# ---------------------------------------------------------------------------

def save_tree(doc_id, tree_json_str, node_count, depth, doc_name, description):
    json_kb = len(tree_json_str) / 1024
    log.info(
        "Saving tree | doc_id=%s | doc_name=%r | node_count=%s | depth=%s | json_size=%.1fKB",
        doc_id, doc_name, node_count, depth, json_kb
    )
    with get_db() as conn:
        cur = conn.execute(
            """INSERT OR REPLACE INTO document_trees
               (doc_id, tree_json, node_count, depth, doc_name, description)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (doc_id, tree_json_str, node_count, depth, doc_name, description)
        )
        tree_id = cur.lastrowid
    log.info(
        "Tree saved | tree_id=%s | doc_id=%s | node_count=%s | depth=%s | json_size=%.1fKB",
        tree_id, doc_id, node_count, depth, json_kb
    )
    return tree_id


def get_tree(doc_id):
    log.debug("Fetching tree from DB | doc_id=%s", doc_id)
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM document_trees WHERE doc_id = ?", (doc_id,)
        ).fetchone()
        result = dict(row) if row else None
    if result:
        log.debug(
            "Tree found | doc_id=%s | tree_id=%s | node_count=%s | depth=%s",
            doc_id, result.get('id'), result.get('node_count'), result.get('depth')
        )
    else:
        log.debug("No tree found in DB | doc_id=%s", doc_id)
    return result


# ---------------------------------------------------------------------------
# Tree nodes (flatten + insert)
# ---------------------------------------------------------------------------

def flatten_and_insert_nodes(doc_id, tree_id, structure):
    """Walk PageIndex structure recursively, insert one row per node into tree_nodes."""
    log.info("Flattening tree nodes | doc_id=%s | tree_id=%s | root_nodes=%d", doc_id, tree_id, len(structure))
    t0 = time.perf_counter()
    rows = []
    _walk(structure, doc_id, tree_id, parent_node_id=None, level=0, path_prefix="", rows=rows)
    log.debug(
        "Walk complete | doc_id=%s | total_rows=%d | walk_time=%.1fms",
        doc_id, len(rows), (time.perf_counter() - t0) * 1000
    )

    # Compute depth stats
    if rows:
        max_level = max(r[8] for r in rows)  # level is index 8
        log.debug("Node level stats | doc_id=%s | max_depth=%d", doc_id, max_level)

    with get_db() as conn:
        # Clear any prior nodes for this doc (re-processing case)
        del_cur = conn.execute("DELETE FROM tree_nodes WHERE doc_id = ?", (doc_id,))
        deleted = del_cur.rowcount
        if deleted:
            log.debug("Cleared %d prior tree_nodes for doc_id=%s (re-processing)", deleted, doc_id)

        conn.executemany(
            """INSERT INTO tree_nodes
               (doc_id, tree_id, node_id, parent_node_id, title, summary,
                start_page, end_page, level, path,
                section_type, importance_score, key_facts_json, citations_json, timeline_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            rows
        )

    elapsed = (time.perf_counter() - t0) * 1000
    log.info(
        "Nodes inserted | doc_id=%s | tree_id=%s | rows=%d | FTS5 triggers fired | total=%.1fms",
        doc_id, tree_id, len(rows), elapsed
    )


def _walk(nodes, doc_id, tree_id, parent_node_id, level, path_prefix, rows):
    import json as _json
    for i, node in enumerate(nodes):
        path = f"{path_prefix}{i}"
        rows.append((
            doc_id,
            tree_id,
            node.get('node_id'),
            parent_node_id,
            node.get('title', ''),
            node.get('summary', ''),
            node.get('start_index'),
            node.get('end_index'),
            level,
            path,
            node.get('section_type'),
            node.get('importance_score'),
            _json.dumps(node['key_facts'])       if node.get('key_facts')        else None,
            _json.dumps(node['citations'])       if node.get('citations')        else None,
            _json.dumps(node['timeline_events']) if node.get('timeline_events')  else None,
        ))
        children = node.get('nodes', [])
        if children:
            _walk(children, doc_id, tree_id,
                  parent_node_id=node.get('node_id'),
                  level=level + 1,
                  path_prefix=path + "/",
                  rows=rows)


# ---------------------------------------------------------------------------
# Search (FTS5)
# ---------------------------------------------------------------------------

def search_nodes(query, doc_id=None, limit=20):
    scope = f"doc_id={doc_id}" if doc_id is not None else "all docs"
    log.info("FTS5 search | query=%r | scope=%s | limit=%d", query, scope, limit)
    t0 = time.perf_counter()

    with get_db() as conn:
        if doc_id is not None:
            rows = conn.execute(
                """SELECT tn.id, tn.doc_id, tn.node_id, tn.title, tn.summary,
                          tn.start_page, tn.end_page, tn.level, tn.path,
                          dt.doc_name, d.original_filename, d.folder_id,
                          rank
                   FROM search_fts sf
                   JOIN tree_nodes tn ON sf.rowid = tn.id
                   JOIN document_trees dt ON tn.tree_id = dt.id
                   JOIN documents d ON tn.doc_id = d.id
                   WHERE search_fts MATCH ? AND tn.doc_id = ?
                   ORDER BY rank
                   LIMIT ?""",
                (query, doc_id, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT tn.id, tn.doc_id, tn.node_id, tn.title, tn.summary,
                          tn.start_page, tn.end_page, tn.level, tn.path,
                          dt.doc_name, d.original_filename, d.folder_id,
                          rank
                   FROM search_fts sf
                   JOIN tree_nodes tn ON sf.rowid = tn.id
                   JOIN document_trees dt ON tn.tree_id = dt.id
                   JOIN documents d ON tn.doc_id = d.id
                   WHERE search_fts MATCH ?
                   ORDER BY rank
                   LIMIT ?""",
                (query, limit)
            ).fetchall()
        results = [dict(r) for r in rows]

    query_ms = (time.perf_counter() - t0) * 1000
    log.info(
        "FTS5 search complete | query=%r | results=%d | scope=%s | query_time=%.1fms",
        query, len(results), scope, query_ms
    )

    if results:
        top = results[0]
        log.debug(
            "Top result | node_id=%s | title=%r | doc=%r | rank=%.4f",
            top.get('node_id'), top.get('title'), top.get('doc_name'), top.get('rank', 0)
        )

    # Log to query_history + node_access_log
    if results:
        node_ids = [r['id'] for r in results]
        doc_ids = list({r['doc_id'] for r in results})
        log.debug(
            "Logging query to history | query=%r | docs_hit=%s | nodes_hit=%d",
            query, doc_ids, len(node_ids)
        )
        with get_db() as conn:
            cur = conn.execute(
                """INSERT INTO query_history (query_text, doc_ids_searched, result_node_ids)
                   VALUES (?, ?, ?)""",
                (query, json.dumps(doc_ids), json.dumps(node_ids))
            )
            qid = cur.lastrowid
            conn.executemany(
                """INSERT INTO node_access_log (node_db_id, doc_id, query_id)
                   VALUES (?, ?, ?)""",
                [(nid, None, qid) for nid in node_ids]
            )
        log.debug("Query history recorded | query_id=%s | access_log_entries=%d", qid, len(node_ids))
    else:
        log.debug("No results to log for query=%r", query)

    return results


# ---------------------------------------------------------------------------
# Page texts
# ---------------------------------------------------------------------------

def save_page_texts(doc_id: int, page_texts: list):
    """
    Persist extracted page texts with extraction quality scores.

    Accepts either:
      - list of str  (legacy — quality defaults to 1.0)
      - list of (str, float)  (text, quality_score)
    Stored as 1-indexed page_num.
    """
    from pageindex.utils import compute_extraction_quality
    log.info("Saving page texts | doc_id=%s | pages=%d", doc_id, len(page_texts))
    rows = []
    for i, item in enumerate(page_texts):
        if isinstance(item, tuple):
            text, quality = item[0] or '', item[1]
        else:
            text = item or ''
            quality = compute_extraction_quality(text)
        rows.append((doc_id, i + 1, text, quality))
    with get_db() as conn:
        conn.execute("DELETE FROM document_pages WHERE doc_id = ?", (doc_id,))
        conn.executemany(
            "INSERT INTO document_pages (doc_id, page_num, text, extraction_quality) VALUES (?, ?, ?, ?)",
            rows,
        )
    low_quality = [r for r in rows if r[3] < 0.4]
    log.info(
        "Page texts saved | doc_id=%s | pages=%d | low_quality_pages=%d",
        doc_id, len(rows), len(low_quality),
    )
    if low_quality:
        log.warning(
            "Low extraction quality on pages: %s",
            [r[1] for r in low_quality],
        )


# ---------------------------------------------------------------------------
# Annotations
# ---------------------------------------------------------------------------

def save_annotation(doc_id: int, node_id: str, anchor_page: int, anchor_title: str, anchor_path: str, body: str,
                    source: str = 'human', note_type: str = None, severity: str = None):
    """Upsert an annotation keyed by (doc_id, node_id). Returns the saved annotation dict.

    node_id is the PageIndex-assigned string (unique per node within a document).
    anchor_page / anchor_title are stored solely for re-anchoring after re-processing.
    source: 'human' | 'agent'
    note_type: 'summary' | 'flag' | 'quote' | 'cross_ref' | None
    severity: 'low' | 'medium' | 'high' | None
    """
    log.info("Saving annotation | doc_id=%s | node_id=%s | anchor_page=%s | source=%s", doc_id, node_id, anchor_page, source)
    with get_db() as conn:
        row = conn.execute(
            "SELECT id FROM annotations WHERE doc_id = ? AND node_id = ? AND source = ?",
            (doc_id, node_id, source)
        ).fetchone()
        if row:
            conn.execute(
                """UPDATE annotations
                   SET body = ?, anchor_page = ?, anchor_title = ?, anchor_path = ?,
                       note_type = ?, severity = ?,
                       updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
                   WHERE id = ?""",
                (body, anchor_page, anchor_title, anchor_path, note_type, severity, row['id'])
            )
            ann_id = row['id']
        else:
            cur = conn.execute(
                """INSERT INTO annotations (doc_id, node_id, anchor_page, anchor_title, anchor_path, body, source, note_type, severity)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (doc_id, node_id, anchor_page, anchor_title, anchor_path, body, source, note_type, severity)
            )
            ann_id = cur.lastrowid
        result = dict(conn.execute(
            "SELECT * FROM annotations WHERE id = ?", (ann_id,)
        ).fetchone())
    log.info("Annotation saved | id=%s | doc_id=%s | node_id=%s | source=%s", ann_id, doc_id, node_id, source)
    return result


def save_agent_notes(doc_id: int, notes: list):
    """Bulk-replace all agent-generated notes for a document.

    notes: list of dicts with keys: node_id, anchor_page, anchor_title, anchor_path, body, note_type, severity
    """
    log.info("Saving agent notes | doc_id=%s | count=%d", doc_id, len(notes))
    with get_db() as conn:
        conn.execute("DELETE FROM annotations WHERE doc_id = ? AND source = 'agent'", (doc_id,))
        for n in notes:
            conn.execute(
                """INSERT INTO annotations (doc_id, node_id, anchor_page, anchor_title, anchor_path, body, source, note_type, severity)
                   VALUES (?, ?, ?, ?, ?, ?, 'agent', ?, ?)""",
                (doc_id, n.get('node_id') or f"page-{n.get('anchor_page', 1)}",
                 n.get('anchor_page', 1), n.get('anchor_title', ''), n.get('anchor_path', ''),
                 n.get('body', ''), n.get('note_type'), n.get('severity'))
            )
    log.info("Agent notes saved | doc_id=%s | count=%d", doc_id, len(notes))


def update_notes_status(doc_id: int, status: str):
    """Update the notes_status field on a document (pending | generating | done | failed)."""
    log.info("Updating notes status | doc_id=%s | status=%s", doc_id, status)
    with get_db() as conn:
        conn.execute("UPDATE documents SET notes_status = ? WHERE id = ?", (status, doc_id))


def get_document_analysis(doc_id: int) -> dict | None:
    """Return the document_analysis row for a document, or None."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM document_analysis WHERE doc_id = ?", (doc_id,)
        ).fetchone()
        return dict(row) if row else None


def save_document_analysis(
    doc_id: int,
    facts_json: str,
    citations_json: str,
    issues_json: str,
    prayers_json: str,
) -> None:
    """Upsert the full analysis result for a document."""
    with get_db() as conn:
        conn.execute(
            """INSERT INTO document_analysis (doc_id, facts_json, citations_json, issues_json, prayers_json, analysis_status, analysed_at)
               VALUES (?, ?, ?, ?, ?, 'done', strftime('%Y-%m-%dT%H:%M:%fZ','now'))
               ON CONFLICT(doc_id) DO UPDATE SET
                 facts_json=excluded.facts_json,
                 citations_json=excluded.citations_json,
                 issues_json=excluded.issues_json,
                 prayers_json=excluded.prayers_json,
                 analysis_status='done',
                 analysed_at=excluded.analysed_at""",
            (doc_id, facts_json, citations_json, issues_json, prayers_json)
        )


def update_analysis_status(doc_id: int, status: str) -> None:
    """Set analysis_status on document_analysis row, creating it if missing."""
    with get_db() as conn:
        conn.execute(
            """INSERT INTO document_analysis (doc_id, analysis_status)
               VALUES (?, ?)
               ON CONFLICT(doc_id) DO UPDATE SET analysis_status=excluded.analysis_status""",
            (doc_id, status)
        )


def get_all_page_texts(doc_id: int) -> str:
    """Return all page texts for a document concatenated with page markers."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT page_num, text FROM document_pages WHERE doc_id = ? ORDER BY page_num",
            (doc_id,)
        ).fetchall()
    if not rows:
        return ''
    parts = [f"[PAGE {r['page_num']}]\n{r['text']}" for r in rows]
    return '\n\n'.join(parts)


def get_annotations(doc_id: int) -> list:
    """Return all annotations for a document, ordered by page."""
    log.debug("Fetching annotations | doc_id=%s", doc_id)
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM annotations WHERE doc_id = ? ORDER BY anchor_page",
            (doc_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def save_highlight_annotation(doc_id: int, page: int, selected_text: str, color: str, rect_json: str) -> dict:
    """Insert a text-highlight annotation (not upserted — multiple highlights per page allowed)."""
    node_id = f"highlight-{page}-{int(__import__('time').time()*1000)}"
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO annotations
               (doc_id, node_id, anchor_page, anchor_title, anchor_path, body,
                source, annotation_type, highlight_color, selected_text, rect_json)
               VALUES (?, ?, ?, ?, '', ?, 'human', 'highlight', ?, ?, ?)""",
            (doc_id, node_id, page, f"Page {page}", selected_text, color, selected_text, rect_json)
        )
        row = conn.execute("SELECT * FROM annotations WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def save_pin_annotation(doc_id: int, page: int, body: str, x_pct: float, y_pct: float) -> dict:
    """Insert a sticky-note pin annotation."""
    node_id = f"pin-{page}-{int(__import__('time').time()*1000)}"
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO annotations
               (doc_id, node_id, anchor_page, anchor_title, anchor_path, body,
                source, annotation_type, x_pct, y_pct)
               VALUES (?, ?, ?, ?, '', ?, 'human', 'pin', ?, ?)""",
            (doc_id, node_id, page, f"Page {page}", body, x_pct, y_pct)
        )
        row = conn.execute("SELECT * FROM annotations WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def delete_annotation(annotation_id: int):
    log.info("Deleting annotation | id=%s", annotation_id)
    with get_db() as conn:
        conn.execute("DELETE FROM annotations WHERE id = ?", (annotation_id,))


def re_anchor_annotations(doc_id: int):
    """After re-processing, re-link annotation.node_id using page-number anchor (primary)
    and title match (tie-breaker). Marks unmatched annotations as orphans."""
    log.info("Re-anchoring annotations | doc_id=%s", doc_id)
    with get_db() as conn:
        annotations = conn.execute(
            "SELECT id, anchor_page, anchor_title FROM annotations WHERE doc_id = ?",
            (doc_id,)
        ).fetchall()
        if not annotations:
            log.debug("No annotations to re-anchor | doc_id=%s", doc_id)
            return
        nodes = conn.execute(
            "SELECT node_id, title, start_page FROM tree_nodes WHERE doc_id = ?",
            (doc_id,)
        ).fetchall()

        # Index nodes by start_page
        page_to_nodes: dict = {}
        for n in nodes:
            p = n['start_page']
            if p not in page_to_nodes:
                page_to_nodes[p] = []
            page_to_nodes[p].append(dict(n))

        re_linked = orphaned = 0
        for ann in annotations:
            candidates = page_to_nodes.get(ann['anchor_page'], [])
            if not candidates:
                conn.execute(
                    "UPDATE annotations SET is_orphan = 1 WHERE id = ?",
                    (ann['id'],)
                )
                orphaned += 1
            else:
                # Prefer title match as tie-breaker
                matched = next(
                    (n for n in candidates if n['title'] == ann['anchor_title']),
                    candidates[0]
                )
                conn.execute(
                    "UPDATE annotations SET is_orphan = 0, node_id = ? WHERE id = ?",
                    (matched['node_id'], ann['id'])
                )
                re_linked += 1

    log.info(
        "Annotations re-anchored | doc_id=%s | re_linked=%d | orphaned=%d",
        doc_id, re_linked, orphaned
    )


def get_page_text(doc_id: int, page_num: int):
    """Return {'page_num': N, 'text': '...', 'total_pages': M} or None if not stored."""
    log.debug("Fetching page text | doc_id=%s | page_num=%s", doc_id, page_num)
    with get_db() as conn:
        row = conn.execute(
            "SELECT text FROM document_pages WHERE doc_id = ? AND page_num = ?",
            (doc_id, page_num),
        ).fetchone()
        total = conn.execute(
            "SELECT COUNT(*) FROM document_pages WHERE doc_id = ?",
            (doc_id,),
        ).fetchone()[0]
    if row is None:
        log.debug("Page text not found in DB | doc_id=%s | page_num=%s", doc_id, page_num)
        return None
    return {'page_num': page_num, 'text': row[0], 'total_pages': total}





# ============================================================================
# Phase 1 — Resolution Plan Platform CRUD
# ============================================================================

# ---------------------------------------------------------------------------
# rp_matters
# ---------------------------------------------------------------------------

def create_rp_matter(corporate_debtor_name: str, cirp_ref: str = None,
                     ip_name: str = None, liquidation_value: float = None,
                     model: str = 'ollama/qwen3-coder-next:cloud', notes: str = None) -> dict:
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO rp_matters
               (corporate_debtor_name, cirp_ref, ip_name, liquidation_value, model, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (corporate_debtor_name, cirp_ref, ip_name, liquidation_value, model, notes)
        )
        row = conn.execute("SELECT * FROM rp_matters WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def get_rp_matters(include_archived: bool = False) -> list:
    with get_db() as conn:
        if include_archived:
            rows = conn.execute("SELECT * FROM rp_matters ORDER BY created_at DESC").fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM rp_matters WHERE is_archived = 0 ORDER BY created_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]


def get_rp_matter(matter_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM rp_matters WHERE id = ?", (matter_id,)).fetchone()
        return dict(row) if row else None


def update_rp_matter(matter_id: int, **fields) -> dict | None:
    allowed = {'corporate_debtor_name', 'cirp_ref', 'ip_name', 'liquidation_value',
               'status', 'model', 'notes', 'is_archived'}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_rp_matter(matter_id)
    updates['updated_at'] = "strftime('%Y-%m-%dT%H:%M:%fZ','now')"
    set_clause = ', '.join(
        f"{k} = strftime('%Y-%m-%dT%H:%M:%fZ','now')" if v == updates['updated_at'] else f"{k} = ?"
        for k, v in updates.items()
    )
    values = [v for k, v in updates.items() if k != 'updated_at']
    with get_db() as conn:
        conn.execute(
            f"UPDATE rp_matters SET {set_clause}, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
            values + [matter_id]
        )
        row = conn.execute("SELECT * FROM rp_matters WHERE id = ?", (matter_id,)).fetchone()
        return dict(row) if row else None


def delete_rp_matter(matter_id: int, permanent: bool = False):
    with get_db() as conn:
        if permanent:
            conn.execute("DELETE FROM rp_matters WHERE id = ?", (matter_id,))
        else:
            conn.execute(
                "UPDATE rp_matters SET is_archived = 1, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
                (matter_id,)
            )


# ---------------------------------------------------------------------------
# rp_plans
# ---------------------------------------------------------------------------

def create_rp_plan(matter_id: int, applicant_name: str,
                   doc_id: int = None, bid_amount: float = None, notes: str = None) -> dict:
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO rp_plans (matter_id, applicant_name, doc_id, bid_amount, notes)
               VALUES (?, ?, ?, ?, ?)""",
            (matter_id, applicant_name, doc_id, bid_amount, notes)
        )
        row = conn.execute("SELECT * FROM rp_plans WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def get_rp_plans(matter_id: int) -> list:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM rp_plans WHERE matter_id = ? ORDER BY created_at",
            (matter_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_rp_plan(plan_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM rp_plans WHERE id = ?", (plan_id,)).fetchone()
        return dict(row) if row else None


def update_rp_plan(plan_id: int, **fields) -> dict | None:
    allowed = {'applicant_name', 'doc_id', 'status', 'bid_amount', 'verification_score', 'notes'}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_rp_plan(plan_id)
    set_clause = ', '.join(f"{k} = ?" for k in updates)
    with get_db() as conn:
        conn.execute(
            f"UPDATE rp_plans SET {set_clause}, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
            list(updates.values()) + [plan_id]
        )
        row = conn.execute("SELECT * FROM rp_plans WHERE id = ?", (plan_id,)).fetchone()
        return dict(row) if row else None


def delete_rp_plan(plan_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM rp_plans WHERE id = ?", (plan_id,))


# ---------------------------------------------------------------------------
# rp_matter_documents
# ---------------------------------------------------------------------------

def attach_matter_document(matter_id: int, doc_id: int,
                            doc_type: str = 'information_memorandum') -> dict:
    with get_db() as conn:
        conn.execute(
            """INSERT OR REPLACE INTO rp_matter_documents (matter_id, doc_id, doc_type)
               VALUES (?, ?, ?)""",
            (matter_id, doc_id, doc_type)
        )
        row = conn.execute(
            "SELECT * FROM rp_matter_documents WHERE matter_id = ? AND doc_id = ?",
            (matter_id, doc_id)
        ).fetchone()
        return dict(row)


def get_matter_documents(matter_id: int) -> list:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT md.*, d.original_filename, d.status as doc_status, d.page_count
               FROM rp_matter_documents md
               JOIN documents d ON d.id = md.doc_id
               WHERE md.matter_id = ?
               ORDER BY md.created_at""",
            (matter_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def detach_matter_document(matter_id: int, doc_id: int):
    with get_db() as conn:
        conn.execute(
            "DELETE FROM rp_matter_documents WHERE matter_id = ? AND doc_id = ?",
            (matter_id, doc_id)
        )


# ---------------------------------------------------------------------------
# rp_creditor_claims
# ---------------------------------------------------------------------------

def add_creditor_claim(matter_id: int, creditor_name: str, creditor_class: str = 'financial',
                       claim_amount: float = 0, admitted_amount: float = None,
                       is_secured: bool = False, security_value: float = None,
                       notes: str = None) -> dict:
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO rp_creditor_claims
               (matter_id, creditor_name, creditor_class, claim_amount,
                admitted_amount, is_secured, security_value, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (matter_id, creditor_name, creditor_class, claim_amount,
             admitted_amount, int(is_secured), security_value, notes)
        )
        row = conn.execute(
            "SELECT * FROM rp_creditor_claims WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)


def get_creditor_claims(matter_id: int) -> list:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM rp_creditor_claims WHERE matter_id = ? ORDER BY creditor_class, creditor_name",
            (matter_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def delete_creditor_claim(claim_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM rp_creditor_claims WHERE id = ?", (claim_id,))


def clear_creditor_claims(matter_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM rp_creditor_claims WHERE matter_id = ?", (matter_id,))


# ---------------------------------------------------------------------------
# rp_verification_results
# ---------------------------------------------------------------------------

def upsert_verification_result(plan_id: int, **fields) -> dict:
    allowed = {
        'section_29a_report', 'reg38_report', 'section_30_2_report',
        'financial_assessment', 'waterfall_json',
        'eligibility_score', 'compliance_score', 'financial_score', 'overall_score',
        'recommendation', 'is_eligible',
    }
    data = {k: v for k, v in fields.items() if k in allowed}
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM rp_verification_results WHERE plan_id = ?", (plan_id,)
        ).fetchone()
        if existing:
            if data:
                set_clause = ', '.join(f"{k} = ?" for k in data)
                conn.execute(
                    f"UPDATE rp_verification_results SET {set_clause}, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE plan_id = ?",
                    list(data.values()) + [plan_id]
                )
        else:
            cols = ['plan_id'] + list(data.keys())
            placeholders = ', '.join('?' * len(cols))
            conn.execute(
                f"INSERT INTO rp_verification_results ({', '.join(cols)}) VALUES ({placeholders})",
                [plan_id] + list(data.values())
            )
        row = conn.execute(
            "SELECT * FROM rp_verification_results WHERE plan_id = ?", (plan_id,)
        ).fetchone()
        return dict(row) if row else {}


def get_verification_result(plan_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM rp_verification_results WHERE plan_id = ?", (plan_id,)
        ).fetchone()
        return dict(row) if row else None


# ---------------------------------------------------------------------------
# rp_comparison_results
# ---------------------------------------------------------------------------

def upsert_comparison_result(matter_id: int, **fields) -> dict:
    allowed = {'scoring_matrix_json', 'best_plan_id', 'comparison_report', 'recommendation', 'reasoning'}
    data = {k: v for k, v in fields.items() if k in allowed}
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM rp_comparison_results WHERE matter_id = ?", (matter_id,)
        ).fetchone()
        if existing:
            if data:
                set_clause = ', '.join(f"{k} = ?" for k in data)
                conn.execute(
                    f"UPDATE rp_comparison_results SET {set_clause}, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE matter_id = ?",
                    list(data.values()) + [matter_id]
                )
        else:
            cols = ['matter_id'] + list(data.keys())
            placeholders = ', '.join('?' * len(cols))
            conn.execute(
                f"INSERT INTO rp_comparison_results ({', '.join(cols)}) VALUES ({placeholders})",
                [matter_id] + list(data.values())
            )
        row = conn.execute(
            "SELECT * FROM rp_comparison_results WHERE matter_id = ?", (matter_id,)
        ).fetchone()
        return dict(row) if row else {}


def get_comparison_result(matter_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM rp_comparison_results WHERE matter_id = ?", (matter_id,)
        ).fetchone()
        return dict(row) if row else None


# ---------------------------------------------------------------------------
# Composite — get_matter_with_all_plans()
# ---------------------------------------------------------------------------

def get_matter_with_all_plans(matter_id: int) -> dict | None:
    """Return matter + its documents + creditor claims + plans (each with verification result)."""
    matter = get_rp_matter(matter_id)
    if not matter:
        return None

    matter_docs   = get_matter_documents(matter_id)
    claims        = get_creditor_claims(matter_id)
    plans         = get_rp_plans(matter_id)
    comparison    = get_comparison_result(matter_id)

    for plan in plans:
        plan['verification'] = get_verification_result(plan['id'])

    return {
        'matter':       matter,
        'documents':    matter_docs,
        'claims':       claims,
        'plans':        plans,
        'comparison':   comparison,
    }


# ---------------------------------------------------------------------------
# Generic Workspace CRUD
# ---------------------------------------------------------------------------

def create_workspace(name: str, description: str = '', meta: dict | None = None) -> dict:
    with get_db() as conn:
        conn.execute(
            "INSERT INTO workspaces (name, description, meta_json) VALUES (?, ?, ?)",
            (name, description, json.dumps(meta or {}))
        )
        row = conn.execute(
            "SELECT * FROM workspaces WHERE id = last_insert_rowid()"
        ).fetchone()
        return _ws_row(row)


def get_workspaces() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM workspaces WHERE status != 'deleted' ORDER BY updated_at DESC"
        ).fetchall()
        return [_ws_with_counts(conn, r) for r in rows]


def get_workspace(ws_id: int) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM workspaces WHERE id = ?", (ws_id,)
        ).fetchone()
        if not row:
            return None
        return _ws_with_counts(conn, row)


def update_workspace(ws_id: int, **kwargs) -> dict | None:
    allowed = {'name', 'description', 'status', 'meta_json'}
    cols = {k: v for k, v in kwargs.items() if k in allowed}
    if 'meta' in kwargs:
        cols['meta_json'] = json.dumps(kwargs['meta'])
    if not cols:
        return get_workspace(ws_id)
    cols['updated_at'] = "strftime('%Y-%m-%dT%H:%M:%fZ','now')"
    set_clause = ', '.join(
        f"{k} = {v}" if k == 'updated_at' else f"{k} = ?"
        for k in cols
    )
    values = [v for k, v in cols.items() if k != 'updated_at']
    with get_db() as conn:
        conn.execute(
            f"UPDATE workspaces SET {set_clause} WHERE id = ?",
            values + [ws_id]
        )
        row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (ws_id,)).fetchone()
        return _ws_row(row) if row else None


def delete_workspace(ws_id: int, permanent: bool = False):
    with get_db() as conn:
        if permanent:
            conn.execute("DELETE FROM workspaces WHERE id = ?", (ws_id,))
        else:
            conn.execute(
                "UPDATE workspaces SET status = 'deleted', updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
                (ws_id,)
            )


def add_document_to_workspace(ws_id: int, doc_id: int, role: str = 'document') -> dict:
    with get_db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO workspace_documents (workspace_id, doc_id, role) VALUES (?, ?, ?)",
            (ws_id, doc_id, role)
        )
        row = conn.execute(
            "SELECT * FROM workspace_documents WHERE workspace_id = ? AND doc_id = ?",
            (ws_id, doc_id)
        ).fetchone()
        return dict(row)


def remove_document_from_workspace(ws_id: int, doc_id: int):
    with get_db() as conn:
        conn.execute(
            "DELETE FROM workspace_documents WHERE workspace_id = ? AND doc_id = ?",
            (ws_id, doc_id)
        )


def get_workspace_documents(ws_id: int) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """SELECT d.*, wd.role, wd.created_at AS linked_at
               FROM workspace_documents wd
               JOIN documents d ON d.id = wd.doc_id
               WHERE wd.workspace_id = ?
               ORDER BY wd.role, wd.created_at""",
            (ws_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_document_workspaces(doc_id: int) -> list[dict]:
    """Return all workspaces a document belongs to."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT w.*, wd.role
               FROM workspace_documents wd
               JOIN workspaces w ON w.id = wd.workspace_id
               WHERE wd.doc_id = ? AND w.status != 'deleted'""",
            (doc_id,)
        ).fetchall()
        return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# GROBID Annotations CRUD
# ---------------------------------------------------------------------------

def create_grobid_annotation(doc_id: int, type: str, text: str, page: int,
                            x: float, y: float, w: float, h: float) -> int:
    """Create a GROBID annotation and return its ID."""
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO grobid_annotations (doc_id, type, text, page, x, y, w, h)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (doc_id, type, text, page, x, y, w, h)
        )
        return cursor.lastrowid


def get_grobid_annotations(doc_id: int, type_filter: str | None = None) -> list[dict]:
    """Return GROBID annotations for a document, optionally filtered by type."""
    with get_db() as conn:
        if type_filter:
            rows = conn.execute(
                """SELECT * FROM grobid_annotations
                   WHERE doc_id = ? AND type = ?
                   ORDER BY page, y""",
                (doc_id, type_filter)
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT * FROM grobid_annotations
                   WHERE doc_id = ?
                   ORDER BY page, y""",
                (doc_id,)
            ).fetchall()
        return [dict(r) for r in rows]


def save_grobid_tei_xml(doc_id: int, tei_xml: str):
    """Persist the raw TEI XML returned by Grobid against the document."""
    with get_db() as conn:
        conn.execute(
            "UPDATE documents SET grobid_tei_xml = ? WHERE id = ?",
            (tei_xml, doc_id)
        )


def get_grobid_tei_xml(doc_id: int) -> str | None:
    """Return the stored TEI XML for a document, or None."""
    with get_db() as conn:
        row = conn.execute(
            "SELECT grobid_tei_xml FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
    return row["grobid_tei_xml"] if row else None


def update_grobid_annotation_note(ann_id: int, note: str) -> bool:
    """Update the note on a single Grobid annotation."""
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE grobid_annotations SET note = ? WHERE id = ?",
            (note, ann_id)
        )
        return cur.rowcount > 0


def clear_grobid_annotations(doc_id: int) -> int:
    """Delete all GROBID annotations for a document and return count."""
    with get_db() as conn:
        cursor = conn.execute(
            "DELETE FROM grobid_annotations WHERE doc_id = ?",
            (doc_id,)
        )
        return cursor.rowcount


def get_grobid_annotation_types(doc_id: int) -> list[dict]:
    """Return distinct annotation types and counts for a document."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT type, COUNT(*) as count
               FROM grobid_annotations
               WHERE doc_id = ?
               GROUP BY type
               ORDER BY type""",
            (doc_id,)
        ).fetchall()
        return [{'type': r['type'], 'count': r['count']} for r in rows]


# ---------------------------------------------------------------------------
# Grobid Sections
# ---------------------------------------------------------------------------

def save_grobid_sections(doc_id: int, sections: list[dict]):
    """Bulk-insert Grobid sections for a document (clears existing first)."""
    with get_db() as conn:
        conn.execute("DELETE FROM grobid_sections WHERE doc_id = ?", (doc_id,))
        for s in sections:
            conn.execute(
                """INSERT INTO grobid_sections
                   (doc_id, title, body_text, page, x, y, w, h, level)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (doc_id, s.get('title', ''), s.get('body_text', ''),
                 s.get('page', 0), s.get('x', 0.0), s.get('y', 0.0),
                 s.get('w', 0.0), s.get('h', 0.0), s.get('level', 0))
            )


def get_grobid_sections(doc_id: int) -> list[dict]:
    """Return all Grobid sections for a document ordered by page and position."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM grobid_sections WHERE doc_id = ? ORDER BY page, y",
            (doc_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def update_grobid_section_note(section_id: int, note: str) -> bool:
    """Update the note on a single Grobid section."""
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE grobid_sections SET note = ? WHERE id = ?",
            (note, section_id)
        )
        return cur.rowcount > 0


def clear_grobid_sections(doc_id: int) -> int:
    """Delete all Grobid sections for a document and return count."""
    with get_db() as conn:
        cur = conn.execute("DELETE FROM grobid_sections WHERE doc_id = ?", (doc_id,))
        return cur.rowcount


# -- Internal helpers --------------------------------------------------------

def _ws_row(row) -> dict:
    d = dict(row)
    try:
        d['meta'] = json.loads(d.pop('meta_json', '{}') or '{}')
    except Exception:
        d['meta'] = {}
    return d


def _ws_with_counts(conn, row) -> dict:
    d = _ws_row(row)
    counts = conn.execute(
        """SELECT role, COUNT(*) as cnt
           FROM workspace_documents WHERE workspace_id = ? GROUP BY role""",
        (d['id'],)
    ).fetchall()
    d['document_counts'] = {r['role']: r['cnt'] for r in counts}
    d['document_count'] = sum(d['document_counts'].values())
    return d
