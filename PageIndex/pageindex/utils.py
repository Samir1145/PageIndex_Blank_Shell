import litellm
import logging
import os
from datetime import datetime
import time
import json
import PyPDF2
import copy
import asyncio
import pymupdf
from io import BytesIO
from dotenv import load_dotenv
load_dotenv()
import logging
import yaml
from pathlib import Path
from types import SimpleNamespace as config
import instructor
from pydantic import BaseModel, Field
from typing import Literal, Optional

# Backward compatibility: support CHATGPT_API_KEY as alias for OPENAI_API_KEY
if not os.getenv("OPENAI_API_KEY") and os.getenv("CHATGPT_API_KEY"):
    os.environ["OPENAI_API_KEY"] = os.getenv("CHATGPT_API_KEY")

litellm.drop_params = True

def count_tokens(text, model=None):
    if not text:
        return 0
    return litellm.token_counter(model=model, text=text)


def llm_completion(model, prompt, chat_history=None, return_finish_reason=False):
    max_retries = 3
    messages = list(chat_history) + [{"role": "user", "content": prompt}] if chat_history else [{"role": "user", "content": prompt}]
    for i in range(max_retries):
        try:
            response = litellm.completion(
                model=model,
                messages=messages,
                temperature=0,
            )
            content = response.choices[0].message.content
            if return_finish_reason:
                finish_reason = "max_output_reached" if response.choices[0].finish_reason == "length" else "finished"
                return content, finish_reason
            return content
        except Exception as e:
            print('************* Retrying *************')
            logging.error(f"Error: {e}")
            if i < max_retries - 1:
                time.sleep(1)
            else:
                logging.error('Max retries reached for prompt: ' + prompt)
                if return_finish_reason:
                    return "", "error"
                return ""



# Limit concurrent async LLM calls to avoid overwhelming Ollama.
# We use a weakref-keyed approach: the semaphore lives only as long as the loop
# does, avoiding the Python id() reuse hazard (where a new loop can get the
# same integer id as a previously-closed one, returning a stale semaphore).
import weakref as _weakref
_LLM_SEMAPHORES: "_weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = _weakref.WeakKeyDictionary()

def _get_llm_semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    sem = _LLM_SEMAPHORES.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(3)
        _LLM_SEMAPHORES[loop] = sem
    return sem

async def llm_acompletion(model, prompt):
    max_retries = 3
    messages = [{"role": "user", "content": prompt}]
    async with _get_llm_semaphore():
        for i in range(max_retries):
            try:
                response = await litellm.acompletion(
                    model=model,
                    messages=messages,
                    temperature=0,
                )
                return response.choices[0].message.content
            except Exception as e:
                print('************* Retrying *************')
                logging.error(f"Error: {e}")
                if i < max_retries - 1:
                    await asyncio.sleep(2)
                else:
                    logging.error('Max retries reached for prompt: ' + prompt)
                    return ""
            
            
def get_json_content(response):
    start_idx = response.find("```json")
    if start_idx != -1:
        start_idx += 7
        response = response[start_idx:]
        
    end_idx = response.rfind("```")
    if end_idx != -1:
        response = response[:end_idx]
    
    json_content = response.strip()
    return json_content
         

def extract_json(content):
    try:
        # First, try to extract JSON enclosed within ```json and ```
        start_idx = content.find("```json")
        if start_idx != -1:
            start_idx += 7  # Adjust index to start after the delimiter
            end_idx = content.rfind("```")
            json_content = content[start_idx:end_idx].strip()
        else:
            # If no delimiters, assume entire content could be JSON
            json_content = content.strip()

        # Clean up common issues that might cause parsing errors
        json_content = json_content.replace('None', 'null')  # Replace Python None with JSON null
        json_content = json_content.replace('\n', ' ').replace('\r', ' ')  # Remove newlines
        json_content = ' '.join(json_content.split())  # Normalize whitespace

        # Attempt to parse and return the JSON object
        return json.loads(json_content)
    except json.JSONDecodeError as e:
        logging.error(f"Failed to extract JSON: {e}")
        # Try to clean up the content further if initial parsing fails
        try:
            import re
            # Remove trailing commas before closing brackets/braces (handles whitespace variants)
            json_content = re.sub(r',\s*([}\]])', r'\1', json_content)
            return json.loads(json_content)
        except:
            logging.error("Failed to parse JSON even after cleanup")
            return {}
    except Exception as e:
        logging.error(f"Unexpected error while extracting JSON: {e}")
        return {}

def write_node_id(data, node_id=0):
    if isinstance(data, dict):
        data['node_id'] = str(node_id).zfill(4)
        node_id += 1
        for key in list(data.keys()):
            if 'nodes' in key:
                node_id = write_node_id(data[key], node_id)
    elif isinstance(data, list):
        for index in range(len(data)):
            node_id = write_node_id(data[index], node_id)
    return node_id

def get_nodes(structure):
    if isinstance(structure, dict):
        structure_node = copy.deepcopy(structure)
        structure_node.pop('nodes', None)
        nodes = [structure_node]
        for key in list(structure.keys()):
            if 'nodes' in key:
                nodes.extend(get_nodes(structure[key]))
        return nodes
    elif isinstance(structure, list):
        nodes = []
        for item in structure:
            nodes.extend(get_nodes(item))
        return nodes
    
def structure_to_list(structure):
    if isinstance(structure, dict):
        nodes = []
        nodes.append(structure)
        if 'nodes' in structure:
            nodes.extend(structure_to_list(structure['nodes']))
        return nodes
    elif isinstance(structure, list):
        nodes = []
        for item in structure:
            nodes.extend(structure_to_list(item))
        return nodes

    
def get_leaf_nodes(structure):
    if isinstance(structure, dict):
        if not structure['nodes']:
            structure_node = copy.deepcopy(structure)
            structure_node.pop('nodes', None)
            return [structure_node]
        else:
            leaf_nodes = []
            for key in list(structure.keys()):
                if 'nodes' in key:
                    leaf_nodes.extend(get_leaf_nodes(structure[key]))
            return leaf_nodes
    elif isinstance(structure, list):
        leaf_nodes = []
        for item in structure:
            leaf_nodes.extend(get_leaf_nodes(item))
        return leaf_nodes

def is_leaf_node(data, node_id):
    # Helper function to find the node by its node_id
    def find_node(data, node_id):
        if isinstance(data, dict):
            if data.get('node_id') == node_id:
                return data
            for key in data.keys():
                if 'nodes' in key:
                    result = find_node(data[key], node_id)
                    if result:
                        return result
        elif isinstance(data, list):
            for item in data:
                result = find_node(item, node_id)
                if result:
                    return result
        return None

    # Find the node with the given node_id
    node = find_node(data, node_id)

    # Check if the node is a leaf node
    if node and not node.get('nodes'):
        return True
    return False

def get_last_node(structure):
    return structure[-1]


def extract_text_from_pdf(pdf_path):
    pdf_reader = PyPDF2.PdfReader(pdf_path)
    ###return text not list 
    text=""
    for page_num in range(len(pdf_reader.pages)):
        page = pdf_reader.pages[page_num]
        text+=page.extract_text()
    return text

def get_pdf_title(pdf_path):
    pdf_reader = PyPDF2.PdfReader(pdf_path)
    meta = pdf_reader.metadata
    title = meta.title if meta and meta.title else 'Untitled'
    return title

def get_text_of_pages(pdf_path, start_page, end_page, tag=True):
    pdf_reader = PyPDF2.PdfReader(pdf_path)
    text = ""
    for page_num in range(start_page-1, end_page):
        page = pdf_reader.pages[page_num]
        page_text = page.extract_text()
        if tag:
            text += f"<start_index_{page_num+1}>\n{page_text}\n<end_index_{page_num+1}>\n"
        else:
            text += page_text
    return text

def get_first_start_page_from_text(text):
    start_page = -1
    start_page_match = re.search(r'<start_index_(\d+)>', text)
    if start_page_match:
        start_page = int(start_page_match.group(1))
    return start_page

def get_last_start_page_from_text(text):
    start_page = -1
    # Find all matches of start_index tags
    start_page_matches = re.finditer(r'<start_index_(\d+)>', text)
    # Convert iterator to list and get the last match if any exist
    matches_list = list(start_page_matches)
    if matches_list:
        start_page = int(matches_list[-1].group(1))
    return start_page


def sanitize_filename(filename, replacement='-'):
    # In Linux, only '/' and '\0' (null) are invalid in filenames.
    # Null can't be represented in strings, so we only handle '/'.
    return filename.replace('/', replacement)

def get_pdf_name(pdf_path):
    # Extract PDF name
    if isinstance(pdf_path, str):
        pdf_name = os.path.basename(pdf_path)
    elif isinstance(pdf_path, BytesIO):
        pdf_reader = PyPDF2.PdfReader(pdf_path)
        meta = pdf_reader.metadata
        pdf_name = meta.title if meta and meta.title else 'Untitled'
        pdf_name = sanitize_filename(pdf_name)
    return pdf_name


class JsonLogger:
    def __init__(self, file_path):
        # Extract PDF name for logger name
        pdf_name = get_pdf_name(file_path)
            
        current_time = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.filename = f"{pdf_name}_{current_time}.json"
        os.makedirs("./logs", exist_ok=True)
        # Initialize empty list to store all messages
        self.log_data = []

    def log(self, level, message, **kwargs):
        if isinstance(message, dict):
            self.log_data.append(message)
        else:
            self.log_data.append({'message': message})
        # Add new message to the log data
        
        # Write entire log data to file
        with open(self._filepath(), "w") as f:
            json.dump(self.log_data, f, indent=2)

    def info(self, message, **kwargs):
        self.log("INFO", message, **kwargs)

    def error(self, message, **kwargs):
        self.log("ERROR", message, **kwargs)

    def debug(self, message, **kwargs):
        self.log("DEBUG", message, **kwargs)

    def exception(self, message, **kwargs):
        kwargs["exception"] = True
        self.log("ERROR", message, **kwargs)

    def _filepath(self):
        return os.path.join("logs", self.filename)
    



def list_to_tree(data):
    def get_parent_structure(structure):
        """Helper function to get the parent structure code"""
        if not structure:
            return None
        parts = str(structure).split('.')
        return '.'.join(parts[:-1]) if len(parts) > 1 else None
    
    # First pass: Create nodes and track parent-child relationships
    nodes = {}
    root_nodes = []
    
    for item in data:
        structure = item.get('structure')
        node = {
            'title': item.get('title'),
            'start_index': item.get('start_index'),
            'end_index': item.get('end_index'),
            'nodes': []
        }
        
        nodes[structure] = node
        
        # Find parent
        parent_structure = get_parent_structure(structure)
        
        if parent_structure:
            # Add as child to parent if parent exists
            if parent_structure in nodes:
                nodes[parent_structure]['nodes'].append(node)
            else:
                root_nodes.append(node)
        else:
            # No parent, this is a root node
            root_nodes.append(node)
    
    # Helper function to clean empty children arrays
    def clean_node(node):
        if not node['nodes']:
            del node['nodes']
        else:
            for child in node['nodes']:
                clean_node(child)
        return node
    
    # Clean and return the tree
    return [clean_node(node) for node in root_nodes]

def add_preface_if_needed(data):
    if not isinstance(data, list) or not data:
        return data

    if data[0]['physical_index'] is not None and data[0]['physical_index'] > 1:
        preface_node = {
            "structure": "0",
            "title": "Preface",
            "physical_index": 1,
        }
        data.insert(0, preface_node)
    return data



def compute_extraction_quality(text: str) -> float:
    """
    Score the quality of extracted page text on a 0.0–1.0 scale.

    Checks:
    - Length: very short pages score low
    - Word ratio: proportion of tokens that are real words (len > 1, mostly alpha)
    - Garbage ratio: tokens with high non-alpha character density
    - Repeated character runs: 'aaaa', '....', '----' suggest OCR noise

    Returns 1.0 for clean text, approaches 0.0 for garbage.
    """
    import re
    if not text or not text.strip():
        return 0.0

    tokens = text.split()
    if len(tokens) < 5:
        return 0.1  # too short to evaluate properly

    # Word ratio: tokens that look like real words (mostly alphabetic, length > 1)
    real_words = sum(1 for t in tokens if len(t) > 1 and sum(c.isalpha() for c in t) / len(t) > 0.6)
    word_ratio = real_words / len(tokens)

    # Garbage ratio: tokens where >50% of chars are non-alphanumeric non-space
    garbage = sum(
        1 for t in tokens
        if len(t) > 2 and sum(not c.isalnum() for c in t) / len(t) > 0.5
    )
    garbage_ratio = garbage / len(tokens)

    # Repeated-char penalty: runs of 4+ identical chars
    repeat_matches = len(re.findall(r'(.)\1{3,}', text))
    repeat_penalty = min(repeat_matches / max(len(tokens), 1), 0.3)

    score = word_ratio * (1 - garbage_ratio) * (1 - repeat_penalty)
    return round(max(0.0, min(1.0, score)), 3)


def _detect_header_footer_texts(doc, margin_pct: float = 0.08, repeat_threshold: float = 0.6) -> set[str]:
    """
    Scan all pages and return a set of text strings that appear in the top or
    bottom margin (top/bottom `margin_pct` of page height) on more than
    `repeat_threshold` fraction of pages.  These are headers/footers/page numbers.

    Only considers blocks whose normalised y-position falls within the margins.
    Short numeric strings (page numbers) are always included if they repeat.
    """
    from collections import Counter
    n_pages = doc.page_count
    if n_pages < 3:
        return set()  # not enough pages to detect repeating elements

    counter: Counter = Counter()
    for page in doc:
        h = page.rect.height
        top_limit    = h * margin_pct
        bottom_start = h * (1 - margin_pct)
        for x0, y0, x1, y1, text, *_ in page.get_text("blocks"):
            if not isinstance(text, str):
                continue
            text = text.strip()
            if not text:
                continue
            if y1 <= top_limit or y0 >= bottom_start:
                counter[text] += 1

    threshold_count = n_pages * repeat_threshold
    return {text for text, count in counter.items() if count >= threshold_count}


def _separate_footnotes(page) -> tuple[list, list]:
    """
    Split PyMuPDF text blocks into body blocks and footnote blocks.

    Footnotes are identified by font size: any block whose median span font
    size is < 75% of the page's median body font size is treated as a footnote.

    Returns (body_blocks, footnote_texts) where footnote_texts is a list of
    strings to be appended as '[Footnote: ...]' after the body text.
    """
    try:
        page_dict = page.get_text("dict")
    except Exception:
        return page.get_text("blocks"), []

    # Collect (block_bbox, text, median_font_size) for each text block
    block_data = []
    for block in page_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        sizes, spans_text = [], []
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                sizes.append(span.get("size", 0))
                spans_text.append(span.get("text", ""))
        if not sizes:
            continue
        median_size = sorted(sizes)[len(sizes) // 2]
        text = " ".join(spans_text).strip()
        if text:
            block_data.append((block["bbox"], text, median_size))

    if not block_data:
        return page.get_text("blocks"), []

    # Page median font size (from all blocks)
    all_sizes = [s for _, _, s in block_data]
    page_median = sorted(all_sizes)[len(all_sizes) // 2]
    footnote_threshold = page_median * 0.75

    body_texts, footnote_texts = [], []
    for bbox, text, size in block_data:
        if size < footnote_threshold and len(text) > 10:
            footnote_texts.append(text)
        else:
            body_texts.append(bbox + (text,))  # (x0,y0,x1,y1,text)

    return body_texts, footnote_texts


def _blocks_to_text(page, strip_texts: set[str] | None = None) -> str:
    """
    Convert a PyMuPDF page to text using layout-aware block sorting.

    Blocks are sorted by (y-band, x0) so multi-column pages are read in
    natural reading order (left column top-to-bottom, then right column)
    instead of left-to-right across both columns simultaneously.

    Y-band tolerance: 20pt — two blocks within 20pt of each other vertically
    are treated as being on the same 'row' and sorted by x-position.

    strip_texts: set of header/footer strings to exclude (from _detect_header_footer_texts).
    Footnotes (font size < 75% of page median) are separated and appended at the end.
    """
    body_blocks, footnote_texts = _separate_footnotes(page)

    # body_blocks is list of (x0, y0, x1, y1, text) tuples from _separate_footnotes
    text_blocks = []
    for item in body_blocks:
        if len(item) >= 5:
            x0, y0, x1, y1, text = item[0], item[1], item[2], item[3], item[4]
            text = str(text).strip()
            if text and (strip_texts is None or text not in strip_texts):
                text_blocks.append((x0, y0, x1, y1, text))

    if not text_blocks and not footnote_texts:
        return ""

    # Detect columns: if x0 values form two clear clusters we treat as 2-col.
    # Simple heuristic: page midpoint separates left vs right column.
    page_width = page.rect.width
    midpoint = page_width / 2

    # Build (column_index, y0, x0, text) tuples and sort
    Y_BAND = 20  # points — vertical tolerance for "same row"

    def sort_key(b):
        x0, y0, x1, y1, text = b
        col = 0 if x0 < midpoint else 1
        # Snap y0 to nearest band so slight vertical offsets don't reorder blocks
        band = round(y0 / Y_BAND)
        return (col, band, x0)

    text_blocks.sort(key=sort_key)
    body_text = "\n".join(t for *_, t in text_blocks)

    if footnote_texts:
        footnote_section = "\n".join(f"[Footnote: {fn}]" for fn in footnote_texts)
        return f"{body_text}\n{footnote_section}" if body_text else footnote_section
    return body_text


def _table_data_to_markdown(table_data: list[list]) -> str:
    """Convert a 2-D list of cell strings into a Markdown table string."""
    rows_md = []
    for i, row in enumerate(table_data):
        cells = [str(c).replace("\n", " ").strip() if c is not None else "" for c in row]
        rows_md.append("| " + " | ".join(cells) + " |")
        if i == 0:
            rows_md.append("| " + " | ".join("---" for _ in cells) + " |")
    return "\n".join(rows_md)


def _tables_to_markdown(pdf_path, page_num: int) -> list[str]:
    """
    Extract tables from a single page and return them as Markdown strings.

    Strategy (in order):
    1. camelot lattice  — best for bordered tables (creditor schedules, waterfall tables)
    2. camelot stream   — best for whitespace-aligned borderless tables
    3. pdfplumber       — fallback for any tables camelot misses
    Duplicates between camelot and pdfplumber are suppressed by text-similarity check.
    """
    tables_md: list[str] = []
    camelot_texts: set[str] = set()

    # ── 1 & 2: camelot (lattice then stream) ──────────────────────────────────
    try:
        import camelot
        page_str = str(page_num + 1)  # camelot uses 1-based page numbers

        for flavor in ("lattice", "stream"):
            try:
                result = camelot.read_pdf(
                    pdf_path,
                    pages=page_str,
                    flavor=flavor,
                    suppress_stdout=True,
                )
                for tbl in result:
                    if tbl.accuracy < 30:   # skip very low-confidence parses
                        continue
                    data = tbl.df.values.tolist()
                    if not data or len(data) < 2:
                        continue
                    md = _table_data_to_markdown(data)
                    tables_md.append(md)
                    camelot_texts.add(md)
                    logging.debug(
                        "_tables_to_markdown: camelot[%s] page=%d acc=%.0f rows=%d",
                        flavor, page_num + 1, tbl.accuracy, len(data),
                    )
            except Exception as e:
                logging.debug("camelot[%s] page=%d: %s", flavor, page_num + 1, e)
    except ImportError:
        pass

    # ── 3: pdfplumber fallback ────────────────────────────────────────────────
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            if page_num < len(pdf.pages):
                for table in pdf.pages[page_num].extract_tables():
                    if not table:
                        continue
                    md = _table_data_to_markdown(table)
                    # Suppress if camelot already extracted this table (rough dedup)
                    if any(
                        len(set(md.split()) & set(existing.split())) / max(len(md.split()), 1) > 0.7
                        for existing in camelot_texts
                    ):
                        continue
                    tables_md.append(md)
    except Exception as e:
        logging.warning("pdfplumber table extraction failed on page %d: %s", page_num + 1, e)

    return tables_md


def get_page_tokens(pdf_path, model=None, pdf_parser="PyPDF2"):
    if pdf_parser == "PyPDF2":
        pdf_reader = PyPDF2.PdfReader(pdf_path)
        page_list = []
        for page_num in range(len(pdf_reader.pages)):
            page = pdf_reader.pages[page_num]
            page_text = page.extract_text()
            token_length = litellm.token_counter(model=model, text=page_text)
            page_list.append((page_text, token_length))
    elif pdf_parser == "PyMuPDF":
        if isinstance(pdf_path, BytesIO):
            pdf_stream = pdf_path
            doc = pymupdf.open(stream=pdf_stream, filetype="pdf")
        elif isinstance(pdf_path, str) and os.path.isfile(pdf_path) and pdf_path.lower().endswith(".pdf"):
            doc = pymupdf.open(pdf_path)
        page_list = []
        for page in doc:
            page_text = page.get_text()
            token_length = litellm.token_counter(model=model, text=page_text)
            page_list.append((page_text, token_length))
    elif pdf_parser == "layout":
        # Layout-aware extraction via pymupdf4llm (Markdown output, handles
        # multi-column, headers, tables, footnotes natively) with a pdfplumber
        # table pass appended for borderless/lattice tables it may miss.
        try:
            import pymupdf4llm
        except ImportError:
            pymupdf4llm = None

        if pymupdf4llm is not None and not isinstance(pdf_path, BytesIO):
            # pymupdf4llm.to_markdown returns one Markdown string per page
            try:
                pages_md = pymupdf4llm.to_markdown(pdf_path, page_chunks=True)
                # Each chunk: {"text": str, "metadata": {"page": int, ...}}
                page_list = []
                for chunk in pages_md:
                    text = chunk.get("text", "") if isinstance(chunk, dict) else str(chunk)
                    token_length = litellm.token_counter(model=model, text=text)
                    page_list.append((text, token_length))
                logging.info(
                    "get_page_tokens: pymupdf4llm extracted %d pages from %s",
                    len(page_list), pdf_path,
                )
            except Exception as e:
                logging.warning(
                    "get_page_tokens: pymupdf4llm failed (%s) — falling back to block extraction", e
                )
                pymupdf4llm = None  # trigger fallback below

        if pymupdf4llm is None or isinstance(pdf_path, BytesIO):
            # Fallback: original block-sort + pdfplumber tables + header/footer stripping
            if isinstance(pdf_path, BytesIO):
                doc = pymupdf.open(stream=pdf_path, filetype="pdf")
                plumber_path = None
            else:
                doc = pymupdf.open(pdf_path)
                plumber_path = pdf_path
            strip_texts = _detect_header_footer_texts(doc)
            if strip_texts:
                logging.info(
                    "get_page_tokens: stripping %d repeating header/footer block(s)", len(strip_texts)
                )
            page_list = []
            for page_num, page in enumerate(doc):
                text = _blocks_to_text(page, strip_texts=strip_texts)
                if plumber_path:
                    tables = _tables_to_markdown(plumber_path, page_num)
                    if tables:
                        text += "\n\n" + "\n\n".join(tables)
                token_length = litellm.token_counter(model=model, text=text)
                page_list.append((text, token_length))
    elif pdf_parser == "ocrmypdf":
        from .ocr import extract_pages as _ocr_extract
        return _ocr_extract(pdf_path, model=model)
    else:
        raise ValueError(f"Unsupported PDF parser: {pdf_parser}")

    # ── OCR auto-fallback for image-based PDFs ──
    # If PyPDF2/PyMuPDF returned no meaningful text, try OCR automatically.
    if isinstance(pdf_path, str):
        avg_chars = sum(len(t.strip()) for t, _ in page_list) / max(1, len(page_list))
        if avg_chars < 8:
            logging.info("get_page_tokens: image-based PDF detected (avg %.1f chars/page) — trying OCR fallback", avg_chars)
            try:
                from .ocr import extract_pages as _ocr_extract
                ocr_list = _ocr_extract(pdf_path, model=model)
                if ocr_list and any(t.strip() for t, _ in ocr_list):
                    logging.info("get_page_tokens: OCR fallback succeeded — %d pages extracted", len(ocr_list))
                    return ocr_list
                else:
                    logging.warning("get_page_tokens: OCR returned empty text — falling back to original")
            except Exception as e:
                logging.warning("get_page_tokens: OCR fallback failed (%s) — using original empty text", e)

    page_list = _stitch_page_breaks(page_list)
    return page_list


def _stitch_page_breaks(page_list: list[tuple[str, int]]) -> list[tuple[str, int]]:
    """
    Fix hyphenated words and broken sentences split across page boundaries.

    Two cases handled:
    1. Hard hyphen at line end: "extraor-\\n" + next page starts with "dinary"
       → merged as "extraordinary"
    2. Soft sentence break: page ends mid-sentence (no period/colon/semicolon)
       and next page starts with a lowercase letter
       → joined with a space

    Token counts are recomputed only for modified pages (both the truncated
    page and the page that received the stitched prefix).
    """
    if len(page_list) < 2:
        return page_list

    result = list(page_list)
    for i in range(len(result) - 1):
        text_a, tok_a = result[i]
        text_b, tok_b = result[i + 1]
        if not text_a or not text_b:
            continue

        # Strip trailing whitespace to inspect last chars
        stripped_a = text_a.rstrip()
        stripped_b = text_b.lstrip()

        if not stripped_a or not stripped_b:
            continue

        last_char = stripped_a[-1]
        first_char = stripped_b[0]

        # Case 1: hard hyphen — "extraor-" + "dinary …"
        if last_char == "-":
            # Find where the hyphenated fragment starts on page A
            last_line = stripped_a.split("\n")[-1]
            # Only merge if the fragment looks like a word prefix (no spaces after hyphen)
            if " " not in last_line.split("-")[-1]:
                merged_a = stripped_a[:-1]  # drop the hyphen
                result[i] = (merged_a, tok_a)
                result[i + 1] = (text_b, tok_b)
                continue

        # Case 2: sentence continues — page A ends without terminal punctuation
        # and page B starts with a lowercase letter
        terminal_punctuation = {".", "!", "?", ":", ";", "“", "”", "\"", ")", "]", "}"}
        if last_char not in terminal_punctuation and first_char.islower():
            # Append a single space to page A so the LLM sees the sentence as whole
            merged_a = stripped_a + " "
            result[i] = (merged_a, tok_a)
            # Leave page B unchanged; its text already starts the continuation

    return result


def get_text_of_pdf_pages(pdf_pages, start_page, end_page):
    text = ""
    for page_num in range(start_page-1, end_page):
        text += pdf_pages[page_num][0]
    return text

def get_text_of_pdf_pages_with_labels(pdf_pages, start_page, end_page):
    text = ""
    for page_num in range(start_page-1, end_page):
        text += f"<physical_index_{page_num+1}>\n{pdf_pages[page_num][0]}\n<physical_index_{page_num+1}>\n"
    return text

def get_number_of_pages(pdf_path):
    pdf_reader = PyPDF2.PdfReader(pdf_path)
    num = len(pdf_reader.pages)
    return num



def post_processing(structure, end_physical_index):
    # First convert page_number to start_index in flat list
    for i, item in enumerate(structure):
        item['start_index'] = item.get('physical_index')
        if i < len(structure) - 1:
            if structure[i + 1].get('appear_start') == 'yes':
                item['end_index'] = structure[i + 1]['physical_index']-1
            else:
                item['end_index'] = structure[i + 1]['physical_index']
        else:
            item['end_index'] = end_physical_index
    tree = list_to_tree(structure)
    if len(tree)!=0:
        return tree
    else:
        ### remove appear_start 
        for node in structure:
            node.pop('appear_start', None)
            node.pop('physical_index', None)
        return structure

def clean_structure_post(data):
    if isinstance(data, dict):
        data.pop('page_number', None)
        data.pop('start_index', None)
        data.pop('end_index', None)
        if 'nodes' in data:
            clean_structure_post(data['nodes'])
    elif isinstance(data, list):
        for section in data:
            clean_structure_post(section)
    return data

def remove_fields(data, fields=['text']):
    if isinstance(data, dict):
        return {k: remove_fields(v, fields)
            for k, v in data.items() if k not in fields}
    elif isinstance(data, list):
        return [remove_fields(item, fields) for item in data]
    return data

def print_toc(tree, indent=0):
    for node in tree:
        print('  ' * indent + node['title'])
        if node.get('nodes'):
            print_toc(node['nodes'], indent + 1)

def print_json(data, max_len=40, indent=2):
    def simplify_data(obj):
        if isinstance(obj, dict):
            return {k: simplify_data(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [simplify_data(item) for item in obj]
        elif isinstance(obj, str) and len(obj) > max_len:
            return obj[:max_len] + '...'
        else:
            return obj
    
    simplified = simplify_data(data)
    print(json.dumps(simplified, indent=indent, ensure_ascii=False))


def remove_structure_text(data):
    if isinstance(data, dict):
        data.pop('text', None)
        if 'nodes' in data:
            remove_structure_text(data['nodes'])
    elif isinstance(data, list):
        for item in data:
            remove_structure_text(item)
    return data


def check_token_limit(structure, limit=110000):
    list = structure_to_list(structure)
    for node in list:
        num_tokens = count_tokens(node['text'], model=None)
        if num_tokens > limit:
            print(f"Node ID: {node['node_id']} has {num_tokens} tokens")
            print("Start Index:", node['start_index'])
            print("End Index:", node['end_index'])
            print("Title:", node['title'])
            print("\n")


def convert_physical_index_to_int(data):
    if isinstance(data, list):
        for i in range(len(data)):
            # Check if item is a dictionary and has 'physical_index' key
            if isinstance(data[i], dict) and 'physical_index' in data[i]:
                if isinstance(data[i]['physical_index'], str):
                    if data[i]['physical_index'].startswith('<physical_index_'):
                        data[i]['physical_index'] = int(data[i]['physical_index'].split('_')[-1].rstrip('>').strip())
                    elif data[i]['physical_index'].startswith('physical_index_'):
                        data[i]['physical_index'] = int(data[i]['physical_index'].split('_')[-1].strip())
    elif isinstance(data, str):
        if data.startswith('<physical_index_'):
            data = int(data.split('_')[-1].rstrip('>').strip())
        elif data.startswith('physical_index_'):
            data = int(data.split('_')[-1].strip())
        # Check data is int
        if isinstance(data, int):
            return data
        else:
            return None
    return data


def convert_page_to_int(data):
    for item in data:
        if 'page' in item and isinstance(item['page'], str):
            try:
                item['page'] = int(item['page'])
            except ValueError:
                # Keep original value if conversion fails
                pass
    return data


def add_node_text(node, pdf_pages):
    if isinstance(node, dict):
        start_page = node.get('start_index')
        end_page = node.get('end_index')
        node['text'] = get_text_of_pdf_pages(pdf_pages, start_page, end_page)
        if 'nodes' in node:
            add_node_text(node['nodes'], pdf_pages)
    elif isinstance(node, list):
        for index in range(len(node)):
            add_node_text(node[index], pdf_pages)
    return


def add_node_text_with_labels(node, pdf_pages):
    if isinstance(node, dict):
        start_page = node.get('start_index')
        end_page = node.get('end_index')
        node['text'] = get_text_of_pdf_pages_with_labels(pdf_pages, start_page, end_page)
        if 'nodes' in node:
            add_node_text_with_labels(node['nodes'], pdf_pages)
    elif isinstance(node, list):
        for index in range(len(node)):
            add_node_text_with_labels(node[index], pdf_pages)
    return


# ---------------------------------------------------------------------------
# Structured node analysis models
# ---------------------------------------------------------------------------

class NodeAnalysis(BaseModel):
    """Flat structured analysis of one tree node — all fields are scalars or list[str] for small-model compatibility."""
    summary: str = Field(description="2-3 sentence neutral description of what this section covers")
    key_facts: list[str] = Field(
        default_factory=list,
        description="Discrete factual claims, one per item."
    )
    citations: list[str] = Field(
        default_factory=list,
        description="Every statute, rule, or case citation mentioned, exactly as written. E.g. ['Section 29A', 'IBC 2016']"
    )
    section_type: Literal['facts', 'argument', 'prayer', 'evidence', 'procedural_history', 'background', 'exhibit', 'other'] = Field(
        default='other',
        description="Functional role of this section."
    )
    importance_score: int = Field(
        default=5,
        ge=0, le=10,
        description="0-10: how central is this section to the core dispute."
    )
    timeline_events: list[str] = Field(
        default_factory=list,
        description="Dated events, each as a single string: 'DATE: event'. E.g. ['2019-01-01: NCLT approved plan']"
    )


async def generate_node_analysis(node, model: str | None = None) -> NodeAnalysis:
    """Generate flat structured analysis for one tree node using Instructor."""
    text = node.get('text', '').strip()
    title = node.get('title', 'Untitled Section')
    model = model or 'gpt-4o-mini'

    prompt = f"""Analyse this document section and return JSON only.

Title: {title}

Text:
{text[:12000]}

Return a JSON object with these fields:
- summary: string, 2-3 sentences describing what this section covers
- key_facts: array of strings, one factual claim per item (empty array if none)
- citations: array of strings, each citation exactly as written e.g. "Section 29A" (empty array if none)
- section_type: one of: facts, argument, prayer, evidence, procedural_history, background, exhibit, other
- importance_score: integer 0-10 (10 = most critical to the dispute)
- timeline_events: array of strings, each as "DATE: event description" (empty array if none)"""

    # Create the instructor client inline so it is always bound to the current
    # running event loop (module-level clients can outlive loops and cause hangs).
    client = instructor.from_litellm(litellm.acompletion)
    try:
        async with _get_llm_semaphore():
            result = await client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                response_model=NodeAnalysis,
                temperature=0,
                max_retries=2,
            )
        return result
    except Exception as exc:
        logging.warning(
            "generate_node_analysis failed for node %r — falling back to plain summary | %s",
            title, exc,
        )
        try:
            plain = await llm_acompletion(model, f"Summarise this document section in 2-3 sentences.\n\nTitle: {title}\n\nText:\n{text[:8000]}")
        except Exception:
            plain = ""
        return NodeAnalysis(
            summary=plain or f"Section: {title}",
            key_facts=[],
            citations=[],
            section_type='other',
            importance_score=5,
            timeline_events=[],
        )


async def generate_summaries_for_structure(structure, model=None):
    """Run NodeAnalysis on every node in parallel and store all fields on each node dict."""
    nodes = structure_to_list(structure)
    tasks = [generate_node_analysis(node, model=model) for node in nodes]
    analyses = await asyncio.gather(*tasks, return_exceptions=True)

    for node, analysis in zip(nodes, analyses):
        if isinstance(analysis, BaseException):
            logging.warning("generate_node_analysis raised for node %r: %s", node.get('title'), analysis)
            analysis = NodeAnalysis(summary=f"Section: {node.get('title', '')}", key_facts=[], citations=[], section_type='other', importance_score=5, timeline_events=[])
        node['summary']          = analysis.summary
        node['key_facts']        = analysis.key_facts
        node['citations']        = analysis.citations
        node['section_type']     = analysis.section_type
        node['importance_score'] = analysis.importance_score
        node['timeline_events']  = analysis.timeline_events
    return structure


def create_clean_structure_for_description(structure):
    """
    Create a clean structure for document description generation,
    excluding unnecessary fields like 'text'.
    """
    if isinstance(structure, dict):
        clean_node = {}
        # Only include essential fields for description
        for key in ['title', 'node_id', 'summary', 'prefix_summary']:
            if key in structure:
                clean_node[key] = structure[key]
        
        # Recursively process child nodes
        if 'nodes' in structure and structure['nodes']:
            clean_node['nodes'] = create_clean_structure_for_description(structure['nodes'])
        
        return clean_node
    elif isinstance(structure, list):
        return [create_clean_structure_for_description(item) for item in structure]
    else:
        return structure


def generate_doc_description(structure, model=None):
    prompt = f"""Your are an expert in generating descriptions for a document.
    You are given a structure of a document. Your task is to generate a one-sentence description for the document, which makes it easy to distinguish the document from other documents.
        
    Document Structure: {structure}
    
    Directly return the description, do not include any other text.
    """
    response = llm_completion(model, prompt)
    return response


def reorder_dict(data, key_order):
    if not key_order:
        return data
    return {key: data[key] for key in key_order if key in data}


def format_structure(structure, order=None):
    if not order:
        return structure
    if isinstance(structure, dict):
        if 'nodes' in structure:
            structure['nodes'] = format_structure(structure['nodes'], order)
        if not structure.get('nodes'):
            structure.pop('nodes', None)
        structure = reorder_dict(structure, order)
    elif isinstance(structure, list):
        structure = [format_structure(item, order) for item in structure]
    return structure


class ConfigLoader:
    def __init__(self, default_path: str = None):
        if default_path is None:
            default_path = Path(__file__).parent / "config.yaml"
        self._default_dict = self._load_yaml(default_path)

    @staticmethod
    def _load_yaml(path):
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def _validate_keys(self, user_dict):
        unknown_keys = set(user_dict) - set(self._default_dict)
        if unknown_keys:
            raise ValueError(f"Unknown config keys: {unknown_keys}")

    def load(self, user_opt=None) -> config:
        """
        Load the configuration, merging user options with default values.
        """
        if user_opt is None:
            user_dict = {}
        elif isinstance(user_opt, config):
            user_dict = vars(user_opt)
        elif isinstance(user_opt, dict):
            user_dict = user_opt
        else:
            raise TypeError("user_opt must be dict, config(SimpleNamespace) or None")

        self._validate_keys(user_dict)
        merged = {**self._default_dict, **user_dict}
        return config(**merged)
