

# ============================================================================
# Insolvency Resolution Plan Verification Functions (IBC 2016)
# ============================================================================

def create_insolvency_matter(corporate_debtor_name: str, resolution_applicant_name: str = None,
                               rp_name: str = None, insolvency_type: str = 'cirp',
                               model: str = 'anthropic/claude-sonnet-4-6') -> int:
    """Create a new insolvency matter for resolution plan verification."""
    log.info("Creating insolvency matter | cd=%s", corporate_debtor_name)
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO insolvency_matters (corporate_debtor_name, resolution_applicant_name,
                rp_name, insolvency_type, status, model)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (corporate_debtor_name, resolution_applicant_name, rp_name, insolvency_type, model)
        )
        matter_id = cursor.lastrowid
        # Create results row
        conn.execute(
            "INSERT INTO insolvency_results (matter_id) VALUES (?)",
            (matter_id,)
        )
        return matter_id


def get_insolvency_matter(matter_id: int) -> dict:
    """Fetch single insolvency matter with results."""
    log.debug("Fetching insolvency matter | matter_id=%s", matter_id)
    with get_db() as conn:
        row = conn.execute(
            """SELECT im.*, ir.* FROM insolvency_matters im
               LEFT JOIN insolvency_results ir ON im.id = ir.matter_id
               WHERE im.id = ? AND im.archived = 0""",
            (matter_id,)
        ).fetchone()
    return dict(row) if row else None


def list_insolvency_matters(include_archived: bool = False) -> list:
    """List all insolvency matters."""
    log.debug("Listing insolvency matters | archived=%s", include_archived)
    with get_db() as conn:
        if include_archived:
            rows = conn.execute(
                "SELECT * FROM insolvency_matters ORDER BY created_at DESC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM insolvency_matters WHERE archived = 0 ORDER BY created_at DESC"
            ).fetchall()
    return [dict(r) for r in rows]


def update_matter_status(matter_id: int, status: str, error_message: str = None):
    """Update matter status."""
    log.info("Updating matter status | matter_id=%s | status=%s", matter_id, status)
    with get_db() as conn:
        if error_message:
            conn.execute(
                """UPDATE insolvency_matters SET status = ?, error_message = ?,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?""",
                (status, error_message, matter_id)
            )
        else:
            conn.execute(
                """UPDATE insolvency_matters SET status = ?,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?""",
                (status, matter_id)
            )


def attach_matter_document(matter_id: int, doc_id: int, document_type: str) -> int:
    """Attach a document to an insolvency matter."""
    log.info("Attaching document | matter_id=%s | doc_id=%s | type=%s", matter_id, doc_id, document_type)
    with get_db() as conn:
        cursor = conn.execute(
            "INSERT INTO matter_documents (matter_id, doc_id, document_type) VALUES (?, ?, ?)",
            (matter_id, doc_id, document_type)
        )
        return cursor.lastrowid


def get_matter_documents(matter_id: int) -> list:
    """Get all documents attached to an insolvency matter."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT md.*, d.original_filename, d.file_path FROM matter_documents md
               LEFT JOIN documents d ON md.doc_id = d.id
               WHERE md.matter_id = ?""",
            (matter_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def update_document_extraction(matter_doc_id: int, extraction_output: str, status: str = 'done'):
    """Update extraction results for a matter document."""
    log.info("Updating document extraction | matter_doc_id=%s", matter_doc_id)
    with get_db() as conn:
        conn.execute(
            """UPDATE matter_documents SET extraction_output = ?, extraction_status = ?
               WHERE id = ?""",
            (extraction_output, status, matter_doc_id)
        )


# Creditor Claims

def add_creditor_claim(matter_id: int, creditor_name: str, creditor_class: str,
                       claim_amount: float, admitted_amount: float = None,
                       is_secured: bool = False, security_value: float = None) -> int:
    """Add a creditor claim for waterfall calculation."""
    with get_db() as conn:
        cursor = conn.execute(
            """INSERT INTO creditor_claims
               (matter_id, creditor_name, creditor_class, claim_amount, admitted_amount,
                is_secured, security_value)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (matter_id, creditor_name, creditor_class, claim_amount, admitted_amount,
             1 if is_secured else 0, security_value)
        )
        return cursor.lastrowid


def get_creditor_claims(matter_id: int) -> list:
    """Get all creditor claims for a matter."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM creditor_claims WHERE matter_id = ? ORDER BY creditor_class, priority_within_class",
            (matter_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def clear_creditor_claims(matter_id: int):
    """Clear all creditor claims for a matter."""
    with get_db() as conn:
        conn.execute("DELETE FROM creditor_claims WHERE matter_id = ?", (matter_id,))


# Results Storage

def save_section_29a_report(matter_id: int, report_json: str, is_eligible: bool, score: int):
    """Save Section 29A eligibility report."""
    log.info("Saving Section 29A report | matter_id=%s", matter_id)
    with get_db() as conn:
        conn.execute(
            """UPDATE insolvency_results SET section_29a_report = ?,
               section_29a_eligible = ?, section_29a_score = ?,
               updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE matter_id = ?""",
            (report_json, 1 if is_eligible else 0, score, matter_id)
        )


def save_reg38_compliance_report(matter_id: int, report_json: str, score: int):
    """Save Regulation 38 compliance report."""
    log.info("Saving Reg 38 compliance report | matter_id=%s", matter_id)
    with get_db() as conn:
        conn.execute(
            """UPDATE insolvency_results SET reg38_compliance_report = ?,
               reg38_compliance_score = ?,
               updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE matter_id = ?""",
            (report_json, score, matter_id)
        )


def save_financial_assessment(matter_id: int, assessment_json: str, score: int):
    """Save financial viability assessment."""
    log.info("Saving financial assessment | matter_id=%s", matter_id)
    with get_db() as conn:
        conn.execute(
            """UPDATE insolvency_results SET financial_assessment = ?,
               financial_viability_score = ?,
               updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE matter_id = ?""",
            (assessment_json, score, matter_id)
        )


def save_liquidation_waterfall(matter_id: int, waterfall_json: str):
    """Save liquidation waterfall calculation."""
    log.info("Saving liquidation waterfall | matter_id=%s", matter_id)
    with get_db() as conn:
        conn.execute(
            """UPDATE insolvency_results SET liquidation_waterfall = ?,
               updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE matter_id = ?""",
            (waterfall_json, matter_id)
        )


def save_verification_report(matter_id: int, report_json: str, overall_score: int,
                               recommendation: str, reasoning: str):
    """Save final verification report."""
    log.info("Saving verification report | matter_id=%s", matter_id)
    with get_db() as conn:
        conn.execute(
            """UPDATE insolvency_results SET verification_report = ?,
               overall_compliance_score = ?, recommendation = ?, recommendation_reasoning = ?,
               updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE matter_id = ?""",
            (report_json, overall_score, recommendation, reasoning, matter_id)
        )


# Archive / Restore

def archive_insolvency_matter(matter_id: int):
    """Soft-delete: archive an insolvency matter."""
    log.info("Archiving insolvency matter | matter_id=%s", matter_id)
    with get_db() as conn:
        conn.execute(
            """UPDATE insolvency_matters SET archived = 1, archived_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
               WHERE id = ?""",
            (matter_id,)
        )


def restore_insolvency_matter(matter_id: int):
    """Restore an archived insolvency matter."""
    log.info("Restoring insolvency matter | matter_id=%s", matter_id)
    with get_db() as conn:
        conn.execute(
            "UPDATE insolvency_matters SET archived = 0, archived_at = NULL WHERE id = ?",
            (matter_id,)
        )


def purge_insolvency_matter(matter_id: int):
    """Permanently delete an archived insolvency matter."""
    log.info("Purging insolvency matter | matter_id=%s", matter_id)
    with get_db() as conn:
        conn.execute("DELETE FROM insolvency_matters WHERE id = ? AND archived = 1", (matter_id,))
