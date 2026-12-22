import React, { useEffect, useState } from 'react';
import { Upload, Trash2, Search, RefreshCw, FileUp } from 'lucide-react';
import { api } from '../services/api';
import { ConnectorStatus, DocumentMetadata, EvidenceSearchResult } from '../types';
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
  StatusBadge,
  useToast,
} from '../components/common/UI';

const CONNECTOR_SLUGS: Record<string, string> = {
  'SEC EDGAR': 'sec-edgar',
  'UN Comtrade': 'un-comtrade',
  'Open Supply Hub': 'open-supply-hub',
  'World Bank Open Data': 'world-bank',
};

export const DataSourcesPage: React.FC = () => {
  const { pushToast } = useToast();
  const [docs, setDocs] = useState<DocumentMetadata[]>([]);
  const [connectors, setConnectors] = useState<ConnectorStatus[]>([]);
  const [searchQuery, setSearchQuery] = useState('Pacific Silicon single source');
  const [searchResults, setSearchResults] = useState<EvidenceSearchResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [syncing, setSyncing] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<DocumentMetadata | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [docList, connList] = await Promise.all([api.fetchDocuments(), api.fetchConnectorsStatus()]);
      setDocs(docList);
      setConnectors(connList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data sources.');
    } finally {
      setLoading(false);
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
    </div>
  );
};
