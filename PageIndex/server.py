import os
import sys
import json
import uuid
import time
import logging
import logging.handlers
import threading
import urllib.request
from collections import deque
from queue import Queue, Empty
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, request, jsonify, send_file, Response, g
from flask_cors import CORS

from pageindex import page_index_main
from pageindex.utils import ConfigLoader, get_page_tokens
from pageindex.agents import run_note_builder
from pageindex.domains.legal_adjudication.agents.schema_extractor import (
    load_default_schema,
    load_all_schemas,
    run_schema_extractor,
)
import db

# Load .env from the same directory as this file
_ENV_PATH = Path(__file__).parent / '.env'
load_dotenv(_ENV_PATH)

# PageIndex / litellm expects OPENAI_API_KEY — support CHATGPT_API_KEY alias
if not os.environ.get('OPENAI_API_KEY') and os.environ.get('CHATGPT_API_KEY'):
    os.environ['OPENAI_API_KEY'] = os.environ['CHATGPT_API_KEY']

app = Flask(__name__)
# Configure CORS - the after_request handler will handle CORS headers

@app.after_request
def after_request(response):
    """Ensure CORS headers are set on all responses"""
    origin = request.headers.get('Origin')
    if origin and origin.startswith('http://localhost:'):
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS, PATCH'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With, Accept, Origin, Cache-Control, Pragma'
        response.headers['Access-Control-Max-Age'] = '3600'
    return response


@app.route('/api/<path:path>', methods=['OPTIONS'])
def handle_options(path):
    """Handle OPTIONS requests for CORS preflight"""
    response = jsonify({'status': 'OK'})
    origin = request.headers.get('Origin')
    if origin and origin.startswith('http://localhost:'):
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'
        response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS, PATCH'
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With, Accept, Origin, Cache-Control, Pragma'
        response.headers['Access-Control-Max-Age'] = '3600'
    return response


# ---------------------------------------------------------------------------
# Real-time log infrastructure
# ---------------------------------------------------------------------------

_log_buffer: deque = deque(maxlen=500)
_log_lock = threading.Lock()
_log_subscribers: list = []


def _push_log(level: str, message: str):
    message = message.strip()
    if not message:
        return
    entry = {
        'id': int(time.time() * 1000),
        'ts': datetime.now().strftime('%H:%M:%S.%f')[:-3],
        'level': level,   # debug | info | warn | error
        'msg': message,
    }
    with _log_lock:
        _log_buffer.append(entry)
        dead = []
        for q in _log_subscribers:
            try:
                q.put_nowait(entry)
            except Exception:
                dead.append(q)
        for q in dead:
            _log_subscribers.remove(q)


def _webhook_url() -> str:
    """Return the webhook URL from env var or config.yaml (env takes priority)."""
    from_env = os.environ.get('WEBHOOK_URL', '').strip()
    if from_env:
        return from_env
    try:
        import yaml
        cfg_path = Path(__file__).parent / 'pageindex' / 'config.yaml'
        with open(cfg_path) as f:
            return yaml.safe_load(f).get('monitoring', {}).get('webhook_url', '').strip()
    except Exception:
        return ''


def _fire_webhook(level: str, message: str, ts: str) -> None:
    """POST an error alert to the configured webhook in a background thread."""
    url = _webhook_url()
    if not url:
        return

    def _send():
        try:
            payload: dict = {
                "level":   level,
                "message": message,
                "ts":      ts,
                "source":  "pageindex",
            }
            if "hooks.slack.com" in url or "slack.com/services" in url:
                payload["text"] = f"[{level.upper()}] {message}"
            if "discord.com/api/webhooks" in url:
                payload["content"] = f"[{level.upper()}] {message}"
            body = json.dumps(payload).encode()
            req  = urllib.request.Request(
                url, data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5):
                pass
        except Exception:
            pass  # webhook failures must never crash the app

    threading.Thread(target=_send, daemon=True).start()


class _MemHandler(logging.Handler):
    _MAP = {logging.DEBUG: 'debug', logging.INFO: 'info',
            logging.WARNING: 'warn', logging.ERROR: 'error',
            logging.CRITICAL: 'error'}
    # Werkzeug request lines to suppress (noisy polling paths)
    _QUIET = ('/api/logs', '/health', '/api/documents/')
    # Werkzeug startup banners already captured via stdout — skip logger copy
    _WERKZEUG_SKIP = ('WARNING: This is a development server', 'Press CTRL+C')

    def emit(self, record):
        try:
            msg = record.getMessage()
            if record.name == 'werkzeug':
                # Drop noisy polling HTTP lines
                if any(q in msg for q in self._QUIET):
                    return
                # Drop startup banners (already captured by _StdoutCapture)
                if any(s in msg for s in self._WERKZEUG_SKIP):
                    return
            level = self._MAP.get(record.levelno, 'info')
            ts    = datetime.now().strftime('%H:%M:%S.%f')[:-3]
            _push_log(level, self.format(record))
            if level == 'error':
                _fire_webhook(level, self.format(record), ts)
        except Exception:
            pass


class _StdoutCapture:
    """Tee print() calls to terminal + log buffer."""
    def __init__(self, original, level):
        self._orig = original
        self._level = level

    def write(self, text):
        self._orig.write(text)
        stripped = text.strip()
        if stripped:
            _push_log(self._level, stripped)

    def flush(self):
        self._orig.flush()

    def __getattr__(self, name):
        return getattr(self._orig, name)


def _setup_logging():
    fmt = logging.Formatter('%(asctime)s %(levelname)-8s %(name)s: %(message)s',
                            datefmt='%Y-%m-%d %H:%M:%S')
    mem_fmt = logging.Formatter('%(name)s: %(message)s')

    mem_handler = _MemHandler()
    mem_handler.setFormatter(mem_fmt)

    # Attach handlers ONLY to root — child loggers propagate up
    root = logging.getLogger()
    root.addHandler(mem_handler)
    root.setLevel(logging.DEBUG)

    # Rotating file handler — reads path/size/backups from config.yaml
    try:
        import yaml
        cfg_path = Path(__file__).parent / 'pageindex' / 'config.yaml'
        with open(cfg_path) as f:
            mon_cfg = yaml.safe_load(f).get('monitoring', {})
        log_file_rel = mon_cfg.get('log_file', 'logs/server.log').strip()
        if log_file_rel:
            log_file = (Path(__file__).parent / log_file_rel).resolve()
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=int(mon_cfg.get('log_file_max_bytes', 10 * 1024 * 1024)),
                backupCount=int(mon_cfg.get('log_file_backup_count', 5)),
                encoding='utf-8',
            )
            file_handler.setFormatter(fmt)
            root.addHandler(file_handler)
    except Exception as exc:
        # Log file setup failures are non-fatal
        mem_handler.emit(logging.LogRecord(
            'server', logging.WARNING, '', 0,
            f'File log setup failed: {exc}', (), None,
        ))

    # Ensure named loggers propagate (default) and have no level filter
    for name in ('werkzeug', 'pageindex', 'db'):
        lg = logging.getLogger(name)
        lg.setLevel(logging.DEBUG)
        lg.propagate = True   # let root handler catch it (no duplicate handler)

    sys.stdout = _StdoutCapture(sys.stdout, 'info')
    sys.stderr = _StdoutCapture(sys.stderr, 'error')


# ---------------------------------------------------------------------------
# Request / response logging hooks
# ---------------------------------------------------------------------------

# Paths too noisy to log on every hit
_SKIP_LOG_PATHS = {'/api/logs/stream', '/api/logs', '/health', '/api/metrics'}
_SKIP_LOG_PREFIXES = ('/api/documents/', )   # /status polling & file serve


def _should_log_request(path: str, method: str) -> bool:
    if path in _SKIP_LOG_PATHS:
        return False
    # Skip status polls and file serves but keep mutations
    if method == 'GET' and any(
        path.startswith(p) and (path.endswith('/status') or path.endswith('/file'))
        for p in _SKIP_LOG_PREFIXES
    ):
        return False
    return True


@app.before_request
def _before():
    g._t0 = time.perf_counter()
    path = request.path
    if not _should_log_request(path, request.method):
        return
    qs = f'?{request.query_string.decode()}' if request.query_string else ''
    content_type = request.content_type or ''
    if 'multipart' in content_type:
        body_hint = f'multipart [{request.content_length or 0} bytes]'
    elif 'json' in content_type:
        try:
            body_hint = json.dumps(request.get_json(silent=True, force=True))
        except Exception:
            body_hint = '<unparseable>'
    else:
        body_hint = ''
    detail = f' · {body_hint}' if body_hint else ''
    _push_log('debug', f'-> {request.method} {path}{qs}{detail}')


@app.after_request
def _after(response):
    if not hasattr(g, '_t0'):
        return response
    path = request.path
    if not _should_log_request(path, request.method):
        return response
    ms = (time.perf_counter() - g._t0) * 1000
    lvl = 'error' if response.status_code >= 500 else \
          'warn'  if response.status_code >= 400 else 'info'
    _push_log(lvl, f'<- {response.status_code} {request.method} {path} ({ms:.0f}ms)')
    return response


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _utcnow():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'


def _get_max_page(nodes):
    mx = 0
    for n in nodes:
        if (n.get('end_index') or 0) > mx:
            mx = n['end_index']
        if n.get('nodes'):
            mx = max(mx, _get_max_page(n['nodes']))
    return mx


def _count_and_depth(nodes, depth=0):
    count = len(nodes)
    max_d = depth
    for n in nodes:
        children = n.get('nodes', [])
        if children:
            c, d = _count_and_depth(children, depth + 1)
            count += c
            max_d = max(max_d, d)
    return count, max_d


# ---------------------------------------------------------------------------
# Background PDF processing + cancellation
# ---------------------------------------------------------------------------

_cancel_flags: dict = {}   # doc_id -> threading.Event (set = cancel requested)
_cancel_lock = threading.Lock()


def _is_cancelled(doc_id: int) -> bool:
    with _cancel_lock:
        flag = _cancel_flags.get(doc_id)
    return flag is not None and flag.is_set()


def _register_cancel_flag(doc_id: int) -> threading.Event:
    flag = threading.Event()
    with _cancel_lock:
        _cancel_flags[doc_id] = flag
    return flag


def _clear_cancel_flag(doc_id: int):
    with _cancel_lock:
        _cancel_flags.pop(doc_id, None)


def _request_cancel(doc_id: int):
    """Signal any in-flight processing thread for doc_id to stop. Safe to call even if no thread is running."""
    with _cancel_lock:
        flag = _cancel_flags.get(doc_id)
        if flag is not None:
            flag.set()


def process_document(doc_id: int, file_path: str):
    t_start = time.perf_counter()
    filename = Path(file_path).name
    flag = _register_cancel_flag(doc_id)
    try:
        _push_log('info', f'[doc:{doc_id}] Processing started — "{filename}"')
        db.update_document_status(doc_id, 'processing')

        _push_log('debug', f'[doc:{doc_id}] Loading PageIndex config...')
        opt = ConfigLoader().load({})
        _push_log('debug', f'[doc:{doc_id}] Config: model={opt.model}  '
                            f'toc_check={opt.toc_check_page_num}  '
                            f'max_pages_per_node={opt.max_page_num_each_node}')

        # Step 1: Detect scan + extract page texts
        from pageindex.ocr import is_image_based, extract_pages as ocr_extract_pages
        _scanned = False
        try:
            _scanned = is_image_based(file_path)
        except Exception:
            pass

        if _scanned:
            _push_log('info', f'[doc:{doc_id}] Scanned PDF detected — running OCR...')
            db.update_document_scan_status(doc_id, True, 'running')
            try:
                page_list = ocr_extract_pages(file_path)
                db.update_document_scan_status(doc_id, True, 'done')
                _push_log('info', f'[doc:{doc_id}] OCR complete — {len(page_list)} pages extracted')
            except Exception as ocr_err:
                db.update_document_scan_status(doc_id, True, 'failed')
                _push_log('error', f'[doc:{doc_id}] OCR failed: {ocr_err} — falling back to empty text')
                page_list = [('', 0)] * (db.get_document(doc_id).get('page_count') or 1)
        else:
            _push_log('debug', f'[doc:{doc_id}] Native text PDF — standard extraction')
            db.update_document_scan_status(doc_id, False, None)
            page_list = get_page_tokens(file_path)

        _push_log('info', f'[doc:{doc_id}] Running PageIndex on "{filename}"...')
        t_pi = time.perf_counter()
        result = page_index_main(file_path, opt, page_list=page_list)
        pi_ms = (time.perf_counter() - t_pi) * 1000
        _push_log('info', f'[doc:{doc_id}] PageIndex finished in {pi_ms:.0f}ms')

        # Check if cancelled while LLM was running — discard result
        if flag.is_set():
            _push_log('info', f'[doc:{doc_id}] Cancelled — discarding result, reverting to pending')
            db.update_document_status(doc_id, 'pending')
            return

        structure = result.get('structure', [])
        doc_name = result.get('doc_name', '')
        description = result.get('doc_description', '')
        if not description and structure:
            description = structure[0].get('summary', '')

        node_count, depth = _count_and_depth(structure)
        page_count = _get_max_page(structure)
        _push_log('debug', f'[doc:{doc_id}] Tree stats: {node_count} nodes, '
                            f'depth={depth}, pages=1-{page_count}')

        _push_log('debug', f'[doc:{doc_id}] Serialising tree JSON...')
        tree_json_str = json.dumps(result)
        json_kb = len(tree_json_str) // 1024
        _push_log('debug', f'[doc:{doc_id}] Tree JSON size: {json_kb} KB')

        _push_log('debug', f'[doc:{doc_id}] Saving tree to database...')
        tree_id = db.save_tree(doc_id, tree_json_str, node_count, depth, doc_name, description)
        _push_log('debug', f'[doc:{doc_id}] Tree saved — tree_id={tree_id}')

        _push_log('debug', f'[doc:{doc_id}] Flattening {node_count} nodes into tree_nodes + FTS5...')
        db.flatten_and_insert_nodes(doc_id, tree_id, structure)
        _push_log('debug', f'[doc:{doc_id}] FTS5 index updated')

        db.re_anchor_annotations(doc_id)
        _push_log('debug', f'[doc:{doc_id}] Annotations re-anchored')

        sidecar = str(file_path).replace('.pdf', '_structure.json')
        with open(sidecar, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        _push_log('debug', f'[doc:{doc_id}] Sidecar JSON written -> {Path(sidecar).name}')

        db.update_document_status(doc_id, 'done', page_count=page_count, processed_at=_utcnow())
        db.cache_put(doc_id, result)

        # Store extracted page texts
        _push_log('debug', f'[doc:{doc_id}] Storing page texts ({len(page_list)} pages)...')
        db.save_page_texts(doc_id, [text for text, _ in page_list])
        _push_log('debug', f'[doc:{doc_id}] Page texts stored')

        total_ms = (time.perf_counter() - t_start) * 1000
        _push_log('info', f'[doc:{doc_id}] Done — {node_count} nodes · '
                           f'{page_count} pages · depth {depth} · {total_ms:.0f}ms total')

    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        if not flag.is_set():
            db.update_document_status(doc_id, 'failed', error_message=str(e))
            _push_log('error', f'[doc:{doc_id}] Failed — {e}')
            _push_log('error', f'[doc:{doc_id}] Traceback:\n{tb}')
        else:
            _push_log('info', f'[doc:{doc_id}] Cancelled (exception during cancel) — reverting to pending')
            db.update_document_status(doc_id, 'pending')
    finally:
        _clear_cancel_flag(doc_id)


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.route('/health', methods=['HEAD', 'GET'])
def health():
    return jsonify({'status': 'ok'}), 200


# ---------------------------------------------------------------------------
# Folders
# ---------------------------------------------------------------------------

@app.route('/api/folders', methods=['GET'])
def list_folders():
    folders = db.get_folders()
    _push_log('debug', f'[folders] Listed {len(folders)} folder(s)')
    return jsonify({'folders': folders})


@app.route('/api/folders', methods=['POST'])
def create_folder():
    data = request.get_json(force=True)
    name = (data.get('name') or '').strip()
    parent_id = data.get('parent_id')
    if not name:
        _push_log('warn', '[folders] Create failed — name is required')
        return jsonify({'error': 'name is required'}), 400
    folder = db.create_folder(name, parent_id)
    parent_hint = f' (parent={parent_id})' if parent_id else ''
    _push_log('info', f'[folders] Created folder "{name}" -> id={folder["id"]}{parent_hint}')
    return jsonify(folder), 201


@app.route('/api/folders/<int:folder_id>', methods=['PATCH'])
def rename_folder(folder_id):
    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'name required'}), 400
    with db.get_db() as conn:
        conn.execute('UPDATE folders SET name = ? WHERE id = ?', (name, folder_id))
        row = conn.execute('SELECT * FROM folders WHERE id = ?', (folder_id,)).fetchone()
    if not row:
        return jsonify({'error': 'Not found'}), 404
    _push_log('info', f'[folders] Renamed folder {folder_id} → "{name}"')
    return jsonify(dict(row))


@app.route('/api/folders/<int:folder_id>', methods=['DELETE'])
def delete_folder(folder_id):
    _push_log('info', f'[folders] Deleting folder id={folder_id} (docs moved to root via SET NULL)')
    db.delete_folder(folder_id)
    _push_log('info', f'[folders] Folder id={folder_id} deleted')
    return '', 204


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------

@app.route('/api/documents', methods=['GET'])
def list_documents():
    folder_id = request.args.get('folder_id', type=int)
    docs = db.get_documents(folder_id)
    scope = f'folder={folder_id}' if folder_id else 'all folders'
    _push_log('debug', f'[documents] Listed {len(docs)} document(s) [{scope}]')
    return jsonify({'documents': docs})


@app.route('/api/documents/<int:doc_id>', methods=['GET'])
def get_document(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        _push_log('warn', f'[documents] GET doc:{doc_id} — not found')
        return jsonify({'error': 'Not found'}), 404

    _push_log('debug', f'[documents] Fetching doc:{doc_id} '
                        f'"{doc["original_filename"]}" [status={doc["status"]}]')

    if doc['status'] == 'done':
        tree = db.cache_get(doc_id)
        if tree is not None:
            _push_log('debug', f'[documents] doc:{doc_id} tree served from LRU cache')
        else:
            _push_log('debug', f'[documents] doc:{doc_id} cache miss — loading tree from DB')
            row = db.get_tree(doc_id)
            if row:
                tree = json.loads(row['tree_json'])
                db.cache_put(doc_id, tree)
                _push_log('debug', f'[documents] doc:{doc_id} tree loaded from DB '
                                    f'({row["node_count"]} nodes) and cached')
            else:
                _push_log('warn', f'[documents] doc:{doc_id} status=done but no tree found in DB')
        doc['tree'] = tree
    else:
        doc['tree'] = None
        _push_log('debug', f'[documents] doc:{doc_id} tree skipped [status={doc["status"]}]')

    return jsonify(doc)


@app.route('/api/documents/<int:doc_id>/status', methods=['GET'])
def get_document_status(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404
    analysis_row = db.get_document_analysis(doc_id)
    return jsonify({
        'id': doc_id,
        'status': doc['status'],
        'page_count': doc['page_count'],
        'error_message': doc['error_message'],
        'processed_at': doc['processed_at'],
        'notes_status': doc.get('notes_status', 'pending'),
        'analysis_status': analysis_row.get('analysis_status', 'pending') if analysis_row else 'pending',
    })


@app.route('/api/documents/upload', methods=['POST'])
def upload_document():
    if 'pdf' not in request.files:
        _push_log('warn', '[upload] Request missing PDF file field')
        return jsonify({'error': 'No PDF file provided'}), 400

    pdf_file = request.files['pdf']
    if not pdf_file.filename.lower().endswith('.pdf'):
        _push_log('warn', f'[upload] Rejected "{pdf_file.filename}" — not a PDF')
        return jsonify({'error': 'File must be a PDF'}), 400

    folder_id = request.form.get('folder_id', type=int)
    _push_log('info', f'[upload] Receiving "{pdf_file.filename}" '
                       f'[folder={folder_id or "root"}]')

    dest_dir = Path(db.UPLOADS_ROOT) / str(folder_id if folder_id is not None else 'root')
    dest_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4()}.pdf"
    file_path = dest_dir / stored_name

    _push_log('debug', f'[upload] Writing to disk: {file_path}')
    pdf_file.save(str(file_path))
    file_size = file_path.stat().st_size

    _push_log('debug', f'[upload] File saved — {file_size // 1024} KB '
                        f'at {file_path.name}')

    page_count = None
    try:
        import fitz
        with fitz.open(str(file_path)) as _pdf:
            page_count = len(_pdf)
        _push_log('debug', f'[upload] PDF has {page_count} pages')
    except Exception:
        pass

    doc = db.create_document(
        folder_id=folder_id,
        original_filename=pdf_file.filename,
        stored_filename=stored_name,
        file_path=str(file_path),
        file_size=file_size,
        page_count=page_count,
    )
    _push_log('info', f'[upload] Registered "{pdf_file.filename}" as doc:{doc["id"]} '
                       f'({file_size // 1024} KB) — ready for processing')
    return jsonify({'id': doc['id'], 'status': 'pending',
                    'original_filename': pdf_file.filename,
                    'folder_id': folder_id}), 202


@app.route('/api/documents/<int:doc_id>/process', methods=['POST'])
def trigger_processing(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        _push_log('warn', f'[process] Trigger for unknown doc:{doc_id}')
        return jsonify({'error': 'Not found'}), 404
    if doc['status'] == 'processing':
        _push_log('warn', f'[process] doc:{doc_id} already processing — ignoring duplicate trigger')
        return jsonify({'error': 'Already processing'}), 409
    _push_log('info', f'[process] Manual trigger received for doc:{doc_id} '
                       f'"{doc["original_filename"]}" [was: {doc["status"]}]')
    threading.Thread(
        target=process_document,
        args=(doc_id, doc['file_path']),
        daemon=True,
    ).start()
    _push_log('debug', f'[process] Background thread spawned for doc:{doc_id}')
    return jsonify({'id': doc_id, 'status': 'processing'}), 202


@app.route('/api/documents/<int:doc_id>/process', methods=['DELETE'])
def cancel_processing(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404
    if doc['status'] not in ('processing', 'parsing', 'structuring'):
        _push_log('warn', f'[cancel] doc:{doc_id} is not processing (status={doc["status"]}) — ignoring')
        return jsonify({'error': 'Not processing'}), 409
    _push_log('info', f'[cancel] Cancel requested for doc:{doc_id} "{doc["original_filename"]}"')
    with _cancel_lock:
        flag = _cancel_flags.get(doc_id)
    if flag:
        flag.set()
        _push_log('info', f'[cancel] Cancel flag set for doc:{doc_id} — will revert after current LLM call')
    else:
        revert = 'parsed' if doc['status'] == 'structuring' else 'pending'
        db.update_document_status(doc_id, revert)
        _push_log('info', f'[cancel] doc:{doc_id} reverted to {revert} directly (no active flag)')
    return jsonify({'id': doc_id, 'status': 'pending'}), 200


# ---------------------------------------------------------------------------
# Step-based processing: /run/parse  and  /run/structure
# ---------------------------------------------------------------------------

def _parse_document(doc_id: int, file_path: str):
    """Step 1: Extract page texts (OCR or native). Sets status -> 'parsed'."""
    t_start = time.perf_counter()
    filename = Path(file_path).name
    try:
        _push_log('info', f'[doc:{doc_id}] Parse started — "{filename}"')
        db.update_document_status(doc_id, 'parsing')

        from pageindex.ocr import is_image_based, extract_pages as ocr_extract_pages
        _scanned = False
        try:
            _scanned = is_image_based(file_path)
        except Exception:
            pass

        if _scanned:
            _push_log('info', f'[doc:{doc_id}] Scanned PDF — running OCR...')
            db.update_document_scan_status(doc_id, True, 'running')
            try:
                page_list = ocr_extract_pages(file_path)
                db.update_document_scan_status(doc_id, True, 'done')
                _push_log('info', f'[doc:{doc_id}] OCR complete — {len(page_list)} pages')
            except Exception as ocr_err:
                db.update_document_scan_status(doc_id, True, 'failed')
                _push_log('error', f'[doc:{doc_id}] OCR failed: {ocr_err}')
                page_list = [('', 0)] * (db.get_document(doc_id).get('page_count') or 1)
        else:
            _push_log('debug', f'[doc:{doc_id}] Native PDF — text extraction')
            db.update_document_scan_status(doc_id, False, None)
            page_list = get_page_tokens(file_path)

        db.save_page_texts(doc_id, [text for text, _ in page_list])
        ms = (time.perf_counter() - t_start) * 1000
        _push_log('info', f'[doc:{doc_id}] Parse done — {len(page_list)} pages in {ms:.0f}ms')
        db.update_document_status(doc_id, 'parsed')
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        db.update_document_status(doc_id, 'failed', error_message=str(e))
        _push_log('error', f'[doc:{doc_id}] Parse failed — {e}\n{tb}')


def _structure_document(doc_id: int, file_path: str):
    """Step 2: Build LLM tree index using pre-extracted page texts. Sets status -> 'done'."""
    t_start = time.perf_counter()
    filename = Path(file_path).name
    flag = _register_cancel_flag(doc_id)
    try:
        _push_log('info', f'[doc:{doc_id}] Structure started — "{filename}"')
        db.update_document_status(doc_id, 'structuring')

        # Load pre-extracted page texts from DB
        import litellm as _litellm
        with db.get_db() as conn:
            rows = conn.execute(
                "SELECT page_num, text FROM document_pages WHERE doc_id = ? ORDER BY page_num",
                (doc_id,)
            ).fetchall()

        if rows:
            page_list = [
                (row['text'] or '', _litellm.token_counter(model='gpt-3.5-turbo', text=row['text'] or ''))
                for row in rows
            ]
            _push_log('info', f'[doc:{doc_id}] Loaded {len(page_list)} pages from DB')
        else:
            _push_log('warn', f'[doc:{doc_id}] No stored pages — extracting from PDF')
            page_list = get_page_tokens(file_path)

        _push_log('info', f'[doc:{doc_id}] Running PageIndex on "{filename}"...')
        opt = ConfigLoader().load({})
        t_pi = time.perf_counter()
        result = page_index_main(file_path, opt, page_list=page_list)
        pi_ms = (time.perf_counter() - t_pi) * 1000
        _push_log('info', f'[doc:{doc_id}] PageIndex finished in {pi_ms:.0f}ms')

        if flag.is_set():
            _push_log('info', f'[doc:{doc_id}] Cancelled — reverting to parsed')
            db.update_document_status(doc_id, 'parsed')
            return

        if not db.get_document(doc_id):
            _push_log('info', f'[doc:{doc_id}] Document deleted while structuring — discarding results')
            return

        structure = result.get('structure', [])
        doc_name = result.get('doc_name', '')
        description = result.get('doc_description', '')
        if not description and structure:
            description = structure[0].get('summary', '')

        node_count, depth = _count_and_depth(structure)
        page_count = _get_max_page(structure)

        tree_json_str = json.dumps(result)
        tree_id = db.save_tree(doc_id, tree_json_str, node_count, depth, doc_name, description)
        db.flatten_and_insert_nodes(doc_id, tree_id, structure)
        db.re_anchor_annotations(doc_id)

        sidecar = str(file_path).replace('.pdf', '_structure.json')
        with open(sidecar, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)

        db.update_document_status(doc_id, 'done', page_count=page_count, processed_at=_utcnow())
        db.cache_put(doc_id, result)

        total_ms = (time.perf_counter() - t_start) * 1000
        _push_log('info', f'[doc:{doc_id}] Structure done — {node_count} nodes · '
                           f'{page_count} pages · depth {depth} · {total_ms:.0f}ms total')
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        if not flag.is_set():
            db.update_document_status(doc_id, 'failed', error_message=str(e))
            _push_log('error', f'[doc:{doc_id}] Structure failed — {e}\n{tb}')
        else:
            db.update_document_status(doc_id, 'parsed')
            _push_log('info', f'[doc:{doc_id}] Cancelled during exception — reverted to parsed')
    finally:
        _clear_cancel_flag(doc_id)


@app.route('/api/documents/<int:doc_id>/run/parse', methods=['POST'])
def run_parse(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404
    if doc['status'] not in ('pending', 'failed'):
        return jsonify({'error': f'Cannot parse from status: {doc["status"]}'}), 409
    _push_log('info', f'[parse] Triggered for doc:{doc_id} "{doc["original_filename"]}"')
    threading.Thread(target=_parse_document, args=(doc_id, doc['file_path']), daemon=True).start()
    return jsonify({'id': doc_id, 'status': 'parsing'}), 202


@app.route('/api/documents/<int:doc_id>/run/structure', methods=['POST'])
def run_structure(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404
    if doc['status'] not in ('parsed', 'failed'):
        return jsonify({'error': f'Cannot structure from status: {doc["status"]}'}), 409
    _push_log('info', f'[structure] Triggered for doc:{doc_id} "{doc["original_filename"]}"')
    threading.Thread(target=_structure_document, args=(doc_id, doc['file_path']), daemon=True).start()
    return jsonify({'id': doc_id, 'status': 'structuring'}), 202


@app.route('/api/documents/<int:doc_id>/file', methods=['GET'])
def serve_document_file(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404
    fp = Path(doc['file_path'])
    if not fp.exists():
        _push_log('error', f'[file] doc:{doc_id} — file missing on disk: {fp}')
        return jsonify({'error': 'File not found on disk'}), 404
    _push_log('debug', f'[file] Serving doc:{doc_id} "{doc["original_filename"]}" '
                        f'({fp.stat().st_size // 1024} KB)')
    return send_file(str(fp), mimetype='application/pdf',
                     as_attachment=False,
                     download_name=doc['original_filename'])


def _raw_text_to_blocks(raw: str) -> list:
    """Split raw page text into display blocks with lightweight header detection."""
    import re
    normalised = re.sub(r'\n[ \t]+\n', '\n\n', raw)
    normalised = re.sub(r'\n{3,}', '\n\n', normalised)
    paragraphs = normalised.split('\n\n')
    blocks = []
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        words = para.split()
        capitalised = sum(1 for w in words if w and w[0].isupper())
        is_header = (
            len(para) <= 120
            and para[-1] not in '.,:;?!'
            and len(words) <= 15
            and capitalised / max(len(words), 1) >= 0.6
        )
        blocks.append({'text': para, 'is_header': is_header})
    return blocks


@app.route('/api/documents/<int:doc_id>/text', methods=['GET'])
def get_document_text(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404

    page_param = request.args.get('page', '1')

    # All-pages mode: used by the continuous-scroll text panel
    if page_param == 'all':
        with db.get_db() as conn:
            rows = conn.execute(
                "SELECT page_num, text FROM document_pages WHERE doc_id = ? ORDER BY page_num",
                (doc_id,),
            ).fetchall()
        if rows:
            pages = []
            total_words = 0
            for row in rows:
                blocks = _raw_text_to_blocks(row['text'])
                full = '\n\n'.join(b['text'] for b in blocks)
                wc = len(full.split())
                total_words += wc
                pages.append({
                    'page': row['page_num'],
                    'blocks': blocks,
                    'word_count': wc,
                    'char_count': len(full),
                })
            return jsonify({
                'pages': pages,
                'total_pages': len(pages),
                'total_words': total_words,
                'source': 'db',
            })
        # Fallback to live extraction
        fp = Path(doc['file_path'])
        if not fp.exists():
            return jsonify({'error': 'File not found on disk'}), 404
        try:
            page_list = get_page_tokens(str(fp))
            pages = []
            total_words = 0
            for i, entry in enumerate(page_list):
                raw = entry[0] if isinstance(entry, (list, tuple)) else entry
                blocks = _raw_text_to_blocks(raw)
                full = '\n\n'.join(b['text'] for b in blocks)
                wc = len(full.split())
                total_words += wc
                pages.append({
                    'page': i + 1,
                    'blocks': blocks,
                    'word_count': wc,
                    'char_count': len(full),
                })
            return jsonify({
                'pages': pages,
                'total_pages': len(pages),
                'total_words': total_words,
                'source': 'live',
            })
        except Exception as e:
            _push_log('error', f'[text] doc:{doc_id} all-pages — {e}')
            return jsonify({'error': str(e)}), 500

    # Single-page mode
    page_num = int(page_param) if page_param.isdigit() else 1

    stored = db.get_page_text(doc_id, page_num)
    if stored is not None:
        blocks = _raw_text_to_blocks(stored['text'])
        full = '\n\n'.join(b['text'] for b in blocks)
        return jsonify({
            'page': page_num,
            'total_pages': stored['total_pages'],
            'blocks': blocks,
            'word_count': len(full.split()),
            'char_count': len(full),
            'source': 'db',
        })

    # Fallback: live extraction
    fp = Path(doc['file_path'])
    if not fp.exists():
        return jsonify({'error': 'File not found on disk'}), 404

    try:
        page_list = get_page_tokens(str(fp))
        total = len(page_list)
        page_num = max(1, min(page_num, total))
        entry = page_list[page_num - 1]
        raw = entry[0] if isinstance(entry, (list, tuple)) else entry
        blocks = _raw_text_to_blocks(raw)
        full = '\n\n'.join(b['text'] for b in blocks)
        return jsonify({
            'page': page_num,
            'total_pages': total,
            'blocks': blocks,
            'word_count': len(full.split()),
            'char_count': len(full),
            'source': 'live',
        })
    except Exception as e:
        _push_log('error', f'[text] doc:{doc_id} page:{page_num} — {e}')
        return jsonify({'error': str(e)}), 500


# ---------------------------------------------------------------------------
# Annotations
# ---------------------------------------------------------------------------

@app.route('/api/documents/<int:doc_id>/annotations', methods=['GET'])
def list_annotations(doc_id):
    if not db.get_document(doc_id):
        return jsonify({'error': 'Not found'}), 404
    anns = db.get_annotations(doc_id)
    return jsonify({'annotations': anns})


@app.route('/api/documents/<int:doc_id>/annotations', methods=['POST'])
def create_annotation(doc_id):
    if not db.get_document(doc_id):
        return jsonify({'error': 'Not found'}), 404
    data = request.get_json(force=True)
    node_id = (data.get('node_id') or '').strip()
    anchor_page = data.get('anchor_page')
    if not node_id:
        return jsonify({'error': 'node_id required'}), 400
    if not anchor_page:
        return jsonify({'error': 'anchor_page required'}), 400
    ann = db.save_annotation(
        doc_id,
        node_id,
        int(anchor_page),
        data.get('anchor_title', ''),
        data.get('anchor_path', ''),
        (data.get('body') or '').strip(),
    )
    return jsonify(ann), 201


@app.route('/api/annotations/<int:ann_id>', methods=['DELETE'])
def delete_annotation(ann_id):
    db.delete_annotation(ann_id)
    return '', 204


@app.route('/api/documents/<int:doc_id>/highlights', methods=['POST'])
def create_highlight(doc_id):
    if not db.get_document(doc_id):
        return jsonify({'error': 'Not found'}), 404
    data = request.get_json(force=True)
    page = data.get('page')
    selected_text = (data.get('selected_text') or '').strip()
    color = data.get('color', 'yellow')
    rect_json = data.get('rect_json', '[]')
    if not page or not selected_text:
        return jsonify({'error': 'page and selected_text required'}), 400
    ann = db.save_highlight_annotation(doc_id, int(page), selected_text, color, rect_json)
    return jsonify(ann), 201


@app.route('/api/documents/<int:doc_id>/pins', methods=['POST'])
def create_pin(doc_id):
    if not db.get_document(doc_id):
        return jsonify({'error': 'Not found'}), 404
    data = request.get_json(force=True)
    page = data.get('page')
    body = (data.get('body') or '').strip()
    x_pct = data.get('x_pct', 0.5)
    y_pct = data.get('y_pct', 0.5)
    if not page:
        return jsonify({'error': 'page required'}), 400
    ann = db.save_pin_annotation(doc_id, int(page), body, float(x_pct), float(y_pct))
    return jsonify(ann), 201


# ---------------------------------------------------------------------------
# Note Builder Agent
# ---------------------------------------------------------------------------

def _run_note_builder_thread(doc_id: int, model: str):
    """Background thread: run Note Builder Agent and persist results."""
    try:
        _push_log('info', f'[note_builder] doc:{doc_id} Starting Note Builder Agent')
        db.update_notes_status(doc_id, 'generating')

        document_text = db.get_all_page_texts(doc_id)
        if not document_text:
            _push_log('warn', f'[note_builder] doc:{doc_id} — no page text found, cannot generate notes')
            db.update_notes_status(doc_id, 'failed')
            return

        result = run_note_builder(model=model, document_text=document_text)

        notes = [
            {
                'node_id':      n.node_id or f'page-{n.page_index}',
                'anchor_page':  n.page_index,
                'anchor_title': n.anchor_title or '',
                'anchor_path':  '',
                'body':         n.body,
                'note_type':    n.note_type,
                'severity':     n.severity,
            }
            for n in result.notes
        ]
        db.save_agent_notes(doc_id, notes)
        db.update_notes_status(doc_id, 'done')
        _push_log('info', f'[note_builder] doc:{doc_id} Done — {len(notes)} notes generated')

    except Exception as e:
        _push_log('error', f'[note_builder] doc:{doc_id} — Error: {e}')
        db.update_notes_status(doc_id, 'failed')


@app.route('/api/documents/<int:doc_id>/generate_notes', methods=['POST'])
def generate_notes(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404
    if doc['status'] != 'done':
        return jsonify({'error': 'Document not yet indexed'}), 409
    if doc.get('notes_status') == 'generating':
        return jsonify({'error': 'Already generating'}), 409

    data = request.get_json(force=True) or {}
    model = data.get('model') or 'gpt-4o-2024-11-20'

    _push_log('info', f'[note_builder] doc:{doc_id} — Note generation requested (model={model})')
    threading.Thread(
        target=_run_note_builder_thread,
        args=(doc_id, model),
        daemon=True,
    ).start()
    return jsonify({'status': 'generating'}), 202


# ---------------------------------------------------------------------------
# Document Analysis (4 specialised passes)
# ---------------------------------------------------------------------------

def _run_document_analysis_thread(doc_id: int, model: str):
    """Background thread: run 4-pass document analysis and persist results."""
    from concurrent.futures import ThreadPoolExecutor
    from pageindex.agents import (
        run_facts_extractor, run_citations_extractor,
        run_issues_extractor, run_prayers_extractor,
    )

    try:
        _push_log('info', f'[analysis] doc:{doc_id} Starting document analysis (4 passes)')
        db.update_analysis_status(doc_id, 'running')

        doc_text = db.get_all_page_texts(doc_id)
        if not doc_text.strip():
            raise ValueError("No page text available — document may not be fully indexed yet")

        _push_log('info', f'[analysis] doc:{doc_id} Pass 1+2: Facts + Citations (parallel)')
        facts_result = citations_result = None

        def _run_facts():
            return run_facts_extractor(model=model, document_text=doc_text)

        def _run_citations():
            return run_citations_extractor(model=model, document_text=doc_text)

        with ThreadPoolExecutor(max_workers=2) as pool:
            f_facts = pool.submit(_run_facts)
            f_citations = pool.submit(_run_citations)
            facts_result = f_facts.result()
            citations_result = f_citations.result()

        _push_log('info', f'[analysis] doc:{doc_id} Pass 1 done: {len(facts_result.facts)} facts | Pass 2 done: {len(citations_result.citations)} citations')

        _push_log('info', f'[analysis] doc:{doc_id} Pass 3: Issues')
        issues_result = run_issues_extractor(
            model=model,
            document_text=doc_text,
            facts=[f.model_dump() for f in facts_result.facts],
            citations=[c.model_dump() for c in citations_result.citations],
        )
        _push_log('info', f'[analysis] doc:{doc_id} Pass 3 done: {len(issues_result.issues)} issues')

        _push_log('info', f'[analysis] doc:{doc_id} Pass 4: Prayers')
        prayers_result = run_prayers_extractor(
            model=model,
            document_text=doc_text,
            issues=[i.model_dump() for i in issues_result.issues],
        )
        _push_log('info', f'[analysis] doc:{doc_id} Pass 4 done: {len(prayers_result.prayers)} prayers')

        db.save_document_analysis(
            doc_id,
            facts_json=facts_result.model_dump_json(),
            citations_json=citations_result.model_dump_json(),
            issues_json=issues_result.model_dump_json(),
            prayers_json=prayers_result.model_dump_json(),
        )
        _push_log('info', f'[analysis] doc:{doc_id} Analysis complete')

    except Exception as e:
        import traceback
        _push_log('error', f'[analysis] doc:{doc_id} Failed: {e}')
        _push_log('error', traceback.format_exc())
        db.update_analysis_status(doc_id, 'failed')


@app.route('/api/documents/<int:doc_id>/analyse', methods=['POST'])
def run_document_analysis(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404
    if doc['status'] != 'done':
        return jsonify({'error': 'Document not yet indexed'}), 409
    existing = db.get_document_analysis(doc_id)
    if existing and existing.get('analysis_status') == 'running':
        return jsonify({'error': 'Analysis already running'}), 409
    data = request.get_json(force=True) or {}
    model = data.get('model') or 'gpt-4o-2024-11-20'
    threading.Thread(
        target=_run_document_analysis_thread,
        args=(doc_id, model),
        daemon=True,
    ).start()
    return jsonify({'status': 'running'}), 202


@app.route('/api/documents/<int:doc_id>/analysis', methods=['GET'])
def get_document_analysis(doc_id):
    import json as _json
    if not db.get_document(doc_id):
        return jsonify({'error': 'Not found'}), 404
    row = db.get_document_analysis(doc_id)
    if not row:
        return jsonify({'analysis_status': 'pending', 'facts': [], 'citations': [], 'issues': [], 'prayers': []})

    def _parse(field):
        raw = row.get(field)
        if not raw:
            return []
        try:
            parsed = _json.loads(raw)
            key = list(parsed.keys())[0] if isinstance(parsed, dict) else None
            return parsed[key] if key else parsed
        except Exception:
            return []

    return jsonify({
        'analysis_status': row.get('analysis_status', 'pending'),
        'analysed_at': row.get('analysed_at'),
        'facts':     _parse('facts_json'),
        'citations': _parse('citations_json'),
        'issues':    _parse('issues_json'),
        'prayers':   _parse('prayers_json'),
    })


@app.route('/api/documents/<int:doc_id>', methods=['PATCH'])
def update_document(doc_id):
    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Not found'}), 404
    data = request.get_json(silent=True) or {}
    updates, params = [], []
    if 'original_filename' in data:
        name = (data['original_filename'] or '').strip()
        if not name:
            return jsonify({'error': 'filename required'}), 400
        updates.append('original_filename = ?'); params.append(name)
        _push_log('info', f'[documents] Renamed doc:{doc_id} → "{name}"')
    if 'folder_id' in data:
        fid = data['folder_id']  # None = move to root
        updates.append('folder_id = ?'); params.append(fid)
        _push_log('info', f'[documents] Moved doc:{doc_id} → folder:{fid}')
    if not updates:
        return jsonify({'error': 'nothing to update'}), 400
    params.append(doc_id)
    with db.get_db() as conn:
        conn.execute(f'UPDATE documents SET {", ".join(updates)} WHERE id = ?', params)
    return jsonify(db.get_document(doc_id))


@app.route('/api/documents/<int:doc_id>', methods=['DELETE'])
def delete_document(doc_id):
    doc = db.get_document(doc_id)
    if doc:
        _push_log('info', f'[documents] Deleting doc:{doc_id} "{doc["original_filename"]}"')
        _request_cancel(doc_id)  # stop any in-flight processing thread
        fp = Path(doc['file_path'])
        if fp.exists():
            fp.unlink(missing_ok=True)
            _push_log('debug', f'[documents] Removed PDF from disk: {fp.name}')
        sidecar = fp.with_name(fp.stem + '_structure.json')
        if sidecar.exists():
            sidecar.unlink(missing_ok=True)
            _push_log('debug', f'[documents] Removed sidecar JSON: {sidecar.name}')
    else:
        _push_log('warn', f'[documents] DELETE doc:{doc_id} — not found in DB')

    db.cache_evict(doc_id)
    db.delete_document(doc_id)
    _push_log('info', f'[documents] doc:{doc_id} fully removed (DB + disk + cache)')
    return '', 204


# ---------------------------------------------------------------------------
# Logs
# ---------------------------------------------------------------------------

@app.route('/api/logs', methods=['GET'])
def get_logs():
    limit = request.args.get('limit', 300, type=int)
    since = request.args.get('since', 0, type=int)   # only return entries with id > since
    with _log_lock:
        all_entries = list(_log_buffer)
    if since:
        entries = [e for e in all_entries if e['id'] > since]
    else:
        entries = all_entries[-limit:]
    return jsonify({'logs': entries})


@app.route('/api/logs/stream')
def stream_logs():
    def generate():
        q = Queue(maxsize=300)
        with _log_lock:
            history = list(_log_buffer)
            _log_subscribers.append(q)
        for entry in history:
            yield f"data: {json.dumps(entry)}\n\n"
        try:
            while True:
                try:
                    entry = q.get(timeout=25)
                    yield f"data: {json.dumps(entry)}\n\n"
                except Empty:
                    yield ": ping\n\n"
        finally:
            with _log_lock:
                if q in _log_subscribers:
                    _log_subscribers.remove(q)

    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'},
    )


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

@app.route('/api/metrics', methods=['GET'])
def get_metrics():
    """Return accumulated LLM call metrics (tokens, cost, latency) since last reset."""
    from pageindex.shared.llm import get_metrics as _get_metrics
    data = _get_metrics()
    calls = data.get('total_calls', 0)
    if calls:
        data['avg_latency_ms']   = round(data['total_latency_ms'] / calls, 1)
        data['avg_cost_usd']     = round(data['total_cost_usd']   / calls, 6)
    for model, bucket in data.get('by_model', {}).items():
        if bucket['calls']:
            bucket['avg_latency_ms'] = round(bucket['latency_ms'] / bucket['calls'], 1)
            bucket['avg_cost_usd']   = round(bucket['cost_usd']   / bucket['calls'], 6)
    return jsonify(data)


@app.route('/api/metrics/reset', methods=['POST'])
def reset_metrics():
    """Zero all accumulated LLM metrics counters."""
    from pageindex.shared.llm import reset_metrics as _reset_metrics
    _reset_metrics()
    _push_log('info', '[metrics] Metrics counters reset')
    return '', 204


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

@app.route('/api/search', methods=['GET'])
def search():
    query = (request.args.get('q') or '').strip()
    doc_id = request.args.get('doc_id', type=int)
    if not query:
        return jsonify({'results': [], 'query': ''})
    scope = f'doc:{doc_id}' if doc_id else 'all docs'
    _push_log('info', f'[search] Query: "{query}" [{scope}]')
    results = db.search_nodes(query, doc_id=doc_id)
    _push_log('info', f'[search] "{query}" -> {len(results)} result(s)')
    if results:
        preview = ', '.join(f'"{r["title"]}"' for r in results[:3])
        _push_log('debug', f'[search] Top results: {preview}')
    return jsonify({'results': results, 'query': query})


# ---------------------------------------------------------------------------
# Legacy /process endpoint
# ---------------------------------------------------------------------------

@app.route('/process', methods=['POST'])
def process_pdf_legacy():
    import tempfile, shutil
    if 'pdf' not in request.files:
        return jsonify({'error': 'No PDF file provided'}), 400
    pdf_file = request.files['pdf']
    if not pdf_file.filename.endswith('.pdf'):
        return jsonify({'error': 'File is not a PDF'}), 400
    _push_log('warn', f'[legacy] /process called for "{pdf_file.filename}" — use /api instead')
    temp_dir = tempfile.mkdtemp()
    try:
        temp_path = os.path.join(temp_dir, pdf_file.filename)
        pdf_file.save(temp_path)
        opt = ConfigLoader().load({})
        result = page_index_main(temp_path, opt)
        return jsonify(result), 200
    except Exception as e:
        _push_log('error', f'[legacy] /process failed: {e}')
        return jsonify({'error': str(e)}), 500
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Schema API - Schema Extraction and Management
# ---------------------------------------------------------------------------

@app.route('/api/schema/templates', methods=['GET'])
def list_schema_templates():
    """List all available schema templates."""
    try:
        schemas = load_all_schemas()
        return jsonify({
            'templates': schemas,
            'count': len(schemas)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/schema/templates/<schema_name>', methods=['GET'])
def get_schema_template(schema_name):
    """Get a specific schema template."""
    try:
        schema = load_default_schema(schema_name)
        if not schema:
            return jsonify({'error': 'Schema not found'}), 404
        return jsonify(schema)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/schema/extract', methods=['POST'])
def extract_schema():
    """
    Extract schema from PDF samples.

    Request body:
    {
        "samples": [{"path": "/path/to/sample1.pdf"}, {"path": "/path/to/sample2.pdf"}],
        "target_schema": "arbitral_award",  // optional
        "grobid_url": "http://localhost:8070"  // optional
    }

    Response:
    {
        "success": true,
        "schema": {...},
        "warnings": [],
        "errors": []
    }
    """
    try:
        data = request.get_json(force=True) or {}

        samples = data.get('samples', [])
        if not samples:
            # Check if this is an explicit request to initiate Grobid call process
            if data.get('initiate_grobid_call'):
                # Return success to indicate Grobid call process has been initiated
                # Actual extraction will occur when samples are provided via update
                return jsonify({
                    'success': True,
                    'initiated': True,
                    'message': 'Grobid call process initiated. Please add sample documents to complete extraction.',
                    'schema': None,
                    'warnings': [],
                    'errors': []
                })
            return jsonify({'error': 'samples array is required'}), 400

        target_schema = data.get('target_schema')
        grobid_url = data.get('grobid_url')

        # Convert sample paths to proper format
        sample_dicts = []
        for s in samples:
            if isinstance(s, str):
                sample_dicts.append({'path': s})
            elif isinstance(s, dict):
                # Support doc_id to find actual file path
                if 'doc_id' in s:
                    doc = db.get_document(s['doc_id'])
                    if doc and doc.get('file_path'):
                        sample_dicts.append({'path': doc['file_path']})
                    else:
                        sample_dicts.append({'path': s.get('path', '')})
                else:
                    sample_dicts.append(s)

        # Run extraction
        result = run_schema_extractor(
            model='claude-sonnet-4-6',
            samples=sample_dicts,
            target_schema=target_schema,
            grobid_server_url=grobid_url
        )

        response = {
            'success': result.success,
            'warnings': result.warnings,
            'errors': result.errors
        }

        if result.success and result.schema:
            response['schema'] = result.schema.model_dump()

        return jsonify(response)

    except Exception as e:
        return jsonify({'success': False, 'errors': [str(e)]}), 500


@app.route('/api/schema/validate', methods=['POST'])
def validate_schema():
    """
    Validate an extracted schema against a template.

    Request body:
    {
        "extracted_schema": {...},
        "template_name": "arbitral_award"
    }

    Response:
    {
        "valid": true,
        "differences": [...],
        "missing_fields": [...],
        "extra_fields": [...]
    }
    """
    try:
        data = request.get_json(force=True) or {}

        extracted = data.get('extracted_schema', {})
        template_name = data.get('template_name')

        if not template_name:
            return jsonify({'error': 'template_name is required'}), 400

        template = load_default_schema(template_name)
        if not template:
            return jsonify({'error': 'Template not found'}), 404

        # Compare schemas
        differences = []
        missing_fields = []
        extra_fields = []

        template_structure = template.get('structure', {})
        extracted_structure = extracted.get('structure', {})

        # Check for missing/extra sections
        for section in template_structure:
            if section not in extracted_structure:
                missing_fields.append({
                    'section': section,
                    'type': 'missing_section'
                })

        for section in extracted_structure:
            if section not in template_structure:
                extra_fields.append({
                    'section': section,
                    'type': 'extra_section'
                })

        valid = len(missing_fields) == 0 and len(extra_fields) == 0

        return jsonify({
            'valid': valid,
            'differences': differences,
            'missing_fields': missing_fields,
            'extra_fields': extra_fields
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ---------------------------------------------------------------------------
# Domain config
# ---------------------------------------------------------------------------

@app.route('/api/config', methods=['GET'])
def get_domain_config():
    """Return domain.yaml so the frontend can render itself generically."""
    try:
        import yaml
        path = Path(__file__).parent / 'pageindex' / 'domain.yaml'
        with open(path) as f:
            cfg = yaml.safe_load(f)
        return jsonify(cfg)
    except FileNotFoundError:
        return jsonify({'app': {'name': 'PageIndex', 'tagline': ''}, 'workspace': {
            'label_singular': 'Workspace', 'label_plural': 'Workspaces',
            'create_label': 'New Workspace', 'card_fields': []},
            'document_roles': [{'id': 'document', 'label': 'Documents', 'max': None}],
            'analysis_passes': [], 'node_fields': [],
            'pipeline': {'enabled': False, 'stages': []}})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ---------------------------------------------------------------------------
# Workspace API
# ---------------------------------------------------------------------------

@app.route('/api/workspaces', methods=['GET'])
def list_workspaces():
    return jsonify(db.get_workspaces())


@app.route('/api/workspaces', methods=['POST'])
def create_workspace():
    data = request.get_json(force=True) or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'name is required'}), 400
    ws = db.create_workspace(
        name=name,
        description=data.get('description', ''),
        meta=data.get('meta', {})
    )
    return jsonify(ws), 201


@app.route('/api/workspaces/<int:ws_id>', methods=['GET'])
def get_workspace(ws_id):
    ws = db.get_workspace(ws_id)
    if not ws:
        return jsonify({'error': 'not found'}), 404
    ws['documents'] = db.get_workspace_documents(ws_id)
    return jsonify(ws)


@app.route('/api/workspaces/<int:ws_id>', methods=['PATCH'])
def update_workspace(ws_id):
    data = request.get_json(force=True) or {}
    ws = db.update_workspace(ws_id, **data)
    if not ws:
        return jsonify({'error': 'not found'}), 404
    return jsonify(ws)


@app.route('/api/workspaces/<int:ws_id>', methods=['DELETE'])
def delete_workspace(ws_id):
    permanent = request.args.get('permanent', 'false').lower() == 'true'
    # Cancel any in-flight processing for documents in this workspace
    for doc in (db.get_workspace_documents(ws_id) or []):
        _request_cancel(doc['id'])
    db.delete_workspace(ws_id, permanent=permanent)
    return jsonify({'ok': True})


@app.route('/api/workspaces/<int:ws_id>/documents', methods=['GET'])
def list_workspace_documents(ws_id):
    docs = db.get_workspace_documents(ws_id)
    return jsonify(docs)


@app.route('/api/workspaces/<int:ws_id>/documents', methods=['POST'])
def add_workspace_document(ws_id):
    data = request.get_json(force=True) or {}
    doc_id = data.get('doc_id')
    if not doc_id:
        return jsonify({'error': 'doc_id is required'}), 400
    role = data.get('role', 'document')
    try:
        link = db.add_document_to_workspace(ws_id, doc_id, role)
        return jsonify(link), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/api/workspaces/<int:ws_id>/documents/<int:doc_id>', methods=['DELETE'])
def remove_workspace_document(ws_id, doc_id):
    db.remove_document_from_workspace(ws_id, doc_id)
    return jsonify({'ok': True})


# ---------------------------------------------------------------------------
# GROBID Annotations API
# ---------------------------------------------------------------------------

@app.route('/api/grobid/health', methods=['GET'])
def grobid_health():
    """Check GROBID server connection status."""
    try:
        from pageindex.domains.legal_adjudication.grobid_client import GrobidClient
        client = GrobidClient()
        return jsonify({
            'status': 'connected',
            'server_url': client.server_url
        })
    except Exception as e:
        return jsonify({
            'status': 'disconnected',
            'error': str(e)
        }), 503


@app.route('/api/documents/<int:doc_id>/grobid-annotations', methods=['GET'])
def get_grobid_annotations(doc_id):
    """Get all GROBID annotations for a document."""
    type_filter = request.args.get('type')
    annotations = db.get_grobid_annotations(doc_id, type_filter=type_filter)
    return jsonify(annotations)


@app.route('/api/documents/<int:doc_id>/grobid-annotations', methods=['DELETE'])
def clear_grobid_annotations(doc_id):
    """Delete all GROBID annotations for a document."""
    count = db.clear_grobid_annotations(doc_id)
    return jsonify({'count': count})


@app.route('/api/documents/<int:doc_id>/grobid-annotations/types', methods=['GET'])
def get_grobid_annotation_types(doc_id):
    """Get annotation types and counts for a document."""
    types = db.get_grobid_annotation_types(doc_id)
    return jsonify(types)


@app.route('/api/documents/<int:doc_id>/grobid-tei', methods=['GET'])
def get_grobid_tei(doc_id):
    """Return the saved raw TEI XML for a document."""
    tei_xml = db.get_grobid_tei_xml(doc_id)
    if tei_xml is None:
        return jsonify({'tei_xml': None}), 404
    return jsonify({'tei_xml': tei_xml})


@app.route('/api/grobid/annotations/<int:ann_id>/note', methods=['PUT'])
def update_grobid_annotation_note(ann_id):
    """Save a note on a Grobid annotation."""
    note = (request.json or {}).get('note', '')
    ok = db.update_grobid_annotation_note(ann_id, note)
    if not ok:
        return jsonify({'error': 'Annotation not found'}), 404
    return jsonify({'ok': True})


@app.route('/api/documents/<int:doc_id>/grobid-extract', methods=['POST'])
def extract_grobid_annotations(doc_id):
    """Extract GROBID sections and annotations for a document."""
    from pageindex.domains.legal_adjudication.grobid_client import (
        GrobidClient, parse_grobid_annotations_with_coords, parse_grobid_sections
    )

    doc = db.get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Document not found'}), 404

    file_path = doc.get('file_path')
    if not file_path or not os.path.exists(file_path):
        return jsonify({'error': 'Document file not found'}), 404

    try:
        client = GrobidClient()
        result = client.process_pdf(file_path, service="processFulltextDocument", output_format="tei")

        if not result:
            return jsonify({'error': 'GROBID processing failed'}), 500

        tei_xml = getattr(result, 'raw_tei_xml', '') or getattr(result, 'body_text', '')

        # Parse sections (primary view)
        sections = parse_grobid_sections(tei_xml) if tei_xml else []
        db.save_grobid_sections(doc_id, sections)

        # Parse annotations (kept for overlay / legacy)
        annotations = parse_grobid_annotations_with_coords(tei_xml) if tei_xml else []
        db.clear_grobid_annotations(doc_id)
        for ann in annotations:
            db.create_grobid_annotation(
                doc_id=doc_id,
                type=ann['type'],
                text=ann['text'],
                page=ann['page'],
                x=ann['x'],
                y=ann['y'],
                w=ann['w'],
                h=ann['h']
            )

        if tei_xml:
            db.save_grobid_tei_xml(doc_id, tei_xml)

        return jsonify({
            'success': True,
            'sections': sections,
            'count': len(sections),
            'tei_xml': tei_xml,
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/documents/<int:doc_id>/grobid-sections', methods=['GET'])
def get_grobid_sections(doc_id):
    """Return saved Grobid sections for a document."""
    sections = db.get_grobid_sections(doc_id)
    return jsonify(sections)


@app.route('/api/grobid/sections/<int:section_id>/note', methods=['PUT'])
def update_grobid_section_note(section_id):
    """Save a note on a Grobid section."""
    note = (request.json or {}).get('note', '')
    ok = db.update_grobid_section_note(section_id, note)
    if not ok:
        return jsonify({'error': 'Section not found'}), 404
    return jsonify({'ok': True})


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    _setup_logging()
    db.init_db()
    # Reset any docs left stuck in mid-processing states from a previous crash/restart
    with db.get_db() as _conn:
        _stuck = _conn.execute(
            "UPDATE documents SET status='parsed' WHERE status IN ('processing','structuring') RETURNING id, original_filename"
        ).fetchall()
        if _stuck:
            for _row in _stuck:
                _push_log('warn', f'[startup] Reset stuck doc:{_row["id"]} "{_row["original_filename"]}" → parsed')
    _push_log('info', '-' * 48)
    _push_log('info', 'PageIndex backend ready — http://localhost:8000')
    _push_log('info', f'Database: {db.DB_PATH}')
    _push_log('info', f'Uploads:  {db.UPLOADS_ROOT}')
    openai_key = os.environ.get('OPENAI_API_KEY', '')
    if openai_key:
        _push_log('info', f'OpenAI API key loaded — {"*" * 8}{openai_key[-6:]}')
    else:
        _push_log('warn', 'OPENAI_API_KEY not set — configure in .env or use Ollama')

    # Report monitoring configuration
    try:
        import yaml
        _cfg_path = Path(__file__).parent / 'pageindex' / 'config.yaml'
        with open(_cfg_path) as _f:
            _mon = yaml.safe_load(_f).get('monitoring', {})
        _log_file = _mon.get('log_file', '').strip()
        if _log_file:
            _push_log('info', f'Log file:  {(Path(__file__).parent / _log_file).resolve()}')
        _wh = _webhook_url()
        if _wh:
            _push_log('info', f'Webhook:   {_wh[:40]}{"..." if len(_wh) > 40 else ""}')
        else:
            _push_log('debug', 'Webhook alerting disabled (set WEBHOOK_URL or monitoring.webhook_url)')
    except Exception:
        pass

    _push_log('info', f'Metrics:   GET /api/metrics  |  POST /api/metrics/reset')
    _push_log('info', '-' * 48)
    app.run(host='0.0.0.0', port=8000, debug=False, threaded=True)
