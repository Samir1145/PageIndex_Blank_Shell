import { useState, useRef, useEffect, useCallback } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import 'react-pdf/dist/Page/AnnotationLayer.css';
import 'react-pdf/dist/Page/TextLayer.css';
import './App.css';

const API = 'http://localhost:8000';


pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url,
).toString();

// ---------------------------------------------------------------------------
// Tree Node Component
// ---------------------------------------------------------------------------
const TreeNode = ({
  node, level = 0, onNodeClick, activePage,
  annotations, editingAnnotationNodeId, setEditingAnnotationNodeId,
  annotationDraft, setAnnotationDraft, onAnnotationSave,
}) => {
  const [isExpanded, setIsExpanded] = useState(true);
  const [analysisExpanded, setAnalysisExpanded] = useState(false);
  const hasChildren = node.nodes && node.nodes.length > 0;
  const startPage = node.start_index;
  const nodeId = node.node_id;
  const isActive = activePage !== null &&
    startPage <= activePage && activePage <= (node.end_index ?? startPage);

  const existingAnnotation = annotations?.find(a => a.node_id === nodeId);
  const isEditing = editingAnnotationNodeId === nodeId;

  const handleClick = () => {
    if (hasChildren) setIsExpanded(e => !e);
    if (startPage) onNodeClick?.(startPage);
  };

  const handleAnnotationEdit = (e) => {
    e.stopPropagation();
    setAnnotationDraft(existingAnnotation?.body || '');
    setEditingAnnotationNodeId(nodeId);
  };

  const childProps = {
    annotations, editingAnnotationNodeId, setEditingAnnotationNodeId,
    annotationDraft, setAnnotationDraft, onAnnotationSave,
  };

  return (
    <div className="tree-node">
      <div
        className={`node-content ${hasChildren ? 'has-children' : ''} ${isActive ? 'node-active' : ''}`}
        style={{ paddingLeft: `${level * 20 + 12}px` }}
      >
        <div className="node-header" onClick={handleClick}>
          {hasChildren && (
            <span className={`expand-icon ${isExpanded ? 'expanded' : ''}`}>▼</span>
          )}
          {!hasChildren && <span className="leaf-icon">📄</span>}
          <div className="node-title">{node.title}</div>
          <div className="node-meta">
            {node.node_id && <span className="node-id">ID: {node.node_id}</span>}
            <span className="node-pages">p.{node.start_index}–{node.end_index}</span>
          </div>
          {onAnnotationSave && (
            <button
              className={`annotation-edit-btn${existingAnnotation ? ' has-annotation' : ''}`}
              onClick={handleAnnotationEdit}
              title={existingAnnotation ? 'Edit note' : 'Add note'}
            >
              <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
              </svg>
            </button>
          )}
        </div>

        {isEditing && (
          <div className="annotation-editor" onClick={e => e.stopPropagation()}>
            <textarea
              className="annotation-textarea"
              value={annotationDraft}
              onChange={e => setAnnotationDraft(e.target.value)}
              placeholder="Add a note for this section…"
              autoFocus
              rows={3}
            />
            <div className="annotation-editor-actions">
              <button
                className="annotation-save-btn"
                onClick={(e) => { e.stopPropagation(); onAnnotationSave(nodeId, startPage, node.title, annotationDraft); }}
              >Save</button>
              <button
                className="annotation-cancel-btn"
                onClick={(e) => { e.stopPropagation(); setEditingAnnotationNodeId(null); }}
              >Cancel</button>
              {existingAnnotation && (
                <button
                  className="annotation-delete-btn"
                  onClick={(e) => { e.stopPropagation(); onAnnotationSave(nodeId, startPage, node.title, ''); }}
                >Delete note</button>
              )}
            </div>
          </div>
        )}

        {!isEditing && existingAnnotation && (
          <div className={`annotation-body${existingAnnotation.is_orphan ? ' orphan' : ''}`}>
            {!!existingAnnotation.is_orphan && (
              <span className="annotation-orphan-badge">re-anchored</span>
            )}
            {existingAnnotation.body}
          </div>
        )}

        {hasChildren && isExpanded && (
          <div className="node-children">
            {node.nodes.map((child, i) => (
              <TreeNode key={i} node={child} level={level + 1}
                onNodeClick={onNodeClick} activePage={activePage}
                {...childProps}
              />
            ))}
          </div>
        )}
      </div>
      {(node.summary || node.section_type || node.key_facts?.length || node.citations?.length || node.timeline_events?.length) && (
        <div className="node-analysis" style={{ paddingLeft: `${level * 20 + 24}px` }}>
          <div className="node-analysis-header" onClick={() => setAnalysisExpanded(v => !v)}>
            {node.section_type && node.section_type !== 'other' && (
              <span className={`node-section-type ${node.section_type}`}>{node.section_type.replace('_', ' ')}</span>
            )}
            {node.importance_score != null && (
              <span className="node-importance" title={`Importance: ${node.importance_score}/10`}>
                {'●'.repeat(Math.round((node.importance_score / 10) * 5))}{'○'.repeat(5 - Math.round((node.importance_score / 10) * 5))}
              </span>
            )}
            {node.summary && <span className="node-summary-inline">{node.summary}</span>}
            {(node.key_facts?.length > 0 || node.citations?.length > 0 || node.timeline_events?.length > 0) && (
              <span className={`node-analysis-chevron ${analysisExpanded ? 'expanded' : ''}`}>›</span>
            )}
          </div>

          {analysisExpanded && (
            <div className="node-analysis-detail">
              {node.key_facts?.length > 0 && (
                <div className="node-analysis-section">
                  <div className="node-analysis-section-label">Key Facts</div>
                  <ul className="node-facts-list">
                    {node.key_facts.map((f, i) => <li key={i}>{f}</li>)}
                  </ul>
                </div>
              )}
              {node.citations?.length > 0 && (
                <div className="node-analysis-section">
                  <div className="node-analysis-section-label">Citations</div>
                  <div className="node-citations-list">
                    {node.citations.map((c, i) => (
                      <div key={i} className="node-citation-item">
                        <span className={`node-citation-type ${c.type}`}>{c.type}</span>
                        <span className="node-citation-text">{c.citation}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {node.timeline_events?.length > 0 && (
                <div className="node-analysis-section">
                  <div className="node-analysis-section-label">Timeline</div>
                  <div className="node-timeline-list">
                    {node.timeline_events.map((e, i) => (
                      <div key={i} className="node-timeline-item">
                        <span className="node-timeline-date">{e.date}</span>
                        <span className="node-timeline-event">{e.event}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
function formatDocDate(iso) {
  if (!iso) return '';
  return new Date(iso).toLocaleString('en-GB', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

function formatShortDate(iso) {
  if (!iso) return '';
  return new Date(iso).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
}

// ---------------------------------------------------------------------------
// Main App
// ---------------------------------------------------------------------------
export default function App() {
  // Navigation
  const [view, setView] = useState('dashboard'); // 'dashboard' | 'workspace' | 'document'

  // Domain config (loaded from /api/config)
  const [domainConfig, setDomainConfig] = useState(null);

  // Workspaces
  const [workspaces, setWorkspaces] = useState([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState(null);
  const [activeWorkspace, setActiveWorkspace] = useState(null);
  const [createWsOpen, setCreateWsOpen] = useState(false);
  const [createWsName, setCreateWsName] = useState('');
  const [createWsDesc, setCreateWsDesc] = useState('');
  const [wsCreating, setWsCreating] = useState(false);
  const [wsUploadRole, setWsUploadRole] = useState('document');
  const [deleteWsConfirm, setDeleteWsConfirm] = useState(null); // ws id pending delete
  const [textModalOpen, setTextModalOpen] = useState(false);
  const [textModalPages, setTextModalPages] = useState([]);
  // Doc context menu
  const [docMenuId, setDocMenuId] = useState(null);
  const [renamingDocId, setRenamingDocId] = useState(null);
  const [renameValue, setRenameValue] = useState('');
  const [deleteConfirmDocId, setDeleteConfirmDocId] = useState(null);
  // Folders
  const [folders, setFolders] = useState([]);
  const [activeFolderId, setActiveFolderId] = useState(null); // null = All Documents
  const [folderMenuId, setFolderMenuId] = useState(null);
  const [renamingFolderId, setRenamingFolderId] = useState(null);
  const [folderRenameValue, setFolderRenameValue] = useState('');
  const [newFolderMode, setNewFolderMode] = useState(false);
  const [newFolderName, setNewFolderName] = useState('');
  const [movingDocId, setMovingDocId] = useState(null); // doc id for move-to-folder submenu

  // Documents
  const [documents, setDocuments] = useState([]);
  const [error, setError] = useState(null);

  // Active document
  const [activeDocId, setActiveDocId] = useState(null);
  const [activeDocDetails, setActiveDocDetails] = useState(null);

  // Library search
  const [librarySearch, setLibrarySearch] = useState('');

  // Upload state
  const [uploadState, setUploadState] = useState(null);
  const [uploadingDocId, setUploadingDocId] = useState(null);
  const pdfInputRef = useRef(null);
  const pollIntervalsRef = useRef({});

  // PDF viewer
  const [pdfPage, setPdfPage] = useState(1);
  const [numPages, setNumPages] = useState(null);
  const [pdfWidth, setPdfWidth] = useState(null);
  const pdfContainerRef = useRef(null);
  const pdfPageRefs = useRef({});

  // PDF toolbar
  const [pdfTool, setPdfTool] = useState('cursor');
  const [highlightColor, setHighlightColor] = useState('yellow');
  const [pendingPin, setPendingPin] = useState(null);
  const [activePinId, setActivePinId] = useState(null);
  const [pinDraft, setPinDraft] = useState('');
  const [highlightedPage, setHighlightedPage] = useState(null);

  // Search
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState(null);
  const [searchMatches, setSearchMatches] = useState([]);
  const [searchMatchIdx, setSearchMatchIdx] = useState(0);
  const searchInputRef = useRef(null);

  // Annotations
  const [annotations, setAnnotations] = useState([]);
  const [editingAnnotationNodeId, setEditingAnnotationNodeId] = useState(null);
  const [annotationDraft, setAnnotationDraft] = useState('');

  // Content panel
  const [docViewMode, setDocViewMode] = useState('index');
  const [contentPanelWidth, setContentPanelWidth] = useState(null);
  const [contentPanelCollapsed, setContentPanelCollapsed] = useState(false);
  const resizeDragRef = useRef(null);

  // Right panel mode toggle — 'pageindex' | 'grobid'
  const [rightPanelMode, setRightPanelMode] = useState('pageindex');

  // GROBID sections
  const [grobidSections, setGrobidSections] = useState([]);
  const [grobidRawXml, setGrobidRawXml] = useState('');
  const [grobidView, setGrobidView] = useState('sections'); // 'sections' | 'xml'
  const [grobidNotes, setGrobidNotes] = useState({}); // section.id → note string
  const [grobidExpandedId, setGrobidExpandedId] = useState(null); // expanded card id
  const [grobidExtracting, setGrobidExtracting] = useState(false);
  const [grobidStatus, setGrobidStatus] = useState('unknown');
  const [grobidActiveId, setGrobidActiveId] = useState(null); // section id

  // Notes
  const [notesFilter, setNotesFilter] = useState('all');
  const [notesGenerating, setNotesGenerating] = useState(false);
  const notesGenPollRef = useRef(null);
  const [notesAddOpen, setNotesAddOpen] = useState(false);
  const [notesAddPage, setNotesAddPage] = useState('');
  const [notesAddBody, setNotesAddBody] = useState('');

  // Analysis
  const [analysisData, setAnalysisData] = useState(null);
  const [analysisGenerating, setAnalysisGenerating] = useState(false);
  const analysisGenPollRef = useRef(null);
  const [analysisSection, setAnalysisSection] = useState('facts');

  // Schema extraction state
  const [schemaTemplates, setSchemaTemplates] = useState(null);
  const [activeSchema, setActiveSchema] = useState(null);
  const [schemaExtracting, setSchemaExtracting] = useState(false);
  const [schemaExtractionResults, setSchemaExtractionResults] = useState(null);
  const [schemaReviewOpen, setSchemaReviewOpen] = useState(false);
  const [schemaReviewSamples, setSchemaReviewSamples] = useState(null);

  // Logs
  const [logs, setLogs] = useState([]);
  const [logsOpen, setLogsOpen] = useState(false);
  const [beaconHovered, setBeaconHovered] = useState(false);
  const logEndRef = useRef(null);
  const lastLogIdRef = useRef(0);

  // Theme
  const [theme, setTheme] = useState(() => localStorage.getItem('pi-theme') || 'light');
  const toggleTheme = useCallback(() => {
    setTheme(t => {
      const next = t === 'dark' ? 'light' : 'dark';
      localStorage.setItem('pi-theme', next);
      return next;
    });
  }, []);

  // ---------------------------------------------------------------------------
  // Domain config + Workspaces
  // ---------------------------------------------------------------------------
  const fetchDomainConfig = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/config`);
      if (res.ok) setDomainConfig(await res.json());
    } catch { /* server not ready */ }
  }, []);

  const fetchWorkspaces = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/workspaces`);
      if (res.ok) setWorkspaces(await res.json());
    } catch { /* server not ready */ }
  }, []);

  const fetchActiveWorkspace = useCallback(async (id) => {
    try {
      const res = await fetch(`${API}/api/workspaces/${id}`);
      if (res.ok) setActiveWorkspace(await res.json());
    } catch { /* ignore */ }
  }, []);

  useEffect(() => {
    fetchDomainConfig();
    fetchWorkspaces();
    fetchSchemaTemplates();
  }, [fetchDomainConfig, fetchWorkspaces]);

  // Schema template management
  const fetchSchemaTemplates = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/schema/templates`);
      if (res.ok) {
        const data = await res.json();
        setSchemaTemplates(data.templates || {});
      }
    } catch { /* ignore */ }
  }, []);

  const fetchSchemaTemplate = useCallback(async (schemaName) => {
    try {
      const res = await fetch(`${API}/api/schema/templates/${schemaName}`);
      if (res.ok) {
        setActiveSchema(await res.json());
      }
    } catch { /* ignore */ }
  }, []);

  const extractSchemaFromSamples = useCallback(async (samples, targetSchema = null) => {
    setSchemaExtracting(true);
    try {
      const res = await fetch(`${API}/api/schema/extract`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          samples: samples,
          target_schema: targetSchema
        }),
      });
      if (res.ok) {
        const result = await res.json();
        setSchemaExtractionResults(result);
        setSchemaReviewSamples(samples);
        setSchemaReviewOpen(true);
        return result;
      }
      return { success: false, errors: ['Extraction failed'] };
    } catch (e) {
      return { success: false, errors: [e.message] };
    } finally {
      setSchemaExtracting(false);
    }
  }, []);


  const validateSchemaAgainstTemplate = useCallback(async (extractedSchema, templateName) => {
    try {
      const res = await fetch(`${API}/api/schema/validate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          extracted_schema: extractedSchema,
          template_name: templateName
        }),
      });
      if (res.ok) return await res.json();
    } catch { /* ignore */ }
    return { valid: false, differences: [], missing_fields: [], extra_fields: [] };
  }, []);

  const handleCreateWorkspace = useCallback(async () => {
    if (!createWsName.trim()) return;
    setWsCreating(true);
    try {
      const res = await fetch(`${API}/api/workspaces`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: createWsName.trim(), description: createWsDesc.trim() }),
      });
      if (res.ok) {
        const ws = await res.json();
        await fetchWorkspaces();
        setCreateWsOpen(false);
        setCreateWsName('');
        setCreateWsDesc('');
        // Navigate into the newly created workspace
        setActiveWorkspaceId(ws.id);
        setActiveWorkspace(ws);
        setView('workspace');
      }
    } catch (err) {
      console.error('Handle create workspace error:', err);
    }
    setWsCreating(false);
  }, [createWsName, createWsDesc, fetchWorkspaces]);

  const handleOpenWorkspace = useCallback((ws) => {
    setActiveWorkspaceId(ws.id);
    setActiveWorkspace(ws);
    setView('workspace');
    fetchActiveWorkspace(ws.id);
  }, [fetchActiveWorkspace]);

  const handleDeleteWorkspace = useCallback(async (wsId) => {
    await fetch(`${API}/api/workspaces/${wsId}`, { method: 'DELETE' }).catch(() => {});
    setDeleteWsConfirm(null);
    await fetchWorkspaces();
  }, [fetchWorkspaces]);

  const handleAddDocToWorkspace = useCallback(async (docId, role) => {
    if (!activeWorkspaceId) return;
    await fetch(`${API}/api/workspaces/${activeWorkspaceId}/documents`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doc_id: docId, role }),
    }).catch(() => {});
    fetchActiveWorkspace(activeWorkspaceId);
  }, [activeWorkspaceId, fetchActiveWorkspace]);

  const handleRemoveDocFromWorkspace = useCallback(async (docId) => {
    if (!activeWorkspaceId) return;
    await fetch(`${API}/api/workspaces/${activeWorkspaceId}/documents/${docId}`, { method: 'DELETE' }).catch(() => {});
    fetchActiveWorkspace(activeWorkspaceId);
  }, [activeWorkspaceId, fetchActiveWorkspace]);

  // Open a document — sets view to 'document'
  const openDocument = useCallback((docId) => {
    setActiveDocId(docId);
    setNumPages(null);
    pdfPageRefs.current = {};
    // Stay in current view — layout handles both workspace and library contexts
    setView(v => v === 'workspace' ? 'workspace' : 'document');
  }, []);

  // ---------------------------------------------------------------------------
  // Documents
  // ---------------------------------------------------------------------------
  const fetchDocuments = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/documents`);
      const data = await res.json();
      setDocuments(data.documents || []);
    } catch { /* server not ready yet */ }
  }, []);

  useEffect(() => { fetchDocuments(); }, [fetchDocuments]);

  const fetchFolders = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/folders`);
      const data = await res.json();
      setFolders(data.folders || []);
    } catch { /* ignore */ }
  }, []);

  useEffect(() => { fetchFolders(); }, [fetchFolders]);

  const handleCreateFolder = useCallback(async (name) => {
    if (!name.trim()) return;
    await fetch(`${API}/api/folders`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: name.trim() }),
    });
    setNewFolderMode(false);
    setNewFolderName('');
    await fetchFolders();
  }, [fetchFolders]);

  const handleRenameFolder = useCallback(async (folderId) => {
    const name = folderRenameValue.trim();
    if (!name) { setRenamingFolderId(null); return; }
    await fetch(`${API}/api/folders/${folderId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name }),
    });
    setRenamingFolderId(null);
    setFolderMenuId(null);
    await fetchFolders();
  }, [folderRenameValue, fetchFolders]);

  const handleDeleteFolder = useCallback(async (folderId) => {
    await fetch(`${API}/api/folders/${folderId}`, { method: 'DELETE' });
    if (activeFolderId === folderId) setActiveFolderId(null);
    setFolderMenuId(null);
    await fetchFolders();
    await fetchDocuments(); // docs moved to root, refresh list
  }, [activeFolderId, fetchFolders, fetchDocuments]);

  const handleMoveDoc = useCallback(async (docId, folderId) => {
    await fetch(`${API}/api/documents/${docId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ folder_id: folderId }),
    });
    setMovingDocId(null);
    setDocMenuId(null);
    setDocuments(prev => prev.map(d => d.id === docId ? { ...d, folder_id: folderId } : d));
  }, []);

  const startPolling = useCallback((docId) => {
    if (pollIntervalsRef.current[docId]) return;
    pollIntervalsRef.current[docId] = setInterval(async () => {
      try {
        const res = await fetch(`${API}/api/documents/${docId}/status`);
        const data = await res.json();
        setDocuments(prev => prev.map(d => d.id === docId ? { ...d, ...data } : d));
        // Keep activeDocDetails.status in sync
        setActiveDocDetails(prev => prev && prev.id === docId ? { ...prev, ...data } : prev);
        if (data.status === 'done' || data.status === 'failed' || data.status === 'parsed') {
          clearInterval(pollIntervalsRef.current[docId]);
          delete pollIntervalsRef.current[docId];
          if (data.status === 'done') {
            setUploadingDocId(null);
            // If in a workspace, auto-link the uploaded doc
            if (activeWorkspaceId) {
              handleAddDocToWorkspace(docId, wsUploadRole || 'document');
            }
            // Re-fetch full doc details to get the tree
            fetch(`${API}/api/documents/${docId}`)
              .then(r => r.json())
              .then(d => setActiveDocDetails(prev => prev && prev.id === docId ? d : prev))
              .catch(() => {});
          }
        }
      } catch { /* ignore */ }
    }, 2000);
  }, [activeWorkspaceId, wsUploadRole, handleAddDocToWorkspace]);

  useEffect(() => {
    documents.forEach(doc => {
      if (['processing', 'parsing', 'structuring'].includes(doc.status)) {
        startPolling(doc.id);
      }
    });
  }, [documents, startPolling]);

  useEffect(() => {
    return () => { Object.values(pollIntervalsRef.current).forEach(clearInterval); };
  }, []);

  // Close ⋯ menus on outside click
  useEffect(() => {
    if (!docMenuId && !folderMenuId) return;
    const close = () => { setDocMenuId(null); setFolderMenuId(null); setMovingDocId(null); };
    document.addEventListener('click', close);
    return () => document.removeEventListener('click', close);
  }, [docMenuId, folderMenuId]);

  const handleTriggerParse = useCallback(async () => {
    if (!activeDocId) return;
    try {
      const res = await fetch(`${API}/api/documents/${activeDocId}/run/parse`, { method: 'POST' });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        setError(`Extract failed: ${body.error || res.statusText}`);
        return;
      }
      setDocuments(prev => prev.map(d => d.id === activeDocId ? { ...d, status: 'parsing' } : d));
      setActiveDocDetails(prev => prev ? { ...prev, status: 'parsing' } : prev);
      startPolling(activeDocId);
    } catch (e) {
      setError(`Extract failed: ${e.message}`);
    }
  }, [activeDocId, startPolling]);

  const handleTriggerStructure = useCallback(async () => {
    if (!activeDocId) return;
    try {
      const res = await fetch(`${API}/api/documents/${activeDocId}/run/structure`, { method: 'POST' });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        setError(`Index failed: ${body.error || res.statusText}`);
        return;
      }
      setDocuments(prev => prev.map(d => d.id === activeDocId ? { ...d, status: 'structuring' } : d));
      setActiveDocDetails(prev => prev ? { ...prev, status: 'structuring' } : prev);
      startPolling(activeDocId);
    } catch (e) {
      setError(`Index failed: ${e.message}`);
    }
  }, [activeDocId, startPolling]);

  const handleCancelProcessing = useCallback(async () => {
    if (!activeDocId) return;
    await fetch(`${API}/api/documents/${activeDocId}/process`, { method: 'DELETE' }).catch(() => {});
    // Polling will pick up the reverted status
  }, [activeDocId]);

  const handleDeleteDoc = useCallback(async (docId) => {
    await fetch(`${API}/api/documents/${docId}`, { method: 'DELETE' });
    setDeleteConfirmDocId(null);
    setDocMenuId(null);
    if (activeDocId === docId) { setActiveDocId(null); setActiveDocDetails(null); }
    await fetchDocuments();
    if (activeWorkspaceId) fetchActiveWorkspace(activeWorkspaceId);
  }, [activeDocId, activeWorkspaceId, fetchDocuments, fetchActiveWorkspace]);

  const handleRenameDoc = useCallback(async (docId) => {
    const name = renameValue.trim();
    if (!name) return;
    const res = await fetch(`${API}/api/documents/${docId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ original_filename: name }),
    });
    if (res.ok) {
      setDocuments(prev => prev.map(d => d.id === docId ? { ...d, original_filename: name } : d));
      if (activeDocId === docId) setActiveDocDetails(prev => prev ? { ...prev, original_filename: name } : prev);
    }
    setRenamingDocId(null);
    setDocMenuId(null);
  }, [renameValue, activeDocId]);

  const handleOpenTextModal = useCallback(async () => {
    if (!activeDocId) return;
    setTextModalOpen(true);
    setTextModalPages([]);
    try {
      const res = await fetch(`${API}/api/documents/${activeDocId}/text?page=all`);
      const data = await res.json();
      setTextModalPages(data.pages || []);
    } catch { setTextModalPages(null); }
  }, [activeDocId]);

  // ---------------------------------------------------------------------------
  // Upload
  // ---------------------------------------------------------------------------
  const handleUpload = async (file, role) => {
    if (!file) return;
    setError(null);
    setUploadState('uploading');
    try {
      const health = await fetch(`${API}/health`, { method: 'HEAD' });
      if (!health.ok) throw new Error('Backend not reachable');
    } catch {
      setUploadState('error');
      setError('Backend not running. Start with: python3 server.py');
      return;
    }
    const formData = new FormData();
    formData.append('pdf', file);
    try {
      const res = await fetch(`${API}/api/documents/upload`, { method: 'POST', body: formData });
      if (!res.ok) throw new Error('Upload failed');
      const newDoc = await res.json();
      await fetchDocuments();
      setUploadingDocId(newDoc.id);
      setWsUploadRole(role || 'document');
      setUploadState(null);
      // If in a workspace, link immediately (don't wait for processing)
      if (activeWorkspaceId) {
        await handleAddDocToWorkspace(newDoc.id, role || wsUploadRole || 'document');
      }
      // Open PDF immediately — processing is manual
      openDocument(newDoc.id);
    } catch (e) {
      setUploadState('error');
      setError('Upload failed: ' + e.message);
    }
  };

  const handleFileSelect = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = '';
    await handleUpload(file, wsUploadRole);
  };

  // ---------------------------------------------------------------------------
  // Active document loading
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (!activeDocId) { setActiveDocDetails(null); return; }
    fetch(`${API}/api/documents/${activeDocId}`)
      .then(r => r.json())
      .then(data => setActiveDocDetails(data))
      .catch(() => setActiveDocDetails(null));
    setDocViewMode('index');
    setNotesFilter('all');
    setNotesAddOpen(false);
    setNotesGenerating(false);
    if (notesGenPollRef.current) { clearInterval(notesGenPollRef.current); notesGenPollRef.current = null; }
    setAnalysisData(null);
    setAnalysisGenerating(false);
    setAnalysisSection('facts');
    if (analysisGenPollRef.current) { clearInterval(analysisGenPollRef.current); analysisGenPollRef.current = null; }
  }, [activeDocId]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------------------------------------------------------------------
  // PDF viewer
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const el = pdfContainerRef.current;
    if (!el) return;
    const update = () => setPdfWidth(el.clientWidth);
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
  }, [activeDocId]);

  useEffect(() => {
    if (!numPages || !pdfContainerRef.current) return;
    const container = pdfContainerRef.current;
    const ratios = {};
    const observer = new IntersectionObserver(entries => {
      entries.forEach(e => {
        const p = parseInt(e.target.dataset.pageNum, 10);
        ratios[p] = e.intersectionRatio;
      });
      let best = null, bestRatio = -1;
      Object.entries(ratios).forEach(([p, r]) => {
        if (r > bestRatio) { bestRatio = r; best = parseInt(p, 10); }
      });
      if (best !== null) setPdfPage(best);
    }, { root: container, threshold: [0, 0.1, 0.25, 0.5, 0.75, 1.0] });
    Object.values(pdfPageRefs.current).forEach(el => { if (el) observer.observe(el); });
    return () => observer.disconnect();
  }, [numPages]);

  const scrollToPage = useCallback((pageNum) => {
    if (!pageNum) return;
    const el = pdfPageRefs.current[pageNum];
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    setHighlightedPage(pageNum);
    setTimeout(() => setHighlightedPage(null), 1800);
  }, []);

  // ---------------------------------------------------------------------------
  // Annotations
  // ---------------------------------------------------------------------------
  useEffect(() => {
    if (!activeDocId) { setAnnotations([]); return; }
    fetch(`${API}/api/documents/${activeDocId}/annotations`)
      .then(r => r.ok ? r.json() : { annotations: [] })
      .then(data => setAnnotations(data.annotations || []))
      .catch(() => setAnnotations([]));
  }, [activeDocId]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleAnnotationSave = useCallback(async (nodeId, pageStart, nodeTitle, body) => {
    if (!activeDocId) return;
    try {
      await fetch(`${API}/api/documents/${activeDocId}/annotations`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ node_id: nodeId, anchor_page: pageStart, anchor_title: nodeTitle, body }),
      });
      const data = await fetch(`${API}/api/documents/${activeDocId}/annotations`).then(r => r.json());
      setAnnotations(data.annotations || []);
    } catch { /* annotation endpoint may not exist */ }
    setEditingAnnotationNodeId(null);
  }, [activeDocId]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------------------------------------------------------------------
  // Highlights & Pins
  // ---------------------------------------------------------------------------
  const handlePdfMouseUp = useCallback((e) => {
    if (pdfTool !== 'highlight') return;
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || !sel.toString().trim()) return;
    const range = sel.getRangeAt(0);
    const pageEl = range.commonAncestorContainer?.parentElement?.closest?.('.react-pdf__Page');
    if (!pageEl) return;
    const pageNum = parseInt(pageEl.dataset.pageNumber || '0');
    if (!pageNum || !activeDocId) return;
    const pageRect = pageEl.getBoundingClientRect();
    const clientRects = Array.from(range.getClientRects()).filter(r => r.width > 0);
    if (!clientRects.length) return;
    const rects = clientRects.map(r => ({
      x: (r.left - pageRect.left) / pageRect.width,
      y: (r.top - pageRect.top) / pageRect.height,
      w: r.width / pageRect.width,
      h: r.height / pageRect.height,
    }));
    const selectedText = sel.toString().trim();
    sel.removeAllRanges();
    fetch(`${API}/api/documents/${activeDocId}/highlights`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ page: pageNum, selected_text: selectedText, color: highlightColor, rect_json: JSON.stringify(rects) }),
    }).then(r => r.json()).then(ann => {
      setAnnotations(prev => [...prev, ann]);
    }).catch(() => {});
  }, [pdfTool, highlightColor, activeDocId]);

  const handlePageClick = useCallback((e, pageNum) => {
    if (pdfTool !== 'pin') return;
    const pageEl = e.currentTarget.querySelector('.react-pdf__Page') || e.currentTarget;
    const pageRect = pageEl.getBoundingClientRect();
    const x_pct = (e.clientX - pageRect.left) / pageRect.width;
    const y_pct = (e.clientY - pageRect.top) / pageRect.height;
    setPendingPin({ page: pageNum, x_pct, y_pct, formX: e.clientX, formY: e.clientY });
    setPinDraft('');
  }, [pdfTool]);

  const savePendingPin = useCallback(() => {
    if (!pendingPin || !activeDocId) return;
    fetch(`${API}/api/documents/${activeDocId}/pins`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ page: pendingPin.page, body: pinDraft, x_pct: pendingPin.x_pct, y_pct: pendingPin.y_pct }),
    }).then(r => r.json()).then(ann => {
      setAnnotations(prev => [...prev, ann]);
      setPendingPin(null);
      setPinDraft('');
    }).catch(() => {});
  }, [pendingPin, pinDraft, activeDocId]);

  // ---------------------------------------------------------------------------
  // Search
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'f') {
        e.preventDefault();
        setSearchOpen(true);
        setTimeout(() => searchInputRef.current?.focus(), 50);
      }
      if (e.key === 'Escape') {
        setSearchOpen(false);
        setSearchQuery('');
        setSearchMatches([]);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const runSearch = useCallback((query) => {
    if (!query.trim()) { setSearchMatches([]); setSearchMatchIdx(0); return; }
    const q = query.toLowerCase();
    const matches = [];
    document.querySelectorAll('.react-pdf__Page').forEach(pageEl => {
      const pageNum = parseInt(pageEl.dataset.pageNumber || '0');
      if (!pageNum) return;
      const pageRect = pageEl.getBoundingClientRect();
      if (!pageRect.width) return;
      pageEl.querySelectorAll('.react-pdf__Page__textContent span').forEach(span => {
        const text = (span.textContent || '').toLowerCase();
        if (text.includes(q)) {
          const r = span.getBoundingClientRect();
          matches.push({
            page: pageNum,
            rects: [{
              x: (r.left - pageRect.left) / pageRect.width,
              y: (r.top - pageRect.top) / pageRect.height,
              w: r.width / pageRect.width,
              h: r.height / pageRect.height,
            }],
          });
        }
      });
    });
    setSearchMatches(matches);
    setSearchMatchIdx(0);
    if (matches.length > 0) scrollToPage(matches[0].page);
  }, [scrollToPage]);

  const goSearchMatch = useCallback((dir) => {
    setSearchMatchIdx(prev => {
      const next = (prev + dir + searchMatches.length) % searchMatches.length;
      if (searchMatches[next]) scrollToPage(searchMatches[next].page);
      return next;
    });
  }, [searchMatches, scrollToPage]);

  // ---------------------------------------------------------------------------
  // Notes
  // ---------------------------------------------------------------------------
  const handleGenerateNotes = useCallback(async () => {
    if (!activeDocId || notesGenerating) return;
    setNotesGenerating(true);
    try {
      await fetch(`${API}/api/documents/${activeDocId}/generate_notes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model: 'ollama/qwen3-coder-next:cloud' }),
      });
    } catch { setNotesGenerating(false); return; }
    notesGenPollRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API}/api/documents/${activeDocId}/status`);
        const data = await res.json();
        if (data.notes_status === 'done' || data.notes_status === 'failed') {
          clearInterval(notesGenPollRef.current); notesGenPollRef.current = null;
          setNotesGenerating(false);
          const annRes = await fetch(`${API}/api/documents/${activeDocId}/annotations`);
          const annData = await annRes.json();
          setAnnotations(annData.annotations || []);
        }
      } catch { /* retry */ }
    }, 2000);
  }, [activeDocId, notesGenerating]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleAddNote = useCallback(async () => {
    if (!activeDocId || !notesAddBody.trim()) return;
    const page = parseInt(notesAddPage) || pdfPage || 1;
    const nodeId = `page-${page}-human-${Date.now()}`;
    await fetch(`${API}/api/documents/${activeDocId}/annotations`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ node_id: nodeId, anchor_page: page, anchor_title: `Page ${page}`, anchor_path: '', body: notesAddBody.trim() }),
    }).catch(() => {});
    const data = await fetch(`${API}/api/documents/${activeDocId}/annotations`).then(r => r.json()).catch(() => ({ annotations: [] }));
    setAnnotations(data.annotations || []);
    setNotesAddOpen(false);
    setNotesAddPage('');
    setNotesAddBody('');
  }, [activeDocId, notesAddPage, notesAddBody, pdfPage]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------------------------------------------------------------------
  // Analysis
  // ---------------------------------------------------------------------------
  const handleRunAnalysis = useCallback(async () => {
    if (!activeDocId || analysisGenerating) return;
    setAnalysisGenerating(true);
    try {
      await fetch(`${API}/api/documents/${activeDocId}/analyse`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model: 'ollama/qwen3-coder-next:cloud' }),
      });
    } catch { setAnalysisGenerating(false); return; }
    analysisGenPollRef.current = setInterval(async () => {
      try {
        const res = await fetch(`${API}/api/documents/${activeDocId}/analysis`);
        const data = await res.json();
        if (data.analysis_status === 'done' || data.analysis_status === 'failed') {
          clearInterval(analysisGenPollRef.current); analysisGenPollRef.current = null;
          setAnalysisGenerating(false);
          if (data.analysis_status === 'done') setAnalysisData(data);
        }
      } catch { /* retry */ }
    }, 2500);
  }, [activeDocId, analysisGenerating]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!activeDocId) { setAnalysisData(null); return; }
    fetch(`${API}/api/documents/${activeDocId}/analysis`)
      .then(r => r.ok ? r.json() : null)
      .then(data => {
        if (data && data.analysis_status === 'done') setAnalysisData(data);
        else setAnalysisData(null);
      })
      .catch(() => setAnalysisData(null));
  }, [activeDocId]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---------------------------------------------------------------------------
  // Resize handle
  // ---------------------------------------------------------------------------
  const handleResizeMouseDown = useCallback((e) => {
    e.preventDefault();
    const contentEl = document.querySelector('.content-panel');
    const startWidth = contentEl ? contentEl.getBoundingClientRect().width : 380;
    resizeDragRef.current = { startX: e.clientX, startWidth };
    const onMove = (ev) => {
      if (!resizeDragRef.current) return;
      const delta = resizeDragRef.current.startX - ev.clientX;
      const next = Math.max(240, Math.min(700, resizeDragRef.current.startWidth + delta));
      setContentPanelWidth(next);
    };
    const onUp = () => {
      resizeDragRef.current = null;
      document.removeEventListener('mousemove', onMove);
      document.removeEventListener('mouseup', onUp);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
    document.addEventListener('mousemove', onMove);
    document.addEventListener('mouseup', onUp);
  }, []);

  // ---------------------------------------------------------------------------
  // GROBID Handlers
  // ---------------------------------------------------------------------------
  const handleGrobidExtract = useCallback(async () => {
    if (!activeDocId) return;
    setGrobidExtracting(true);
    try {
      const res = await fetch(`${API}/api/documents/${activeDocId}/grobid-extract`, {
        method: 'POST'
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || 'GROBID extraction failed');
      setGrobidRawXml(data.tei_xml || '');
      setGrobidView('sections');
      setGrobidStatus('connected');
      // Re-fetch from DB to get proper id fields
      const secRes = await fetch(`${API}/api/documents/${activeDocId}/grobid-sections`);
      const secData = await secRes.json();
      const secs = Array.isArray(secData) ? secData : [];
      setGrobidSections(secs);
      const noteMap = {};
      secs.forEach(s => { if (s.id) noteMap[s.id] = s.note || ''; });
      setGrobidNotes(noteMap);
    } catch (err) {
      console.error('GROBID extraction error:', err);
      setError(err.message);
    } finally {
      setGrobidExtracting(false);
    }
  }, [activeDocId]);

  const handleGrobidNoteSave = useCallback(async (sectionId, note) => {
    setGrobidNotes(prev => ({ ...prev, [sectionId]: note }));
    try {
      await fetch(`${API}/api/grobid/sections/${sectionId}/note`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ note }),
      });
    } catch (err) {
      console.error('Failed to save Grobid section note:', err);
    }
  }, []);

  useEffect(() => {
    const checkGrobidHealth = async () => {
      try {
        const res = await fetch(`${API}/api/grobid/health`);
        const data = await res.json();
        setGrobidStatus(data.status === 'connected' ? 'connected' : 'error');
      } catch {
        setGrobidStatus('error');
      }
    };
    checkGrobidHealth();
  }, []);

  // Load Grobid sections when switching to Grobid mode or changing doc
  useEffect(() => {
    if (activeDocId && rightPanelMode === 'grobid') {
      fetch(`${API}/api/documents/${activeDocId}/grobid-sections`)
        .then(res => res.json())
        .then(data => {
          const secs = Array.isArray(data) ? data : [];
          setGrobidSections(secs);
          const noteMap = {};
          secs.forEach(s => { if (s.id) noteMap[s.id] = s.note || ''; });
          setGrobidNotes(noteMap);
        })
        .catch(() => setGrobidSections([]));
      // Load saved raw XML
      fetch(`${API}/api/documents/${activeDocId}/grobid-tei`)
        .then(res => res.ok ? res.json() : null)
        .then(data => { if (data?.tei_xml) setGrobidRawXml(data.tei_xml); })
        .catch(() => {});
    }
  }, [activeDocId, rightPanelMode]);

  // ---------------------------------------------------------------------------
  // Logs
  // ---------------------------------------------------------------------------
  useEffect(() => {
    const fetchLogs = async () => {
      try {
        const since = lastLogIdRef.current;
        const res = await fetch(`${API}/api/logs?since=${since}&limit=300`);
        if (!res.ok) return;
        const data = await res.json();
        const newEntries = (data.logs || []).filter(e => e.id > lastLogIdRef.current);
        if (newEntries.length > 0) {
          lastLogIdRef.current = newEntries[newEntries.length - 1].id;
          setLogs(prev => [...prev, ...newEntries].slice(-300));
        }
      } catch { /* retry */ }
    };
    fetchLogs();
    const interval = setInterval(fetchLogs, 1500);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (logsOpen) logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs, logsOpen]);

  // ---------------------------------------------------------------------------
  // Derived
  // ---------------------------------------------------------------------------
  const wsLabel = domainConfig?.workspace?.label_singular || 'Workspace';
  const wsLabelPlural = domainConfig?.workspace?.label_plural || 'Workspaces';
  const wsCreateLabel = domainConfig?.workspace?.create_label || 'New Workspace';
  const docRoles = domainConfig?.document_roles || [{ id: 'document', label: 'Documents', max: null }];
  const cardFields = domainConfig?.workspace?.card_fields || [];
  const appName = domainConfig?.app?.name || 'PageIndex';
  const pipelineEnabled = domainConfig?.pipeline?.enabled || false;
  const pipelineStages = domainConfig?.pipeline?.stages || [];
  const analysisPasses = domainConfig?.analysis_passes || [];

  const wsDocs = activeWorkspace?.documents || [];
  const filteredDocs = documents.filter(d => {
    const matchSearch = !librarySearch.trim() || (d.original_filename || '').toLowerCase().includes(librarySearch.toLowerCase());
    const matchFolder = activeFolderId === null ? true : (d.folder_id ?? null) === activeFolderId;
    return matchSearch && matchFolder;
  });

  // Docs shown in sidebar during document view:
  // - if in workspace context: show workspace docs
  // - otherwise: show all docs (filtered by folder)
  const sidebarDocs = activeWorkspaceId
    ? wsDocs
    : filteredDocs;

  // Log activity beacon (shared across views)
  const renderLogBeacon = () => {
    const lastEntry = logs[logs.length - 1];
    const hasError = lastEntry?.level === 'error';
    const isActive = logs.length > 0;
    const preview = logs.slice(-3);
    return (
      <>
        {logsOpen && <div className="log-backdrop" onClick={() => setLogsOpen(false)} />}
        {logsOpen && (
          <div className="log-terminal">
            <div className="log-terminal-header">
              <div className="log-terminal-title">
                <span className={`log-beacon-dot ${hasError ? 'error' : 'ok'} ${isActive ? 'pulse' : ''}`} />
                Activity Log
              </div>
              <div className="log-terminal-actions">
                <button className="log-terminal-btn" onClick={() => { setLogs([]); lastLogIdRef.current = 0; }} title="Clear">
                  <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="3 6 5 6 21 6"/>
                    <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>
                  </svg>
                </button>
                <button className="log-terminal-btn" onClick={() => setLogsOpen(false)} title="Close">
                  <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                  </svg>
                </button>
              </div>
            </div>
            <div className="log-terminal-body">
              {logs.length === 0 ? (
                <div className="log-terminal-empty">Waiting for activity…</div>
              ) : (
                logs.map(entry => (
                  <div key={entry.id} className={`log-terminal-entry log-${entry.level}`}>
                    <span className="log-ts">{entry.ts}</span>
                    <span className="log-msg">{entry.msg}</span>
                  </div>
                ))
              )}
              <div ref={logEndRef} />
            </div>
          </div>
        )}
        {!logsOpen && (
          <div
            className={`log-beacon ${hasError ? 'error' : 'ok'} ${beaconHovered ? 'hovered' : ''}`}
            onClick={() => setLogsOpen(true)}
            onMouseEnter={() => setBeaconHovered(true)}
            onMouseLeave={() => setBeaconHovered(false)}
          >
            <span className={`log-beacon-dot ${hasError ? 'error' : 'ok'} ${isActive ? 'pulse' : ''}`} />
            {beaconHovered && preview.length > 0 && (
              <div className="log-beacon-preview">
                <div className="log-beacon-preview-title">Activity Log</div>
                {preview.map(entry => (
                  <div key={entry.id} className={`log-terminal-entry log-${entry.level}`}>
                    <span className="log-ts">{entry.ts}</span>
                    <span className="log-msg">{entry.msg}</span>
                  </div>
                ))}
                <div className="log-beacon-preview-hint">Click to open</div>
              </div>
            )}
          </div>
        )}
      </>
    );
  };

  // ---------------------------------------------------------------------------
  // VIEW: DASHBOARD
  // ---------------------------------------------------------------------------
  if (view === 'dashboard') {
    return (
      <div className="app app--col" data-theme={theme}>
        <input type="file" ref={pdfInputRef} onChange={handleFileSelect} accept=".pdf" style={{ display: 'none' }} />
        {error && (
          <div className="error-toast" onClick={() => setError(null)}>
            <span>⚠ {error}</span>
            <button className="error-toast-close">✕</button>
          </div>
        )}

        {/* Dashboard header */}
        <div className="dash-header">
          <div className="dash-header-left">
            <div className="lib-brand">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
                <rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>
              </svg>
              <span className="lib-brand-name">{appName}</span>
            </div>
            <span className="dash-breadcrumb-sep">/</span>
            <span className="dash-section-label">{wsLabelPlural}</span>
          </div>
          <div className="dash-header-right">
            <button className="dash-create-btn" onClick={() => setCreateWsOpen(true)}>
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
              </svg>
              {wsCreateLabel}
            </button>
            <button className="db-nav-icon-btn" onClick={toggleTheme} title="Toggle theme">
              {theme === 'dark' ? (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="5"/>
                  <line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/>
                  <line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/>
                  <line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/>
                  <line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>
                </svg>
              ) : (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
                </svg>
              )}
            </button>
          </div>
        </div>

        {/* Workspace grid */}
        <div className="dash-body">
          {workspaces.length === 0 ? (
            <div className="dash-empty">
              <svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1" strokeLinecap="round" strokeLinejoin="round" opacity="0.2">
                <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
                <rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>
              </svg>
              <p className="dash-empty-title">No {wsLabelPlural.toLowerCase()} yet</p>
              <p className="dash-empty-sub">Create your first {wsLabel.toLowerCase()} to get started.</p>
              <button className="dash-create-btn" onClick={() => setCreateWsOpen(true)}>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                </svg>
                {wsCreateLabel}
              </button>
            </div>
          ) : (
            <div className="ws-card-grid">
              {workspaces.map(ws => (
                <div key={ws.id} className="ws-card" onClick={() => handleOpenWorkspace(ws)}>
                  <div className="ws-card-top">
                    <div className="ws-card-icon">
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" opacity="0.5">
                        <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
                      </svg>
                    </div>
                    <button
                      className="ws-card-delete-btn"
                      title={`Delete ${wsLabel}`}
                      onClick={e => { e.stopPropagation(); setDeleteWsConfirm(ws.id); }}
                    >
                      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                        <polyline points="3 6 5 6 21 6"/>
                        <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>
                      </svg>
                    </button>
                  </div>
                  <div className="ws-card-name">{ws.name}</div>
                  {ws.description && <div className="ws-card-desc">{ws.description}</div>}

                  {/* Domain-defined card fields */}
                  {cardFields.length > 0 && ws.meta && (
                    <div className="ws-card-fields">
                      {cardFields.map(f => ws.meta[f.id] ? (
                        <div key={f.id} className="ws-card-field">
                          <span className="ws-card-field-label">{f.label}</span>
                          <span className="ws-card-field-value">{ws.meta[f.id]}</span>
                        </div>
                      ) : null)}
                    </div>
                  )}

                  <div className="ws-card-footer">
                    <span className="ws-card-doc-count">
                      {ws.document_count || 0} {ws.document_count === 1 ? 'document' : 'documents'}
                    </span>
                    <span className="ws-card-date">{formatShortDate(ws.updated_at)}</span>
                  </div>
                </div>
              ))}

              {/* Add workspace card */}
              <div className="ws-card ws-card-add" onClick={() => setCreateWsOpen(true)}>
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" opacity="0.3">
                  <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                </svg>
                <span className="ws-card-add-label">{wsCreateLabel}</span>
              </div>
            </div>
          )}
        </div>

        {/* Create workspace modal */}
        {createWsOpen && (
          <div className="modal-backdrop" onClick={() => setCreateWsOpen(false)}>
            <div className="modal" onClick={e => e.stopPropagation()}>
              <div className="modal-header">
                <span className="modal-title">{wsCreateLabel}</span>
                <button className="modal-close" onClick={() => setCreateWsOpen(false)}>✕</button>
              </div>
              <div className="modal-body">
                <label className="modal-label">Workspace Name</label>
                <input
                  type="text"
                  className="modal-input"
                  value={createWsName}
                  onChange={e => setCreateWsName(e.target.value)}
                  placeholder="Enter workspace name"
                  autoFocus
                />
                <label className="modal-label">Description (optional)</label>
                <textarea
                  className="modal-input"
                  value={createWsDesc}
                  onChange={e => setCreateWsDesc(e.target.value)}
                  placeholder="Describe the purpose of this workspace"
                  rows="3"
                ></textarea>
                <div style={{marginTop: '16px', display: 'flex', gap: '8px'}}>
                  <button className="modal-btn-cancel" onClick={() => setCreateWsOpen(false)}>Cancel</button>
                  <button className="modal-btn-primary" onClick={async () => {
                    if (!createWsName.trim()) return;
                    setWsCreating(true);
                    try {
                      // Create workspace first
                      const res = await fetch(`${API}/api/workspaces`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ name: createWsName.trim(), description: createWsDesc.trim() }),
                      });
                      if (res.ok) {
                        const ws = await res.json();
                        await fetchWorkspaces();
                        setCreateWsOpen(false);
                        setCreateWsName('');
                        setCreateWsDesc('');

                        // Automatically trigger schema extraction process for the new workspace
                        // This fulfills the requirement to call Grobid at workspace creation time
                        setSchemaExtracting(true);
                        try {
                          // Initiate the Grobid call process - actual extraction happens when samples are added
                          const extractRes = await fetch(`${API}/api/schema/extract`, {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({
                              samples: [], // Empty for now - user will need to add samples
                              target_schema: null,
                              grobid_url: 'http://localhost:8070', // Explicitly call Grobid as required
                              initiate_grobid_call: true // Flag to indicate we want to initiate the process
                            }),
                          });
                          if (extractRes.ok) {
                            const result = await extractRes.json();
                            setSchemaExtractionResults(result);
                            setSchemaReviewOpen(true);
                          } else {
                            setSchemaExtractionResults({ success: false, errors: ['Schema extraction failed'] });
                            setSchemaReviewOpen(true);
                          }
                        } catch (e) {
                          setSchemaExtractionResults({ success: false, errors: [e.message] });
                          setSchemaReviewOpen(true);
                        } finally {
                          setSchemaExtracting(false);
                        }

                        setActiveWorkspaceId(ws.id);
                        setActiveWorkspace(ws);
                        setView('workspace');
                      }
                    } catch (err) {
                      console.error('Workspace creation error:', err);
                    }
                    setWsCreating(false);
                  }}>
                    Create Workspace
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Schema extraction modal */}
        {schemaReviewOpen && (
          <div className="modal-backdrop" onClick={() => { setSchemaReviewOpen(false); setSchemaExtractionResults(null); }}>
            <div className="modal modal-lg" onClick={e => e.stopPropagation()}>
              <div className="modal-header">
                <span className="modal-title">Schema Extraction Result</span>
                <button className="modal-close" onClick={() => { setSchemaReviewOpen(false); setSchemaExtractionResults(null); }}>✕</button>
              </div>
              <div className="modal-body">
                {schemaExtractionResults?.success ? (
                  <div className="schema-review-content">
                    <div className="schema-summary">
                      {schemaExtractionResults?.initiated ? (
                        <>
                          <span className="schema-status info">Grobid Call Initiated</span>
                          <span className="schema-confidence">Ready for sample documents</span>
                        </>
                      ) : (
                        <>
                          <span className="schema-status success">Extraction Successful</span>
                          <span className="schema-confidence">Confidence: {(schemaExtractionResults.schema?.confidence || 0) * 100}%</span>
                        </>
                      )}
                    </div>
                    {schemaExtractionResults?.initiated ? null : (
                      !schemaExtractionResults?.initiated && schemaExtractionResults?.schema ? (
                        <pre className="schema-json">{JSON.stringify(schemaExtractionResults.schema, null, 2)}</pre>
                      ) : null
                    )}
                    {schemaExtractionResults?.warnings?.length > 0 && (
                      <div className="schema-warnings">
                        <strong>Warnings:</strong>
                        <ul>
                          {schemaExtractionResults.warnings.map((w, i) => <li key={i}>{w}</li>)}
                        </ul>
                      </div>
                    )}
                    {schemaExtractionResults?.errors?.length > 0 && (
                      <div className="schema-errors">
                        <strong>Errors:</strong>
                        <ul>
                          {schemaExtractionResults.errors.map((e, i) => <li key={i}>{e}</li>)}
                        </ul>
                      </div>
                    )}
                    {schemaExtractionResults?.initiated && (
                      <div style={{marginTop: '16px', padding: '12px', backgroundColor: 'var(--background-secondary)', borderRadius: '4px'}}>
                        <p style={{margin: '0 0 8px 0', fontWeight: 'bold'}}><strong>Next Steps:</strong></p>
                        <p style={{margin: '0', fontSize: '14px'}}>
                          The Grobid call process has been initiated. To complete schema extraction:
                        </p>
                        <ul style={{margin: '8px 0 0 20px', padding: '0', fontSize: '14px'}}>
                          <li>Add sample documents to this workspace using the "Add Documents" button</li>
                          <li>The system will automatically extract the schema using Grobid</li>
                          <li>Review and confirm the extracted schema in this modal</li>
                        </ul>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="schema-error">
                    <strong>Status:</strong>
                    {schemaExtractionResults?.errors?.join(', ') || 'Schema extraction process initiated'}
                    {schemaExtractionResults?.schemaExtractionResults?.length === 0 && (
                      <div style={{marginTop: '8px', fontSize: '14px', color: 'var(--text-secondary)'}}>
                        → To complete schema extraction, please add sample documents to this workspace using the "Add Documents" button.
                      </div>
                    )}
                  </div>
                )}
              </div>
              <div className="modal-actions">
                {schemaExtractionResults?.initiated ? (
                  <div style={{display: 'flex', flexDirection: 'column', gap: '8px'}}>
                    <button className="modal-btn-secondary" onClick={() => {
                      setSchemaReviewOpen(false);
                      setSchemaExtractionResults(null);
                      setSchemaType(null);
                      setSchemaSamples([]);
                    }}>
                      Start Over
                    </button>
                    <button className="modal-btn-primary" onClick={() => {
                      // In initiated state, we confirm that we want to proceed with schema extraction
                      // once samples are available
                      setSchemaReviewOpen(false);
                      setSchemaExtractionResults(null);
                      // Keep workspace active so user can add samples
                    }}>
                      I'll Add Samples
                    </button>
                  </div>
                ) : (
                  <>
                    <button className="modal-btn-primary" onClick={() => {
                      // Get schema from extraction results and create workspace
                      const schema = schemaExtractionResults?.schema;
                      if (schema) {
                        setSchemaReviewOpen(false);
                        setSchemaExtractionResults(null);
                        setSchemaType(null);
                        setSchemaSamples([]);
                        handleCreateWorkspaceWithSchema(schema);
                      }
                    }}>
                      Confirm Schema
                    </button>
                    <button className="modal-btn-secondary" onClick={() => {
                      setSchemaReviewOpen(false);
                      setSchemaType(null);
                      setSchemaSamples([]);
                      setSchemaExtractionResults(null);
                    }}>
                      Start Over
                    </button>
                  </>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Delete confirm modal */}
        {deleteWsConfirm && (
          <div className="modal-backdrop" onClick={() => setDeleteWsConfirm(null)}>
            <div className="modal modal-sm" onClick={e => e.stopPropagation()}>
              <div className="modal-header">
                <span className="modal-title">Delete {wsLabel}?</span>
                <button className="modal-close" onClick={() => setDeleteWsConfirm(null)}>✕</button>
              </div>
              <div className="modal-body">
                <p className="modal-confirm-text">The {wsLabel.toLowerCase()} will be deleted. Documents inside will remain in your library.</p>
              </div>
              <div className="modal-actions">
                <button className="modal-btn-danger" onClick={() => handleDeleteWorkspace(deleteWsConfirm)}>Delete</button>
                <button className="modal-btn-cancel" onClick={() => setDeleteWsConfirm(null)}>Cancel</button>
              </div>
            </div>
          </div>
        )}

        {renderLogBeacon()}
      </div>
    );
  }

  // ---------------------------------------------------------------------------
  // UNIFIED VIEW: sidebar always present; right panel shows workspace overview
  // (when no doc selected) or PDF + content panels (when doc selected)
  // ---------------------------------------------------------------------------
  return (
    <div className="app" data-theme={theme}>

      <input type="file" ref={pdfInputRef} onChange={handleFileSelect} accept=".pdf" style={{ display: 'none' }} />

      {error && (
        <div className="error-toast" onClick={() => setError(null)}>
          <span>⚠ {error}</span>
          <button className="error-toast-close">✕</button>
        </div>
      )}

      {/* ================================================================
          LIBRARY SIDEBAR
          ================================================================ */}
      <div className="sidebar">

        {/* Sidebar header */}
        <div className="lib-header">
          <div className="lib-brand">
            {activeWorkspaceId ? (
              <button className="breadcrumb-back" onClick={() => { setActiveDocId(null); setActiveWorkspaceId(null); setActiveWorkspace(null); setView('dashboard'); }}>
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="15 18 9 12 15 6"/>
                </svg>
                {activeWorkspace?.name || wsLabel}
              </button>
            ) : (
              <>
                <button className="breadcrumb-back" onClick={() => { setActiveDocId(null); setView('dashboard'); }}>
                  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="15 18 9 12 15 6"/>
                  </svg>
                  {wsLabelPlural}
                </button>
              </>
            )}
          </div>
          <div className="lib-header-actions">
            <button className="db-nav-icon-btn" onClick={toggleTheme} title={theme === 'dark' ? 'Light mode' : 'Dark mode'}>
              {theme === 'dark' ? (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="5"/>
                  <line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/>
                  <line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/>
                </svg>
              ) : (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
                </svg>
              )}
            </button>
          </div>
        </div>

        {/* Upload button */}
        <div className="lib-upload-area">
          <button
            className="lib-upload-btn"
            onClick={() => pdfInputRef.current?.click()}
            disabled={uploadState === 'uploading'}
          >
            {uploadState === 'uploading' ? (
              <><span className="spinner-sm" /> Uploading…</>
            ) : (
              <>
                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                </svg>
                Upload PDF
              </>
            )}
          </button>
          {uploadState === 'error' && (
            <button className="lib-upload-retry" onClick={() => setUploadState(null)}>Retry</button>
          )}
        </div>

        {/* Folder tree (only in library mode, not workspace context) */}
        {!activeWorkspaceId && (
          <div className="folder-tree">
            {/* All Documents */}
            <div
              className={`folder-row ${activeFolderId === null ? 'active' : ''}`}
              onClick={() => setActiveFolderId(null)}
            >
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{flexShrink:0}}>
                <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>
              </svg>
              <span className="folder-row-name">All Documents</span>
              <span className="folder-row-count">{documents.length}</span>
            </div>

            {/* Folder rows */}
            {folders.map(folder => {
              const isActive = activeFolderId === folder.id;
              const isFolderMenuOpen = folderMenuId === folder.id;
              const isRenamingThis = renamingFolderId === folder.id;
              const docCount = documents.filter(d => (d.folder_id ?? null) === folder.id).length;
              return (
                <div
                  key={folder.id}
                  className={`folder-row ${isActive ? 'active' : ''}`}
                  onClick={() => { if (!isRenamingThis) setActiveFolderId(folder.id); }}
                >
                  <svg width="12" height="12" viewBox="0 0 24 24" fill={isActive ? 'var(--accent)' : 'none'} stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{flexShrink:0,opacity:isActive?1:0.7}}>
                    <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
                  </svg>
                  {isRenamingThis ? (
                    <input
                      className="folder-rename-input"
                      autoFocus
                      value={folderRenameValue}
                      onChange={e => setFolderRenameValue(e.target.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter') handleRenameFolder(folder.id);
                        if (e.key === 'Escape') setRenamingFolderId(null);
                      }}
                      onBlur={() => handleRenameFolder(folder.id)}
                      onClick={e => e.stopPropagation()}
                    />
                  ) : (
                    <span className="folder-row-name">{folder.name}</span>
                  )}
                  <span className="folder-row-count">{docCount}</span>
                  <div className="folder-menu-wrap" onClick={e => e.stopPropagation()}>
                    <button
                      className={`doc-menu-btn ${isFolderMenuOpen ? 'open' : ''}`}
                      onClick={() => setFolderMenuId(isFolderMenuOpen ? null : folder.id)}
                    >
                      <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor">
                        <circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/>
                      </svg>
                    </button>
                    {isFolderMenuOpen && (
                      <div className="doc-menu-dropdown">
                        <button className="doc-menu-item" onClick={() => {
                          setRenamingFolderId(folder.id);
                          setFolderRenameValue(folder.name);
                          setFolderMenuId(null);
                        }}>
                          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                            <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                          </svg>
                          Rename
                        </button>
                        <button className="doc-menu-item danger" onClick={() => handleDeleteFolder(folder.id)}>
                          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>
                            <path d="M10 11v6"/><path d="M14 11v6"/>
                          </svg>
                          Delete
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {/* New folder input / button */}
            {newFolderMode ? (
              <div className="folder-new-row">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{flexShrink:0,opacity:0.5}}>
                  <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
                </svg>
                <input
                  className="folder-rename-input"
                  autoFocus
                  placeholder="Folder name…"
                  value={newFolderName}
                  onChange={e => setNewFolderName(e.target.value)}
                  onKeyDown={e => {
                    if (e.key === 'Enter') handleCreateFolder(newFolderName);
                    if (e.key === 'Escape') { setNewFolderMode(false); setNewFolderName(''); }
                  }}
                  onBlur={() => { if (newFolderName.trim()) handleCreateFolder(newFolderName); else { setNewFolderMode(false); setNewFolderName(''); } }}
                />
              </div>
            ) : (
              <button className="folder-new-btn" onClick={() => setNewFolderMode(true)}>
                <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                </svg>
                New Folder
              </button>
            )}
          </div>
        )}

        {/* Search (only when not in workspace context) */}
        {!activeWorkspaceId && (
          <div className="lib-search-wrap">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" opacity="0.5">
              <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
            <input
              className="lib-search"
              placeholder="Search documents…"
              value={librarySearch}
              onChange={e => setLibrarySearch(e.target.value)}
            />
            {librarySearch && (
              <button className="lib-search-clear" onClick={() => setLibrarySearch('')}>✕</button>
            )}
          </div>
        )}

        {/* Document list */}
        <div className="lib-doc-list">
          {sidebarDocs.length === 0 && (
            <div className="lib-empty">
              {activeWorkspaceId
                ? <p>No documents in this {wsLabel.toLowerCase()}.</p>
                : documents.length === 0
                  ? <p>No documents yet.<br/>Upload a PDF to get started.</p>
                  : <p>No results for "{librarySearch}"</p>
              }
            </div>
          )}
          {sidebarDocs.map(doc => {
            const isActive = doc.id === activeDocId;
            const isMenuOpen = docMenuId === doc.id;
            const isRenaming = renamingDocId === doc.id;
            return (
              <div
                key={doc.id}
                className={`lib-doc-row ${isActive ? 'active' : ''} ${doc.status === 'failed' ? 'failed' : ''}`}
                onClick={() => { if (!isRenaming) openDocument(doc.id); }}
                title={doc.original_filename}
              >
                <div className="lib-doc-icon">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" opacity="0.6">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                    <polyline points="14 2 14 8 20 8"/>
                  </svg>
                </div>
                <div className="lib-doc-info">
                  {isRenaming ? (
                    <input
                      className="lib-rename-input"
                      autoFocus
                      value={renameValue}
                      onChange={e => setRenameValue(e.target.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter') handleRenameDoc(doc.id);
                        if (e.key === 'Escape') { setRenamingDocId(null); setDocMenuId(null); }
                      }}
                      onBlur={() => handleRenameDoc(doc.id)}
                      onClick={e => e.stopPropagation()}
                    />
                  ) : (
                    <div className="lib-doc-name">{doc.original_filename}</div>
                  )}
                </div>
                <div className="lib-doc-status">
                  <span className={`stage-dot ${['parsing'].includes(doc.status) ? 'running' : ['parsed','structuring','done'].includes(doc.status) ? 'done' : 'idle'}`} title="Extracted" />
                  <span className={`stage-dot ${doc.status === 'structuring' ? 'running' : doc.status === 'done' ? 'done' : 'idle'}`} title="Indexed" />
                  <span className={`stage-dot ${doc.status === 'done' ? 'done' : 'idle'}`} title="Ready" />
                </div>
                {/* ⋯ menu */}
                <div className="doc-menu-wrap" onClick={e => e.stopPropagation()}>
                  <button
                    className={`doc-menu-btn ${isMenuOpen ? 'open' : ''}`}
                    onClick={() => setDocMenuId(isMenuOpen ? null : doc.id)}
                    title="More options"
                  >
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor">
                      <circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/>
                    </svg>
                  </button>
                  {isMenuOpen && (
                    <div className="doc-menu-dropdown">
                      <button className="doc-menu-item" onClick={() => {
                        setRenamingDocId(doc.id); setRenameValue(doc.original_filename); setDocMenuId(null);
                      }}>
                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                          <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                        </svg>
                        Rename
                      </button>
                      {activeWorkspaceId ? (
                        /* Workspace context: soft unlink only */
                        <button className="doc-menu-item danger" onClick={() => {
                          handleRemoveDocFromWorkspace(doc.id); setDocMenuId(null);
                        }}>
                          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                          </svg>
                          Remove from workspace
                        </button>
                      ) : (
                        /* Library context: move to folder + hard delete */
                        <>
                          <div className="doc-menu-item-wrap" onClick={e => e.stopPropagation()}>
                            <button className="doc-menu-item" onClick={() => setMovingDocId(movingDocId === doc.id ? null : doc.id)}>
                              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
                              </svg>
                              Move to folder
                              <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{marginLeft:'auto'}}>
                                <polyline points="9 18 15 12 9 6"/>
                              </svg>
                            </button>
                            {movingDocId === doc.id && (
                              <div className="doc-menu-submenu">
                                <button className="doc-menu-item" onClick={() => handleMoveDoc(doc.id, null)}>
                                  <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                    <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>
                                  </svg>
                                  Root (no folder)
                                </button>
                                {folders.map(f => (
                                  <button key={f.id} className={`doc-menu-item ${(doc.folder_id ?? null) === f.id ? 'active-folder' : ''}`} onClick={() => handleMoveDoc(doc.id, f.id)}>
                                    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                                      <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
                                    </svg>
                                    {f.name}
                                  </button>
                                ))}
                                {folders.length === 0 && <div className="doc-menu-empty">No folders yet</div>}
                              </div>
                            )}
                          </div>
                          <button className="doc-menu-item danger" onClick={() => {
                            setDeleteConfirmDocId(doc.id); setDocMenuId(null);
                          }}>
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>
                              <path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>
                            </svg>
                            Delete from library
                          </button>
                        </>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

      </div>

      {/* ================================================================
          WORKSPACE OVERVIEW — shown when no doc is selected
          ================================================================ */}
      {!activeDocId && (
        <div className="ws-overview-panel">
          {activeWorkspaceId ? (
            <div className="ws-overview-content">
              <h1 className="ws-home-title">{activeWorkspace?.name}</h1>
              {activeWorkspace?.description && (
                <p className="ws-home-desc">{activeWorkspace.description}</p>
              )}
              <div className="ws-home-stats">
                <span>{wsDocs.length} {wsDocs.length === 1 ? 'document' : 'documents'}</span>
                {activeWorkspace?.created_at && (
                  <span>Created {formatShortDate(activeWorkspace.created_at)}</span>
                )}
              </div>
              {pipelineEnabled && pipelineStages.length > 0 && (
                <div className="ws-pipeline">
                  <div className="ws-pipeline-title">Pipeline</div>
                  <div className="ws-pipeline-stages">
                    {pipelineStages.map((stage, i) => (
                      <div key={stage.id} className="ws-pipeline-stage">
                        <div className="ws-pipeline-stage-num">{i + 1}</div>
                        <div className="ws-pipeline-stage-info">
                          <div className="ws-pipeline-stage-label">{stage.label}</div>
                          {stage.description && (
                            <div className="ws-pipeline-stage-desc">{stage.description}</div>
                          )}
                        </div>
                        <div className="ws-pipeline-stage-status">
                          <span className="lib-status-dot pending" title="Pending" />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {wsDocs.length === 0 && (
                <div className="ws-home-empty">
                  <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1" strokeLinecap="round" strokeLinejoin="round" opacity="0.15">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                    <polyline points="14 2 14 8 20 8"/>
                  </svg>
                  <p>Upload a PDF or link a document from your library to get started.</p>
                </div>
              )}
            </div>
          ) : (
            <div className="ws-overview-content">
              <div className="doc-col-empty">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" opacity="0.3">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                  <polyline points="14 2 14 8 20 8"/>
                </svg>
                <span>Select a document to view</span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ================================================================
          PDF PANEL + CONTENT PANEL — only when a doc is selected
          ================================================================ */}
      {activeDocId && <div className="pdf-panel">
        {/* Unified header: filename left, tools right */}
        <div className="pdf-header">
          <span className="pdf-header-name">
            {documents.find(d => d.id === activeDocId)?.original_filename || ''}
          </span>

          <div className="pdf-header-tools">
            {/* Search */}
            <button
              className={`pdf-hdr-btn${searchOpen ? ' active' : ''}`}
              onClick={() => { setSearchOpen(v => !v); setTimeout(() => searchInputRef.current?.focus(), 50); }}
              title="Search (Ctrl+F)"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
              </svg>
            </button>

            <div className="pdf-hdr-sep" />

            {/* Cursor */}
            <button
              className={`pdf-hdr-btn${pdfTool === 'cursor' ? ' active' : ''}`}
              onClick={() => setPdfTool('cursor')}
              title="Select"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" stroke="none">
                <path d="M4 1 L4 20 L8.5 15.5 L12.5 24 L15 23 L11 14.5 L18 14.5 Z"/>
              </svg>
            </button>

            <div className="pdf-hdr-sep" />

            {/* Highlight / annotate */}
            <button
              className={`pdf-hdr-btn${pdfTool === 'highlight' ? ' active' : ''}`}
              onClick={() => setPdfTool(t => t === 'highlight' ? 'cursor' : 'highlight')}
              title="Highlight text"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>
              </svg>
            </button>

            <div className="pdf-hdr-sep" />

            {/* Pin / comment */}
            <button
              className={`pdf-hdr-btn${pdfTool === 'pin' ? ' active' : ''}`}
              onClick={() => setPdfTool(t => t === 'pin' ? 'cursor' : 'pin')}
              title="Sticky note"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
              </svg>
            </button>
          </div>
        </div>

        {/* Highlight color swatches — shown below header when highlight active */}
        {pdfTool === 'highlight' && (
          <div className="pdf-color-row">
            {[
              { id: 'yellow', bg: '#fde047' },
              { id: 'green',  bg: '#86efac' },
              { id: 'red',    bg: '#fca5a5' },
              { id: 'blue',   bg: '#93c5fd' },
            ].map(c => (
              <button
                key={c.id}
                className={`pdf-color-swatch${highlightColor === c.id ? ' active' : ''}`}
                style={{ background: c.bg }}
                onClick={() => setHighlightColor(c.id)}
                title={c.id}
              />
            ))}
          </div>
        )}

        {/* Search bar — shown below header when search active */}
        {searchOpen && (
          <div className="pdf-search-bar">
            <input
              ref={searchInputRef}
              className="pdf-search-input"
              placeholder="Search…"
              value={searchQuery || ''}
              onChange={e => { setSearchQuery(e.target.value); runSearch(e.target.value); }}
              onKeyDown={e => {
                if (e.key === 'Enter') goSearchMatch(e.shiftKey ? -1 : 1);
                if (e.key === 'Escape') { setSearchOpen(false); setSearchQuery(''); setSearchMatches([]); }
              }}
            />
            {searchMatches.length > 0 && (
              <span className="pdf-search-count">{searchMatchIdx + 1}/{searchMatches.length}</span>
            )}
            <button className="pdf-search-nav" onClick={() => goSearchMatch(-1)} title="Previous">
              <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polyline points="15 18 9 12 15 6"/></svg>
            </button>
            <button className="pdf-search-nav" onClick={() => goSearchMatch(1)} title="Next">
              <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polyline points="9 18 15 12 9 6"/></svg>
            </button>
            <button className="pdf-search-nav" onClick={() => { setSearchOpen(false); setSearchQuery(''); setSearchMatches([]); }} title="Close">
              <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
        )}

        <div
          className={`pdf-viewport${pdfTool === 'highlight' ? ' tool-highlight' : pdfTool === 'pin' ? ' tool-pin' : ''}`}
          ref={pdfContainerRef}
          onMouseUp={handlePdfMouseUp}
        >
          {activeDocId ? (
            <>
              <Document
                file={`${API}/api/documents/${activeDocId}/file`}
                onLoadSuccess={({ numPages: n }) => {
                  pdfPageRefs.current = {};
                  setNumPages(n);
                }}
                loading={<div className="pdf-loading"><div className="spinner" /><p>Loading PDF…</p></div>}
                error={<div className="pdf-error">Failed to load PDF</div>}
              >
                {numPages && Array.from({ length: numPages }, (_, i) => {
                  const pageNum = i + 1;
                  const pageHighlights = annotations.filter(a => a.annotation_type === 'highlight' && a.anchor_page === pageNum);
                  const pagePins = annotations.filter(a => a.annotation_type === 'pin' && a.anchor_page === pageNum);
                  const pageSearchMatches = searchMatches.filter(m => m.page === pageNum);
                  const HIGHLIGHT_COLORS = { yellow: 'rgba(253,224,71,0.45)', green: 'rgba(134,239,172,0.45)', red: 'rgba(252,165,165,0.45)', blue: 'rgba(147,197,253,0.45)' };
                  return (
                    <div
                      key={pageNum}
                      className={`pdf-page-wrapper${highlightedPage === pageNum ? ' pdf-page-highlighted' : ''}`}
                      data-page-num={pageNum}
                      ref={el => { pdfPageRefs.current[pageNum] = el; }}
                      onClick={e => handlePageClick(e, pageNum)}
                    >
                      <div style={{ position: 'relative', lineHeight: 0, display: 'inline-block', width: '100%' }}>
                        <Page
                          pageNumber={pageNum}
                          width={pdfWidth || undefined}
                          renderTextLayer={true}
                          renderAnnotationLayer={true}
                        />
                        {pageHighlights.map(ann => {
                          let rects = [];
                          try { rects = JSON.parse(ann.rect_json || '[]'); } catch {}
                          return rects.map((rect, ri) => (
                            <div
                              key={`hl-${ann.id}-${ri}`}
                              className="pdf-highlight-overlay"
                              style={{
                                left: `${rect.x * 100}%`,
                                top: `${rect.y * 100}%`,
                                width: `${rect.w * 100}%`,
                                height: `${rect.h * 100}%`,
                                background: HIGHLIGHT_COLORS[ann.highlight_color] || HIGHLIGHT_COLORS.yellow,
                              }}
                              title={ann.selected_text}
                              onClick={e => {
                                e.stopPropagation();
                                if (window.confirm('Delete this highlight?')) {
                                  fetch(`${API}/api/annotations/${ann.id}`, { method: 'DELETE' }).catch(() => {});
                                  setAnnotations(prev => prev.filter(a => a.id !== ann.id));
                                }
                              }}
                            />
                          ));
                        })}
                        {pageSearchMatches.map((m, mi) => {
                          const isActive = searchMatches.indexOf(m) === searchMatchIdx;
                          return m.rects.map((rect, ri) => (
                            <div
                              key={`sm-${mi}-${ri}`}
                              className={`pdf-search-overlay${isActive ? ' active' : ''}`}
                              style={{
                                left: `${rect.x * 100}%`,
                                top: `${rect.y * 100}%`,
                                width: `${rect.w * 100}%`,
                                height: `${rect.h * 100}%`,
                              }}
                            />
                          ));
                        })}
                        {pagePins.map(pin => (
                          <div
                            key={`pin-${pin.id}`}
                            className={`pdf-pin-icon${activePinId === pin.id ? ' open' : ''}`}
                            style={{ left: `${pin.x_pct * 100}%`, top: `${pin.y_pct * 100}%` }}
                            onClick={e => { e.stopPropagation(); setActivePinId(prev => prev === pin.id ? null : pin.id); }}
                          >
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="#f59e0b" stroke="#d97706" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
                            </svg>
                            {activePinId === pin.id && (
                              <div className="pdf-pin-tooltip" onClick={e => e.stopPropagation()}>
                                <div className="pdf-pin-tooltip-body">{pin.body || <em>No note</em>}</div>
                                <button className="pdf-pin-delete" onClick={() => {
                                  fetch(`${API}/api/annotations/${pin.id}`, { method: 'DELETE' }).catch(() => {});
                                  setAnnotations(prev => prev.filter(a => a.id !== pin.id));
                                  setActivePinId(null);
                                }}>Delete</button>
                              </div>
                            )}
                          </div>
                        ))}
                        {/* GROBID section overlays */}
                        {rightPanelMode === 'grobid' && grobidSections.filter(
                          s => s.page === pageNum && s.w > 0
                        ).map(sec => {
                          const isActive = grobidActiveId === sec.id;
                          const pdfPageWidth = 595;
                          const pdfPageHeight = 842;
                          return (
                            <div
                              key={`gsec-${sec.id}`}
                              className={`grobid-annotation-overlay${isActive ? ' active' : ''}`}
                              style={{
                                position: 'absolute',
                                left: `${(sec.x / pdfPageWidth) * 100}%`,
                                top: `${(1 - (sec.y + sec.h) / pdfPageHeight) * 100}%`,
                                width: `${(sec.w / pdfPageWidth) * 100}%`,
                                height: `${(sec.h / pdfPageHeight) * 100}%`,
                                border: '1.5px solid #10b981',
                                backgroundColor: isActive ? 'rgba(16,185,129,0.18)' : 'rgba(16,185,129,0.07)',
                                zIndex: isActive ? 10 : 5,
                                pointerEvents: 'auto',
                                cursor: 'pointer',
                                transition: 'opacity 0.1s, box-shadow 0.1s'
                              }}
                              onClick={e => { e.stopPropagation(); setGrobidActiveId(sec.id); }}
                              title={sec.title}
                            />
                          );
                        })}
                      </div>
                    </div>
                  );
                })}
              </Document>
              {numPages && (
                <div className="pdf-page-counter">{pdfPage} / {numPages}</div>
              )}
            </>
          ) : (
            <div className="pdf-empty">
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#cbd5e1" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
                <line x1="16" y1="13" x2="8" y2="13"/>
                <line x1="16" y1="17" x2="8" y2="17"/>
              </svg>
              <p>Select a document from the library</p>
            </div>
          )}
        </div>

        {pendingPin && (
          <div
            className="pdf-pin-form"
            style={{ top: pendingPin.formY, left: Math.min(pendingPin.formX, window.innerWidth - 260) }}
          >
            <div className="pdf-pin-form-header">Add sticky note</div>
            <textarea
              className="pdf-pin-form-textarea"
              autoFocus
              placeholder="Type your note…"
              value={pinDraft}
              onChange={e => setPinDraft(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); savePendingPin(); }
                if (e.key === 'Escape') { setPendingPin(null); setPinDraft(''); }
              }}
              rows={3}
            />
            <div className="pdf-pin-form-actions">
              <button className="pdf-pin-save-btn" onClick={savePendingPin}>Save</button>
              <button className="pdf-pin-cancel-btn" onClick={() => { setPendingPin(null); setPinDraft(''); }}>Cancel</button>
            </div>
          </div>
        )}
      </div>}

      {activeDocId && <><div className="panel-resize-handle" onMouseDown={handleResizeMouseDown} />

      {/* ================================================================
          CONTENT PANEL — INDEX / NOTES / ANALYSIS / GROBID
          ================================================================ */}
      <div className="content-panel" style={contentPanelWidth ? { width: contentPanelWidth, flex: 'none' } : undefined}>

        <div className="cp-header">
          <div className="cp-mode-toggle">
            <button className={`cp-mode-btn ${rightPanelMode === 'pageindex' ? 'active' : ''}`} onClick={() => setRightPanelMode('pageindex')}>PageIndex</button>
            <button className={`cp-mode-btn ${rightPanelMode === 'grobid' ? 'active' : ''}`} onClick={() => setRightPanelMode('grobid')}>Grobid</button>
          </div>
          {rightPanelMode === 'pageindex' && (
            <div className="cp-doc-tabs">
              <button className={`cp-doc-tab ${docViewMode === 'index' ? 'active' : ''}`} onClick={() => setDocViewMode('index')}>INDEX</button>
              <button className={`cp-doc-tab ${docViewMode === 'notes' ? 'active' : ''}`} onClick={() => setDocViewMode('notes')}>NOTES</button>
              <button className={`cp-doc-tab ${docViewMode === 'analysis' ? 'active' : ''}`} onClick={() => setDocViewMode('analysis')}>ANALYSIS</button>
            </div>
          )}
          {rightPanelMode === 'grobid' && (
            <div className="cp-grobid-status">
              <span className={`gp-status-dot ${grobidStatus === 'connected' ? 'ok' : grobidStatus === 'error' ? 'error' : ''}`}></span>
              <span className="gp-status-text">{grobidStatus === 'connected' ? 'Connected' : grobidStatus === 'error' ? 'Offline' : 'Checking...'}</span>
            </div>
          )}
        </div>

        {rightPanelMode === 'grobid' && (
          <div className="cp-body cp-grobid-body">
            {/* Extract button + view toggle */}
            <div className="gp-actions">
              <button className="gp-extract-btn" onClick={handleGrobidExtract} disabled={grobidExtracting}>
                {grobidExtracting ? <span className="spinner-sm" /> : <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="12" y1="18" x2="12" y2="12"/><line x1="9" y1="15" x2="15" y2="15"/></svg>}
                <span>{grobidExtracting ? 'Extracting...' : 'Extract'}</span>
              </button>
              {(grobidSections.length > 0 || grobidRawXml) && (
                <div className="gp-view-toggle">
                  <button className={`gp-view-btn ${grobidView === 'sections' ? 'active' : ''}`} onClick={() => setGrobidView('sections')}>Sections</button>
                  <button className={`gp-view-btn ${grobidView === 'xml' ? 'active' : ''}`} onClick={() => setGrobidView('xml')}>Raw XML</button>
                </div>
              )}
            </div>
            {/* Body: sections or raw XML */}
            <div className="gp-body">
              {!grobidSections.length && !grobidRawXml ? (
                <div className="gp-empty">
                  <span className="gp-empty-icon">📄</span>
                  <p>Click Extract to analyze this document with GROBID</p>
                </div>
              ) : grobidView === 'xml' ? (
                <div className="gp-xml-pane">
                  {grobidRawXml ? (
                    <textarea className="gp-xml-textarea" readOnly value={grobidRawXml} spellCheck={false} />
                  ) : (
                    <div className="gp-empty"><p>No XML available</p></div>
                  )}
                </div>
              ) : !grobidSections.length ? (
                <div className="gp-empty">
                  <p>No sections detected in this document.</p>
                  <p style={{fontSize:'11px',opacity:0.7}}>This document may lack structured headings, or try clicking Extract to re-analyse.</p>
                </div>
              ) : (
                <div className="gp-annotations">
                  {grobidSections.map(sec => {
                    const isExpanded = grobidExpandedId === sec.id;
                    const note = grobidNotes[sec.id] ?? '';
                    return (
                      <div
                        key={sec.id}
                        className={`gp-card ${grobidActiveId === sec.id ? 'active' : ''} ${isExpanded ? 'expanded' : ''}`}
                        onMouseEnter={() => setGrobidActiveId(sec.id)}
                        onMouseLeave={() => setGrobidActiveId(null)}
                      >
                        <div className="gp-card-header" onClick={() => { setGrobidExpandedId(isExpanded ? null : sec.id); if (sec.page > 0) scrollToPage(sec.page); }}>
                          {sec.page > 0 && <button className="gp-page-btn" onClick={e => { e.stopPropagation(); scrollToPage(sec.page); }}>p.{sec.page}</button>}
                          <span className="gp-section-title">{sec.title}</span>
                          {note && <span className="gp-has-note" title="Has note">✎</span>}
                          <span className="gp-expand-icon">{isExpanded ? '▲' : '▼'}</span>
                        </div>
                        {isExpanded && (
                          <>
                            {sec.body_text && <div className="gp-card-text">{sec.body_text}</div>}
                            <div className="gp-note-area" onClick={e => e.stopPropagation()}>
                              <textarea
                                className="gp-note-input"
                                placeholder="Add a note about this section..."
                                value={note}
                                onChange={e => setGrobidNotes(prev => ({ ...prev, [sec.id]: e.target.value }))}
                                onBlur={e => handleGrobidNoteSave(sec.id, e.target.value)}
                              />
                            </div>
                          </>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}

        {rightPanelMode === 'pageindex' && <div className="cp-body">
          {!activeDocId ? (
            <div className="doc-col-empty">
              <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" opacity="0.3">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                <polyline points="14 2 14 8 20 8"/>
              </svg>
              <span>No document selected</span>
            </div>
          ) : !activeDocDetails ? (
            <div className="doc-col-loading"><span className="spinner-sm" /> Loading…</div>
          ) : docViewMode === 'index' ? (
            !activeDocDetails.tree ? (
              <div className="proc-panel">
                <div className="proc-steps">
                  {/* Step 1: Extract */}
                  <div className={`proc-step ${['parsed','structuring','done'].includes(activeDocDetails.status) ? 'done' : activeDocDetails.status === 'parsing' ? 'running' : ''}`}>
                    <div className="proc-step-header">
                      <span className="proc-step-num">1</span>
                      <span className="proc-step-title">Extract Text</span>
                      {activeDocDetails.status === 'parsing' && (
                        <>
                          <span className="spinner-sm" />
                          <button className="proc-stop-btn" onClick={handleCancelProcessing} title="Stop">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><rect x="4" y="4" width="16" height="16" rx="2"/></svg>
                          </button>
                        </>
                      )}
                      {['parsed','structuring','done'].includes(activeDocDetails.status) && (
                        <>
                          <svg className="proc-check" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
                          <button className="proc-view-btn" onClick={handleOpenTextModal} title="View extracted text">
                            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>
                            </svg>
                          </button>
                        </>
                      )}
                    </div>
                    <p className="proc-step-desc">OCR and extract raw text from all pages.</p>
                    {(activeDocDetails.status === 'pending' || activeDocDetails.status === 'failed') && (
                      <button className="proc-btn" onClick={handleTriggerParse}>
                        {activeDocDetails.status === 'failed' ? 'Retry Extract' : 'Extract Text'}
                      </button>
                    )}
                  </div>

                  {/* Step 2: Index */}
                  <div className={`proc-step ${activeDocDetails.status === 'done' ? 'done' : activeDocDetails.status === 'structuring' ? 'running' : activeDocDetails.status !== 'parsed' ? 'disabled' : ''}`}>
                    <div className="proc-step-header">
                      <span className="proc-step-num">2</span>
                      <span className="proc-step-title">Build Index</span>
                      {activeDocDetails.status === 'structuring' && (
                        <>
                          <span className="spinner-sm" />
                          <button className="proc-stop-btn" onClick={handleCancelProcessing} title="Stop">
                            <svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><rect x="4" y="4" width="16" height="16" rx="2"/></svg>
                          </button>
                        </>
                      )}
                    </div>
                    <p className="proc-step-desc">Build hierarchical structure with LLM reasoning.</p>
                    {activeDocDetails.status === 'parsed' && (
                      <button className="proc-btn" onClick={handleTriggerStructure}>
                        Build Index
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <div className="cp-tree">
                {(activeDocDetails.tree.structure || []).map((node, i) => (
                  <TreeNode
                    key={i} node={node} level={0}
                    onNodeClick={scrollToPage}
                    activePage={pdfPage}
                    annotations={annotations}
                    editingAnnotationNodeId={editingAnnotationNodeId}
                    setEditingAnnotationNodeId={setEditingAnnotationNodeId}
                    annotationDraft={annotationDraft}
                    setAnnotationDraft={setAnnotationDraft}
                    onAnnotationSave={handleAnnotationSave}
                  />
                ))}
              </div>
            )
          ) : docViewMode === 'notes' ? (
            (() => {
              const humanNotes = annotations.filter(a => (a.source || 'human') === 'human');
              const agentNotes = annotations.filter(a => a.source === 'agent');
              const filtered = annotations.filter(a => {
                if (notesFilter === 'human') return (a.source || 'human') === 'human';
                if (notesFilter === 'agent') return a.source === 'agent';
                if (notesFilter === 'flag')  return a.note_type === 'flag';
                return true;
              }).sort((a, b) => (a.anchor_page || 0) - (b.anchor_page || 0));

              const noteTypeBadge = (type, severity) => {
                const labels = { summary: 'Summary', flag: 'Flag', quote: 'Quote', cross_ref: 'Cross-ref' };
                const cls = `notes-type-badge ${type || 'human'}${severity ? ` sev-${severity}` : ''}`;
                return <span className={cls}>{labels[type] || 'Note'}{severity ? ` ·${severity[0].toUpperCase()}` : ''}</span>;
              };

              return (
                <div className="notes-view">
                  <div className="notes-strip">
                    <div className="notes-filters">
                      {[['all','All'],['human','Human'],['agent','Agent'],['flag','Flags']].map(([v,l]) => (
                        <button key={v} className={`notes-filter-btn ${notesFilter===v?'active':''}`} onClick={() => setNotesFilter(v)}>
                          {l}{v==='agent'&&agentNotes.length>0?` ${agentNotes.length}`:''}{v==='human'&&humanNotes.length>0?` ${humanNotes.length}`:''}
                        </button>
                      ))}
                    </div>
                    <button className="notes-add-btn" onClick={() => { setNotesAddOpen(v => !v); setNotesAddPage(String(pdfPage||1)); setNotesAddBody(''); }} title="Add note">
                      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                        <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                      </svg>
                    </button>
                  </div>

                  {notesAddOpen && (
                    <div className="notes-add-form">
                      <div className="notes-add-row">
                        <span className="notes-add-label">Page</span>
                        <input className="notes-add-page-input" type="number" min="1" value={notesAddPage} onChange={e => setNotesAddPage(e.target.value)} />
                      </div>
                      <textarea className="notes-add-textarea" rows={3} placeholder="Write a note…" value={notesAddBody} onChange={e => setNotesAddBody(e.target.value)} autoFocus />
                      <div className="notes-add-actions">
                        <button className="notes-add-save" onClick={handleAddNote} disabled={!notesAddBody.trim()}>Save</button>
                        <button className="notes-add-cancel" onClick={() => setNotesAddOpen(false)}>Cancel</button>
                      </div>
                    </div>
                  )}

                  {annotations.length === 0 && !notesGenerating && (
                    <div className="notes-empty">
                      <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" opacity="0.3">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                        <polyline points="14 2 14 8 20 8"/>
                        <line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>
                      </svg>
                      <p>No notes yet</p>
                      {activeDocDetails?.tree && (
                        <button className="notes-generate-btn" onClick={handleGenerateNotes}>
                          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
                          </svg>
                          Generate Notes with AI
                        </button>
                      )}
                    </div>
                  )}

                  {notesGenerating && (
                    <div className="notes-generating">
                      <span className="spinner-sm" />
                      <span>Note Builder Agent running…</span>
                    </div>
                  )}

                  {!notesGenerating && filtered.length > 0 && (
                    <div className="notes-list">
                      {agentNotes.length > 0 && (
                        <button className="notes-regen-btn" onClick={handleGenerateNotes} title="Re-generate AI notes">
                          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>
                            <path d="M3 3v5h5"/>
                          </svg>
                          Re-generate
                        </button>
                      )}
                      {filtered.map(note => (
                        <div key={note.id} className={`notes-card ${note.note_type || 'human'} ${note.severity ? `sev-${note.severity}` : ''}`}>
                          <div className="notes-card-header">
                            <button className="notes-card-page" onClick={() => scrollToPage(note.anchor_page)} title={`Go to page ${note.anchor_page}`}>
                              p.{note.anchor_page}
                            </button>
                            {note.anchor_title && <span className="notes-card-section">{note.anchor_title}</span>}
                            <div className="notes-card-badges">
                              {noteTypeBadge(note.note_type, note.severity)}
                              <span className={`notes-source-badge ${note.source || 'human'}`}>{note.source === 'agent' ? 'AI' : '✏'}</span>
                            </div>
                          </div>
                          <div className="notes-card-body">{note.body}</div>
                          <div className="notes-card-actions">
                            <button className="notes-card-delete" title="Delete note"
                              onClick={async () => {
                                await fetch(`${API}/api/annotations/${note.id}`, { method: 'DELETE' }).catch(() => {});
                                setAnnotations(prev => prev.filter(a => a.id !== note.id));
                              }}>
                              <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                                <polyline points="3 6 5 6 21 6"/>
                                <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>
                              </svg>
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {!notesGenerating && annotations.length > 0 && filtered.length === 0 && (
                    <div className="notes-empty"><p>No {notesFilter} notes</p></div>
                  )}

                  {!notesGenerating && agentNotes.length === 0 && humanNotes.length > 0 && activeDocDetails?.tree && (
                    <div className="notes-generate-row">
                      <button className="notes-generate-btn" onClick={handleGenerateNotes}>
                        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                          <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>
                        </svg>
                        Generate AI Notes
                      </button>
                    </div>
                  )}
                </div>
              );
            })()
          ) : (
            /* ── ANALYSIS tab ── */
            <div className="analysis-view">
              {!analysisData && !analysisGenerating && (
                <div className="analysis-empty">
                  <p>Extract structured information from this document using AI analysis passes.</p>
                  <button className="analysis-run-btn" onClick={handleRunAnalysis}>
                    &#9654; Run Analysis
                  </button>
                </div>
              )}
              {analysisGenerating && (
                <div className="analysis-generating">
                  <span className="spinner-sm" /> Running analysis…
                  {analysisPasses.length > 0 && (
                    <div className="analysis-passes">
                      {analysisPasses.map((p, i) => (
                        <span key={p.id}>Pass {i + 1}: {p.label}</span>
                      ))}
                    </div>
                  )}
                </div>
              )}
              {analysisData && (
                <>
                  <div className="analysis-nav">
                    {[
                      { id: 'facts',     label: 'Facts',     count: analysisData.facts?.length },
                      { id: 'citations', label: 'Citations', count: analysisData.citations?.length },
                      { id: 'issues',    label: 'Issues',    count: analysisData.issues?.length },
                      { id: 'prayers',   label: 'Prayers',   count: analysisData.prayers?.length },
                    ].map(s => (
                      <button
                        key={s.id}
                        className={`analysis-nav-btn${analysisSection === s.id ? ' active' : ''}`}
                        onClick={() => setAnalysisSection(s.id)}
                      >
                        {s.label}
                        {s.count > 0 && <span className="analysis-nav-count">{s.count}</span>}
                      </button>
                    ))}
                    <button className="analysis-rerun-btn" onClick={handleRunAnalysis} title="Re-run">&#8635;</button>
                  </div>

                  {analysisSection === 'facts' && (
                    <div className="analysis-list">
                      {(analysisData.facts || []).map((f, i) => (
                        <div key={i} className="analysis-fact-card">
                          <div className="analysis-card-header">
                            <span className={`analysis-party-badge ${(f.party||'General').toLowerCase()}`}>{f.party || 'General'}</span>
                            {f.page_index && (
                              <button className="analysis-page-pill" onClick={() => scrollToPage(f.page_index)}>p.{f.page_index}</button>
                            )}
                          </div>
                          <div className="analysis-card-body">{f.statement}</div>
                        </div>
                      ))}
                    </div>
                  )}

                  {analysisSection === 'citations' && (
                    <div className="analysis-list">
                      {(analysisData.citations || []).map((c, i) => (
                        <div key={i} className="analysis-citation-card">
                          <div className="analysis-card-header">
                            <span className={`analysis-type-badge ${c.type}`}>{c.type}</span>
                            {c.page_index && (
                              <button className="analysis-page-pill" onClick={() => scrollToPage(c.page_index)}>p.{c.page_index}</button>
                            )}
                          </div>
                          <div className="analysis-citation-text">{c.citation}</div>
                          {c.context && <div className="analysis-citation-context">{c.context}</div>}
                        </div>
                      ))}
                    </div>
                  )}

                  {analysisSection === 'issues' && (
                    <div className="analysis-list">
                      {(analysisData.issues || []).map((iss, i) => (
                        <div key={i} className="analysis-issue-card">
                          <div className="analysis-card-header">
                            <span className={`analysis-issue-type ${iss.issue_type}`}>{iss.issue_type}</span>
                          </div>
                          <div className="analysis-issue-statement">{iss.issue_statement}</div>
                          {(iss.petitioner_position || iss.respondent_position) && (
                            <div className="analysis-issue-positions">
                              {iss.petitioner_position && (
                                <div className="analysis-position pet"><span>P:</span> {iss.petitioner_position}</div>
                              )}
                              {iss.respondent_position && (
                                <div className="analysis-position res"><span>R:</span> {iss.respondent_position}</div>
                              )}
                            </div>
                          )}
                          {iss.supporting_citations?.length > 0 && (
                            <div className="analysis-issue-citations">
                              {iss.supporting_citations.map((c, j) => (
                                <span key={j} className="analysis-citation-chip">{c}</span>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {analysisSection === 'prayers' && (
                    <div className="analysis-list">
                      {(analysisData.prayers || []).map((p, i) => (
                        <div key={i} className={`analysis-prayer-card${p.interim ? ' interim' : ''}`}>
                          <div className="analysis-card-header">
                            <span className="analysis-party-badge petitioner">{p.party || 'Petitioner'}</span>
                            {p.interim && <span className="analysis-interim-badge">INTERIM</span>}
                            {p.page_index && (
                              <button className="analysis-page-pill" onClick={() => scrollToPage(p.page_index)}>p.{p.page_index}</button>
                            )}
                          </div>
                          <div className="analysis-card-body">{p.relief_sought}</div>
                          {p.legal_basis && <div className="analysis-prayer-basis">{p.legal_basis}</div>}
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </div>
          )}
        </div>}
      </div></>}


      {renderLogBeacon()}

      {/* ================================================================
          DELETE CONFIRM MODAL
          ================================================================ */}
      {deleteConfirmDocId && (() => {
        const doc = documents.find(d => d.id === deleteConfirmDocId);
        return (
          <div className="modal-backdrop" onClick={() => setDeleteConfirmDocId(null)}>
            <div className="modal modal-sm" onClick={e => e.stopPropagation()}>
              <div className="modal-header">
                <span className="modal-title">Delete document?</span>
              </div>
              <div style={{ padding: '0 20px 6px', fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                <strong style={{ color: 'var(--text-primary)' }}>{doc?.original_filename}</strong> will be permanently removed from the library and disk. This cannot be undone.
              </div>
              <div className="modal-actions">
                <button className="modal-btn-cancel" onClick={() => setDeleteConfirmDocId(null)}>Cancel</button>
                <button className="modal-btn-danger" onClick={() => handleDeleteDoc(deleteConfirmDocId)}>Delete</button>
              </div>
            </div>
          </div>
        );
      })()}

      {/* ================================================================
          EXTRACTED TEXT MODAL
          ================================================================ */}
      {textModalOpen && (
        <div className="modal-backdrop" onClick={() => setTextModalOpen(false)}>
          <div className="text-modal" onClick={e => e.stopPropagation()}>
            <div className="text-modal-header">
              <span className="text-modal-title">Extracted Text</span>
              <span className="text-modal-sub">
                {documents.find(d => d.id === activeDocId)?.original_filename || ''}
              </span>
              <button className="text-modal-close" onClick={() => setTextModalOpen(false)}>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                </svg>
              </button>
            </div>
            <div className="text-modal-body">
              {textModalPages === null ? (
                <p className="text-modal-err">Failed to load extracted text.</p>
              ) : textModalPages.length === 0 ? (
                <div className="text-modal-loading"><span className="spinner-sm" /> Loading…</div>
              ) : (
                textModalPages.map((pg, pi) => (
                  <div key={pi} className="text-modal-page">
                    <div className="text-modal-page-label">Page {pg.page}</div>
                    <div className="text-modal-page-text">
                      {(pg.blocks || []).map((b, bi) => (
                        b.is_header
                          ? <p key={bi} className="text-modal-heading">{b.text}</p>
                          : <p key={bi} className="text-modal-para">{b.text}</p>
                      ))}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
