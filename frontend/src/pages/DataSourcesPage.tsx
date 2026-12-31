import React, { useEffect, useState } from 'react';
import { Upload, Trash2, Search, RefreshCw, FileUp, Eye, X, CheckCircle2, ArrowRight } from 'lucide-react';
import { api } from '../services/api';
import {
  ConnectorStatus,
  DataSourceIngestResult,
  DataSourcePreview,
  DataSourceRecord,
  DatasetSchemaField,
  DocumentMetadata,
  EvidenceSearchResult,
  PdfSuggestion,
  UploadedDataSource,
  ValidationSummary,
} from '../types';
import {
  AlertBanner,
  Button,
  Card,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Input,
  LoadingState,
  ResponsiveTable,
  Select,
  StatusBadge,
  useToast,
} from '../components/common/UI';

const MAPPING_FIELDS: Array<{ key: string; label: string }> = [
  { key: 'supplier_id', label: 'Supplier ID' },
  { key: 'supplier_name', label: 'Supplier Name' },
  { key: 'region', label: 'Region / Country' },
  { key: 'revenue', label: 'Revenue / Spend' },
  { key: 'risk_score', label: 'Risk Score' },
];

const CONNECTOR_SLUGS: Record<string, string> = {
  'SEC EDGAR': 'sec-edgar',
  'UN Comtrade': 'un-comtrade',
  'Open Supply Hub': 'open-supply-hub',
  'World Bank Open Data': 'world-bank',
};

interface DataSourcesPageProps {
  onDataSourcesChanged?: () => void;
}

export const DataSourcesPage: React.FC<DataSourcesPageProps> = ({ onDataSourcesChanged }) => {
  const { pushToast } = useToast();
  const [docs, setDocs] = useState<DocumentMetadata[]>([]);
  const [sources, setSources] = useState<UploadedDataSource[]>([]);
  const [connectors, setConnectors] = useState<ConnectorStatus[]>([]);
  const [searchQuery, setSearchQuery] = useState('Pacific Silicon single source');
  const [searchResults, setSearchResults] = useState<EvidenceSearchResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [syncing, setSyncing] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<DocumentMetadata | null>(null);
  const [deleteSourceTarget, setDeleteSourceTarget] = useState<UploadedDataSource | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Module 1: Preview -> Mapping -> Ingest -> Result pipeline
  const [datasetType, setDatasetType] = useState<'auto' | 'suppliers' | 'inventory' | 'financials' | 'links' | 'pdf'>('auto');
  const [schemas, setSchemas] = useState<Record<string, DatasetSchemaField[]>>({});
  const [validation, setValidation] = useState<ValidationSummary | null>(null);
  const [suggestions, setSuggestions] = useState<PdfSuggestion[]>([]);
  const [sugEdits, setSugEdits] = useState<Record<string, { value: string; period: string }>>({});
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<DataSourcePreview | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [previewing, setPreviewing] = useState(false);
  const [ingesting, setIngesting] = useState(false);
  const [ingestResult, setIngestResult] = useState<DataSourceIngestResult | null>(null);
  const [ingestError, setIngestError] = useState<string | null>(null);
  const [drawerSource, setDrawerSource] = useState<UploadedDataSource | null>(null);
  const [drawerRecords, setDrawerRecords] = useState<DataSourceRecord[]>([]);
  const [drawerLoading, setDrawerLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [docList, connList, srcList, schemaRes, sugList] = await Promise.all([
        api.fetchDocuments(),
        api.fetchConnectorsStatus(),
        typeof api.fetchDataSources === 'function' ? api.fetchDataSources().catch(() => []) : Promise.resolve([]),
        typeof api.fetchDatasetSchemas === 'function' ? api.fetchDatasetSchemas().catch(() => null) : Promise.resolve(null),
        typeof api.fetchPdfSuggestions === 'function' ? api.fetchPdfSuggestions('pending').catch(() => []) : Promise.resolve([]),
      ]);
      setDocs(docList);
      setConnectors(connList);
      setSources(srcList);
      if (schemaRes?.schemas) setSchemas(schemaRes.schemas);
      setSuggestions(sugList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data sources.');
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadTemplate = async (dtype: string, fmt: 'csv' | 'xlsx') => {
    try {
      const { blob, filename } = await api.downloadDatasetTemplate(dtype, fmt);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      pushToast(`Downloaded ${filename}.`, 'info');
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : 'Failed to download template.');
    }
  };

  const handleSelectIngestFile = async (file: File) => {
    setIngestError(null);
    setIngestResult(null);
    setPreview(null);
    setValidation(null);
    setPendingFile(file);
    setPreviewing(true);
    try {
      if (datasetType !== 'auto' && typeof api.previewTypedDataSource === 'function') {
        const prev = await api.previewTypedDataSource(file, datasetType);
        setPreview(prev);
        setMapping(prev.suggested_mapping || {});
        setValidation(prev.validation || null);
      } else {
        const prev = await api.previewDataSource(file);
        setPreview(prev);
        setMapping(prev.suggested_mapping || {});
      }
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : 'Failed to preview file.');
      setPendingFile(null);
    } finally {
      setPreviewing(false);
    }
  };

  const handleConfirmSuggestion = async (sug: PdfSuggestion) => {
    const edited = sugEdits[sug.id];
    try {
      await api.confirmPdfSuggestion(sug.id, {
        value: edited?.value ?? sug.suggested_value,
        period: edited?.period ?? (sug.period || undefined),
      });
      setSuggestions((prev) => prev.filter((x) => x.id !== sug.id));
      pushToast(`Confirmed ${sug.field_name} from ${sug.filename} (${sug.page_ref}).`, 'success');
      onDataSourcesChanged?.();
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : 'Failed to confirm suggestion.');
    }
  };

  const handleRejectSuggestion = async (sug: PdfSuggestion) => {
    try {
      await api.rejectPdfSuggestion(sug.id);
      setSuggestions((prev) => prev.filter((x) => x.id !== sug.id));
      pushToast(`Rejected suggested value for ${sug.field_name}.`, 'info');
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : 'Failed to reject suggestion.');
    }
  };

  const handleConfirmIngest = async () => {
    if (!pendingFile) return;
    setIngesting(true);
    setIngestError(null);
    try {
      const res =
        datasetType !== 'auto' && typeof api.ingestTypedDataSource === 'function'
          ? await api.ingestTypedDataSource(pendingFile, mapping, datasetType)
          : await api.ingestDataSource(pendingFile, mapping);
      setIngestResult(res);
      setPreview(null);
      setValidation(null);
      setPendingFile(null);
      pushToast(`Ingested ${res.records_ingested} records and added ${res.graph_nodes_added} graph node(s).`, 'success');
      onDataSourcesChanged?.();
      await load();
    } catch (err) {
      setIngestError(err instanceof Error ? err.message : 'Ingestion failed.');
    } finally {
      setIngesting(false);
    }
  };

  const handleOpenRecords = async (src: UploadedDataSource) => {
    setDrawerSource(src);
    setDrawerLoading(true);
    setDrawerRecords([]);
    try {
      const res = await api.fetchDataSourceRecords(src.id);
      setDrawerRecords(res.records || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load source records.');
    } finally {
      setDrawerLoading(false);
    }
  };

  const confirmDeleteSource = async () => {
    if (!deleteSourceTarget) return;
    try {
      await api.deleteDataSource(deleteSourceTarget.id);
      setSources((prev) => prev.filter((s) => s.id !== deleteSourceTarget.id));
      pushToast(`Deleted data source "${deleteSourceTarget.filename}".`, 'info');
      onDataSourcesChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete data source.');
    } finally {
      setDeleteSourceTarget(null);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const uploadSelectedFile = async (file: File) => {
    setUploading(true);
    setError(null);
    try {
      await api.uploadDocument(file);
      pushToast(`Uploaded & indexed "${file.name}".`, 'success');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Document upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await uploadSelectedFile(file);
    e.target.value = '';
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      await uploadSelectedFile(file);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.deleteDocument(deleteTarget.doc_id);
      setDocs((prev) => prev.filter((d) => d.doc_id !== deleteTarget.doc_id));
      pushToast(`Deleted document "${deleteTarget.filename}".`, 'info');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete document (ADMIN role required).');
    } finally {
      setDeleteTarget(null);
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    try {
      const res = await api.searchEvidence(searchQuery, 5);
      setSearchResults(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Hybrid retrieval search failed.');
    }
  };

  const handleSync = async (sourceName: string) => {
    const slug = CONNECTOR_SLUGS[sourceName];
    if (!slug) return;
    setSyncing(slug);
    try {
      await api.syncConnector(slug);
      const updated = await api.fetchConnectorsStatus();
      setConnectors(updated);
      pushToast(`Synchronized connector: ${sourceName}.`, 'success');
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to sync ${sourceName}.`);
    } finally {
      setSyncing(null);
    }
  };

  if (loading) return <LoadingState message="Loading RAG documents and connectors..." />;

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Module 1: Live File Upload -> Preview & Mapping -> Graph/Vector Ingestion */}
      <Card
        title="Live Data Source Ingestion"
        subtitle="Upload CSV, XLSX, JSON, or PDF (max 10 MB) -> preview rows, map fields & validate -> index into workspace tables, search index & graph"
        action={
          <label className="cursor-pointer px-3 py-1.5 rounded-md bg-nexus-btnPrimary hover:bg-nexus-btnPrimaryHover text-nexus-btnPrimaryText text-xs font-medium inline-flex items-center gap-1.5 transition-colors duration-150">
            <Upload className="h-3.5 w-3.5" strokeWidth={1.75} />
            {previewing ? 'Parsing...' : 'Select File to Preview'}
            <input
              type="file"
              accept=".csv,.xlsx,.json,.pdf"
              aria-label="Select file for live ingestion preview"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleSelectIngestFile(f);
                e.target.value = '';
              }}
              className="hidden"
            />
          </label>
        }
      >
        <div className="space-y-4">
          {ingestError && <ErrorBanner message={ingestError} />}

          {/* Dataset Type Selector + Downloadable CSV/XLSX Templates */}
          <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-nexus-border text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <label htmlFor="ds-dataset-type" className="text-nexus-muted font-medium">
                Dataset type
              </label>
              <Select
                id="ds-dataset-type"
                value={datasetType}
                onChange={(e) => {
                  setDatasetType(e.target.value as typeof datasetType);
                  setValidation(null);
                }}
                className="w-48 py-1"
              >
                <option value="auto">Auto / General Upload</option>
                <option value="suppliers">Suppliers (typed)</option>
                <option value="inventory">Inventory (typed)</option>
                <option value="financials">Financials (typed)</option>
                <option value="links">Supply Links (Supplier-Part-Product)</option>
                <option value="pdf">PDF Report (human review)</option>
              </Select>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] text-nexus-muted mr-1">Templates:</span>
              {(['suppliers', 'inventory', 'financials', 'links'] as const).map((dt) => (
                <div key={dt} className="inline-flex items-center rounded border border-nexus-border overflow-hidden text-[10px] font-mono">
                  <button
                    type="button"
                    onClick={() => handleDownloadTemplate(dt, 'csv')}
                    className="px-1.5 py-0.5 bg-nexus-surface hover:bg-nexus-elevated text-nexus-text capitalize"
                  >
                    {dt} CSV
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDownloadTemplate(dt, 'xlsx')}
                    className="px-1.5 py-0.5 bg-nexus-elevated hover:bg-nexus-hover text-nexus-muted border-l border-nexus-border"
                  >
                    XLSX
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Step progress strip */}
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-nexus-muted">
            {['1. Upload', '2. Preview & Map', '3. Ingest', '4. Summary'].map((stepLabel, idx) => {
              const active =
                (idx === 0 && !preview && !ingestResult) ||
                (idx === 1 && Boolean(preview)) ||
                (idx === 2 && ingesting) ||
                (idx === 3 && Boolean(ingestResult));
              return (
                <React.Fragment key={stepLabel}>
                  <span
                    className={`px-2 py-0.5 rounded font-medium border ${
                      active
                        ? 'bg-nexus-elevated text-nexus-text border-nexus-borderStrong'
                        : 'bg-transparent text-nexus-muted border-transparent'
                    }`}
                  >
                    {stepLabel}
                  </span>
                  {idx < 3 && <ArrowRight className="h-3 w-3 text-nexus-muted" strokeWidth={1.75} aria-hidden="true" />}
                </React.Fragment>
              );
            })}
          </div>

          {!preview && !ingestResult && (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                const f = e.dataTransfer.files?.[0];
                if (f) handleSelectIngestFile(f);
              }}
              className={`rounded-md border border-dashed p-5 text-center transition-colors duration-150 ${
                dragging ? 'border-nexus-borderStrong bg-nexus-elevated' : 'border-nexus-border bg-nexus-elevated/40'
              }`}
            >
              <FileUp className="h-5 w-5 text-nexus-muted mx-auto mb-1.5" strokeWidth={1.75} aria-hidden="true" />
              <p className="text-xs font-medium text-nexus-text">
                {previewing
                  ? 'Validating schema and building preview...'
                  : 'Drop a supplier CSV, JSON dataset, or PDF report here to preview before ingesting'}
              </p>
              <p className="text-[11px] text-nexus-muted mt-0.5">
                Validates extension allowlist, size limit (10 MB), UTF-8 decoding, PDF signature, and SHA-256 duplicates.
              </p>
            </div>
          )}

          {preview && (
            <div className="space-y-4 border-t border-nexus-border pt-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-nexus-text">{preview.filename}</span>
                  <span className="px-1.5 py-0.5 rounded bg-nexus-elevated border border-nexus-border font-mono text-[10px] uppercase text-nexus-muted">
                    {preview.file_type}
                  </span>
                  <span className="font-mono text-nexus-muted tabular-nums">
                    {preview.total_count} {preview.file_type === 'pdf' ? 'page(s)' : 'row(s)'}
                  </span>
                  {preview.duplicate_detected && (
                    <StatusBadge status="DUPLICATE SHA-256" hideIcon />
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      setPreview(null);
                      setPendingFile(null);
                    }}
                  >
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    loading={ingesting}
                    disabled={validation !== null && !validation.is_valid}
                    onClick={handleConfirmIngest}
                  >
                    {ingesting ? 'Ingesting...' : 'Confirm Ingestion'}
                  </Button>
                </div>
              </div>

              {validation && (
                <div
                  role="status"
                  className={`rounded-md border p-3 text-xs space-y-2 ${
                    validation.is_valid
                      ? 'bg-[var(--status-positive-bg)] border-[var(--status-positive-border)]'
                      : 'bg-[var(--status-critical-bg)] border-[var(--status-critical-border)]'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 font-medium text-nexus-text">
                    <span>
                      {validation.is_valid
                        ? 'Validation passed — ready to ingest'
                        : `Validation failed: ${validation.error_count} blocking error(s)`}
                    </span>
                    <span className="font-mono text-[11px] text-nexus-muted tabular-nums">
                      {validation.detected_currency ? `Currency: ${validation.detected_currency} · ` : ''}
                      {validation.warning_count} warning(s)
                    </span>
                  </div>
                  {validation.errors.length > 0 && (
                    <ul className="space-y-1 text-[11px] text-[var(--status-critical)] max-h-32 overflow-y-auto">
                      {validation.errors.slice(0, 12).map((err, i) => (
                        <li key={`ve-${i}`} className="font-mono">
                          [{err.row} / {err.column}] {err.message}
                        </li>
                      ))}
                    </ul>
                  )}
                  {validation.warnings.length > 0 && (
                    <ul className="space-y-1 text-[11px] text-[var(--status-warning)] max-h-24 overflow-y-auto">
                      {validation.warnings.slice(0, 8).map((w, i) => (
                        <li key={`vw-${i}`} className="font-mono">
                          [{w.row} / {w.column}] {w.message}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              {preview.file_type !== 'pdf' && preview.columns.length > 0 && (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
                  {(datasetType !== 'auto' && schemas[datasetType]?.length
                    ? schemas[datasetType]
                    : MAPPING_FIELDS.map((m) => ({ ...m, type: 'str', required: false, example: '' }))
                  ).map((field) => (
                    <div key={field.key}>
                      <label htmlFor={`map-${field.key}`} className="block text-[11px] text-nexus-muted mb-1">
                        {field.label}
                        {field.required && <span className="text-[var(--status-critical)] ml-0.5">*</span>}
                      </label>
                      <Select
                        id={`map-${field.key}`}
                        value={mapping[field.key] || ''}
                        onChange={(e) =>
                          setMapping((prev) => ({
                            ...prev,
                            [field.key]: e.target.value,
                          }))
                        }
                      >
                        <option value="">Unmapped</option>
                        {preview.columns.map((col) => (
                          <option key={col} value={col}>
                            {col}
                          </option>
                        ))}
                      </Select>
                    </div>
                  ))}
                </div>
              )}

              <ResponsiveTable caption="Upload preview sample records">
                <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                  <tr>
                    <th className="py-2 px-3 font-medium">Location</th>
                    <th className="py-2 px-3 font-medium">Parsed Preview</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-nexus-border">
                  {preview.sample_records.slice(0, 8).map((sr) => (
                    <tr key={sr.page_or_row} className="hover:bg-nexus-elevated/50">
                      <td className="py-2 px-3 font-mono text-[11px] text-nexus-muted whitespace-nowrap">
                        {sr.page_or_row}
                      </td>
                      <td className="py-2 px-3 text-nexus-text truncate max-w-2xl">{sr.snippet}</td>
                    </tr>
                  ))}
                </tbody>
              </ResponsiveTable>
            </div>
          )}

          {ingestResult && (
            <div className="rounded-md border border-[var(--status-positive-border)] bg-[var(--status-positive-bg)] p-3.5 text-xs flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-start gap-2">
                <CheckCircle2 className="h-4 w-4 text-[var(--status-positive)] shrink-0 mt-0.5" strokeWidth={1.75} />
                <div>
                  <div className="font-medium text-nexus-text">
                    Ingested <span className="font-mono">{ingestResult.filename}</span> into live intelligence store
                  </div>
                  <div className="text-[11px] text-nexus-muted font-mono tabular-nums mt-0.5">
                    Records: {ingestResult.records_ingested} &middot; Vectors: {ingestResult.vectors_indexed} &middot; Graph Nodes Added: {ingestResult.graph_nodes_added} &middot; Edges Added: {ingestResult.graph_edges_added}
                  </div>
                </div>
              </div>
              <Button variant="secondary" size="sm" onClick={() => setIngestResult(null)}>
                Dismiss
              </Button>
            </div>
          )}

          {suggestions.length > 0 && (
            <div className="pt-3 border-t border-nexus-border space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-xs font-medium text-nexus-text">
                  PDF Suggested Values — Human Review Required ({suggestions.length})
                </div>
                <span className="text-[11px] text-nexus-muted">
                  Candidates never affect analytics until confirmed.
                </span>
              </div>
              <ResponsiveTable caption="Pending PDF-extracted numeric suggestions">
                <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                  <tr>
                    <th className="py-2 px-3 font-medium">Source &amp; Page</th>
                    <th className="py-2 px-3 font-medium">Field</th>
                    <th className="py-2 px-3 font-medium">Value</th>
                    <th className="py-2 px-3 font-medium">Period</th>
                    <th className="py-2 px-3 font-medium">Excerpt</th>
                    <th className="py-2 px-3 font-medium text-right">Review</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-nexus-border text-xs">
                  {suggestions.map((sug) => {
                    const edit = sugEdits[sug.id];
                    return (
                      <tr key={sug.id} className="hover:bg-nexus-elevated/40">
                        <td className="py-2 px-3 font-mono text-[11px] whitespace-nowrap">
                          {sug.filename} ({sug.page_ref})
                        </td>
                        <td className="py-2 px-3 font-mono text-[11px] text-nexus-text whitespace-nowrap">
                          {sug.field_name}
                        </td>
                        <td className="py-2 px-3">
                          <Input
                            value={edit?.value ?? sug.suggested_value}
                            onChange={(e) =>
                              setSugEdits((prev) => ({
                                ...prev,
                                [sug.id]: {
                                  value: e.target.value,
                                  period: prev[sug.id]?.period ?? (sug.period || ''),
                                },
                              }))
                            }
                            aria-label={`Edit value for ${sug.field_name}`}
                            className="w-28 py-1 text-xs font-mono tabular-nums"
                          />
                        </td>
                        <td className="py-2 px-3">
                          <Input
                            value={edit?.period ?? (sug.period || '')}
                            onChange={(e) =>
                              setSugEdits((prev) => ({
                                ...prev,
                                [sug.id]: {
                                  value: prev[sug.id]?.value ?? sug.suggested_value,
                                  period: e.target.value,
                                },
                              }))
                            }
                            placeholder="2025-Q1"
                            aria-label={`Edit period for ${sug.field_name}`}
                            className="w-24 py-1 text-xs font-mono"
                          />
                        </td>
                        <td className="py-2 px-3 text-[11px] text-nexus-muted max-w-xs truncate" title={sug.excerpt || ''}>
                          {sug.excerpt}
                        </td>
                        <td className="py-2 px-3 text-right whitespace-nowrap space-x-1.5">
                          <Button size="sm" onClick={() => handleConfirmSuggestion(sug)}>
                            Confirm
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => handleRejectSuggestion(sug)}>
                            Reject
                          </Button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </ResponsiveTable>
            </div>
          )}

          {sources.length > 0 && (
            <div className="pt-3 border-t border-nexus-border space-y-2">
              <div className="text-xs font-medium text-nexus-text">Ingested Live Sources ({sources.length})</div>
              <ResponsiveTable caption="Ingested Live Data Sources">
                <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
                  <tr>
                    <th className="py-2 px-3 font-medium">Source</th>
                    <th className="py-2 px-3 font-medium">Type</th>
                    <th className="py-2 px-3 font-medium">Rows/Pages</th>
                    <th className="py-2 px-3 font-medium">Status</th>
                    <th className="py-2 px-3 font-medium">Uploaded</th>
                    <th className="py-2 px-3 font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-nexus-border">
                  {sources.map((src) => (
                    <tr key={src.id} className="hover:bg-nexus-elevated/50 transition-colors duration-150">
                      <td className="py-2 px-3 font-medium text-nexus-text">{src.filename}</td>
                      <td className="py-2 px-3">
                        <span className="px-1.5 py-0.5 rounded bg-nexus-elevated border border-nexus-border font-mono text-[10px] uppercase text-nexus-muted">
                          {src.file_type}
                        </span>
                      </td>
                      <td className="py-2 px-3 font-mono tabular-nums text-nexus-text">{src.row_or_page_count}</td>
                      <td className="py-2 px-3">
                        <span className="inline-flex items-center gap-1.5 text-[11px] text-nexus-text">
                          <span className="h-1.5 w-1.5 rounded-full bg-[var(--status-positive)]" aria-hidden="true" />
                          {src.status}
                        </span>
                      </td>
                      <td className="py-2 px-3 font-mono tabular-nums text-nexus-muted text-[11px]">
                        {src.created_at ? new Date(src.created_at).toLocaleDateString() : '—'}
                      </td>
                      <td className="py-2 px-3">
                        <div className="flex items-center gap-3">
                          <button
                            type="button"
                            onClick={() => handleOpenRecords(src)}
                            className="inline-flex items-center gap-1 text-nexus-text hover:underline text-xs"
                          >
                            <Eye className="h-3.5 w-3.5" strokeWidth={1.75} /> View Records
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteSourceTarget(src)}
                            className="inline-flex items-center gap-1 text-[var(--status-critical)] hover:underline text-xs"
                            aria-label={`Delete source ${src.filename}`}
                          >
                            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} /> Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </ResponsiveTable>
            </div>
          )}
        </div>
      </Card>

      {/* Drag & Drop + Document Registry */}
      <Card
        title="Document Intelligence & RAG Corpus"
        subtitle="Supported formats: PDF, CSV, JSON, TXT, MD (up to 25 MB; validated & stored with UUID filenames)"
        action={
          <label className="cursor-pointer px-3 py-1.5 rounded-md bg-nexus-btnPrimary hover:bg-nexus-btnPrimaryHover text-nexus-btnPrimaryText text-xs font-medium inline-flex items-center gap-1.5 transition-colors duration-150">
            <Upload className="h-3.5 w-3.5" strokeWidth={1.75} />
            {uploading ? 'Uploading...' : 'Upload Document'}
            <input type="file" accept=".pdf,.csv,.json,.txt,.md" onChange={handleUpload} className="hidden" />
          </label>
        }
      >
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
          className={`mb-5 rounded-md border border-dashed p-5 text-center transition-colors duration-150 ${
            dragging
              ? 'border-nexus-borderStrong bg-nexus-elevated'
              : 'border-nexus-border bg-nexus-elevated/40'
          }`}
        >
          <FileUp className="h-5 w-5 text-nexus-muted mx-auto mb-1.5" strokeWidth={1.75} aria-hidden="true" />
          <p className="text-xs font-medium text-nexus-text">
            {uploading ? 'Validating & indexing chunks...' : 'Drag & drop a financial filing, CSV table, or supplier memo here'}
          </p>
          <p className="text-[11px] text-nexus-muted mt-0.5">
            Enforces extension allowlist, %PDF- magic signatures, UTF-8 JSON parsing, and path-traversal sanitization.
          </p>
        </div>

        {docs.length === 0 ? (
          <EmptyState
            title="No Uploaded User Documents"
            description="Default synthetic datasets are indexed in the retriever. Upload PDF, CSV, JSON, or TXT files to add custom evidence."
          />
        ) : (
          <ResponsiveTable caption="Uploaded RAG Document Registry">
            <thead className="bg-nexus-elevated text-nexus-muted border-b border-nexus-border">
              <tr>
                <th className="py-2.5 px-3 font-semibold">Filename</th>
                <th className="py-2.5 px-3 font-semibold">Type</th>
                <th className="py-2.5 px-3 font-semibold">Class</th>
                <th className="py-2.5 px-3 font-semibold">Chunks</th>
                <th className="py-2.5 px-3 font-semibold">Status</th>
                <th className="py-2.5 px-3 font-semibold">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-nexus-border">
              {docs.map((d) => (
                <tr key={d.doc_id} className="hover:bg-nexus-hover transition-colors">
                  <td className="py-2.5 px-3 font-medium text-nexus-text">{d.filename}</td>
                  <td className="py-2.5 px-3 font-mono text-nexus-muted">{d.file_type}</td>
                  <td className="py-2.5 px-3 text-nexus-muted">{d.document_class}</td>
                  <td className="py-2.5 px-3 font-mono text-nexus-text tabular-nums">{d.total_chunks}</td>
                  <td className="py-2.5 px-3">
                    <StatusBadge status={d.status} />
                  </td>
                  <td className="py-2.5 px-3">
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(d)}
                      className="text-[var(--status-critical)] hover:underline inline-flex items-center gap-1 text-xs font-medium"
                      aria-label={`Delete ${d.filename}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </ResponsiveTable>
        )}
      </Card>

      {/* Hybrid Search */}
      <Card title="Hybrid Evidence Retrieval Search" subtitle="Dense vector cosine similarity + BM25 keyword fusion">
        <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-2 mb-4">
          <Input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="Search evidence corpus"
            className="flex-1"
            placeholder="Search financial filings, supplier contracts, or inventory records..."
          />
          <Button type="submit">
            <Search className="h-3.5 w-3.5" /> Search
          </Button>
        </form>

        {searchResults.length > 0 && (
          <div className="divide-y divide-nexus-border border-t border-nexus-border">
            {searchResults.map((r) => (
              <div key={r.evidence_id} className="py-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[11px] mb-1">
                  <span className="text-nexus-text font-medium">
                    {r.doc_name} ({r.page_or_row})
                  </span>
                  <span className="text-nexus-muted tabular-nums">
                    {r.retrieval_type} &middot; Score: {r.score.toFixed(2)} ({r.confidence_tier})
                  </span>
                </div>
                <p className="text-nexus-muted leading-relaxed">{r.text}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* External Data Connectors */}
      <Card
        title="External Data Connectors"
        subtitle="Live endpoints vs. archival/demo fallbacks are surfaced explicitly without fabrication"
      >
        <div className="mb-4">
          <AlertBanner tone="warning" title="Connector Provenance:">
            Connectors running in offline or unauthenticated environments display <strong>ARCHIVAL / DEMO</strong> status
            using cached public samples rather than claiming live upstream fetches.
          </AlertBanner>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {connectors.map((c) => {
            const slug = CONNECTOR_SLUGS[c.source_name];
            return (
              <div
                key={c.source_name}
                className="p-4 rounded-md bg-nexus-elevated/50 border border-nexus-border space-y-2 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-nexus-text">{c.source_name}</span>
                  <StatusBadge status={c.is_demo_fallback ? 'ARCHIVAL / DEMO' : 'LIVE API'} />
                </div>
                <p className="text-nexus-muted leading-relaxed">{c.status_message}</p>
                <div className="flex items-center justify-between pt-2 border-t border-nexus-border">
                  <span className="font-mono text-nexus-muted tabular-nums">Records synced: {c.records_synced}</span>
                  {slug && (
                    <Button
                      variant="secondary"
                      size="sm"
                      loading={syncing === slug}
                      onClick={() => handleSync(c.source_name)}
                    >
                      {syncing !== slug && <RefreshCw className="h-3 w-3" />}
                      Sync
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Uploaded Document?"
        description={`Remove "${deleteTarget?.filename || ''}" from the RAG corpus and UUID storage? Requires ADMIN role privileges.`}
        confirmLabel="Delete Document"
        onCancel={() => setDeleteTarget(null)}
        onConfirm={confirmDelete}
      />

      <ConfirmDialog
        open={Boolean(deleteSourceTarget)}
        title="Delete Ingested Data Source?"
        description={`Remove "${deleteSourceTarget?.filename || ''}", its parsed records, vector chunks, and linked graph entities?`}
        confirmLabel="Delete Source"
        onCancel={() => setDeleteSourceTarget(null)}
        onConfirm={confirmDeleteSource}
      />

      {/* Records Drawer */}
      {drawerSource && (
        <div
          role="dialog"
          aria-label={`Records for ${drawerSource.filename}`}
          className="fixed inset-0 z-50 flex justify-end bg-black/40"
          onClick={() => setDrawerSource(null)}
        >
          <div
            className="w-full max-w-xl bg-nexus-surface border-l border-nexus-border h-full flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-5 py-3.5 border-b border-nexus-border flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[13px] font-semibold text-nexus-text truncate">{drawerSource.filename}</div>
                <div className="text-[11px] font-mono text-nexus-muted tabular-nums">
                  {drawerSource.file_type.toUpperCase()} &middot; {drawerSource.row_or_page_count} records
                </div>
              </div>
              <button
                type="button"
                onClick={() => setDrawerSource(null)}
                aria-label="Close records drawer"
                className="p-1 rounded hover:bg-nexus-elevated text-nexus-muted hover:text-nexus-text"
              >
                <X className="h-4 w-4" strokeWidth={1.75} />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-4 divide-y divide-nexus-border text-xs">
              {drawerLoading ? (
                <LoadingState message="Loading parsed records..." />
              ) : drawerRecords.length === 0 ? (
                <EmptyState title="No Records" description="No parsed rows found for this data source." />
              ) : (
                drawerRecords.map((rec) => (
                  <div key={rec.id} className="py-3 space-y-1">
                    <div className="font-mono text-[10px] text-nexus-muted">{rec.page_or_row}</div>
                    <p className="text-nexus-text leading-relaxed">{rec.text_chunk}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
