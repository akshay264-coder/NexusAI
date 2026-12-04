import React, { useEffect, useState } from 'react';
import { Upload, Trash2, Search, RefreshCw } from 'lucide-react';
import { api } from '../services/api';
import { ConnectorStatus, DocumentMetadata, EvidenceSearchResult } from '../types';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/common/UI';

const CONNECTOR_SLUGS: Record<string, string> = {
  'SEC EDGAR': 'sec-edgar',
  'UN Comtrade': 'un-comtrade',
  'Open Supply Hub': 'open-supply-hub',
  'World Bank Open Data': 'world-bank',
};

export const DataSourcesPage: React.FC = () => {
  const [docs, setDocs] = useState<DocumentMetadata[]>([]);
  const [connectors, setConnectors] = useState<ConnectorStatus[]>([]);
  const [searchQuery, setSearchQuery] = useState('Pacific Silicon single source');
  const [searchResults, setSearchResults] = useState<EvidenceSearchResult[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [syncing, setSyncing] = useState<string | null>(null);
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

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadDocument(file);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Document upload failed.');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const handleDelete = async (docId: string) => {
    try {
      await api.deleteDocument(docId);
      setDocs((prev) => prev.filter((d) => d.doc_id !== docId));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete document.');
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

      {/* Document Upload & Registry */}
      <Card
        title="Document Intelligence & RAG Corpus"
        subtitle="Upload PDF, CSV, JSON, or TXT files for hybrid semantic + BM25 indexing"
        action={
          <label className="cursor-pointer px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium inline-flex items-center gap-1.5">
            <Upload className="h-3.5 w-3.5" />
            {uploading ? 'Uploading...' : 'Upload Document'}
            <input type="file" accept=".pdf,.csv,.json,.txt,.md" onChange={handleUpload} className="hidden" />
          </label>
        }
      >
        {docs.length === 0 ? (
          <EmptyState
            title="No Uploaded User Documents"
            description="Default synthetic datasets are indexed in the retriever. Upload PDF, CSV, JSON, or TXT files to add custom evidence."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-400 border-b border-[#1F2937]">
                <tr>
                  <th className="py-2 pr-3 font-medium">Filename</th>
                  <th className="py-2 pr-3 font-medium">Type</th>
                  <th className="py-2 pr-3 font-medium">Class</th>
                  <th className="py-2 pr-3 font-medium">Chunks</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937]">
                {docs.map((d) => (
                  <tr key={d.doc_id}>
                    <td className="py-2.5 pr-3 font-medium text-white">{d.filename}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{d.file_type}</td>
                    <td className="py-2.5 pr-3 text-slate-300">{d.document_class}</td>
                    <td className="py-2.5 pr-3 font-mono text-slate-300">{d.total_chunks}</td>
                    <td className="py-2.5 pr-3">
                      <StatusBadge status={d.status} />
                    </td>
                    <td className="py-2.5">
                      <button
                        type="button"
                        onClick={() => handleDelete(d.doc_id)}
                        className="text-rose-400 hover:text-rose-300 inline-flex items-center gap-1"
                        aria-label={`Delete ${d.filename}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" /> Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Hybrid Search */}
      <Card title="Hybrid Evidence Retrieval Search" subtitle="Dense vector cosine similarity + BM25 keyword fusion">
        <form onSubmit={handleSearch} className="flex gap-2 mb-4">
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="Search evidence corpus"
            className="flex-1 rounded-lg bg-[#0B0F17] border border-[#1F2937] px-3 py-2 text-xs text-white"
            placeholder="Search financial filings, supplier contracts, or inventory records..."
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium inline-flex items-center gap-1.5"
          >
            <Search className="h-3.5 w-3.5" /> Search
          </button>
        </form>

        {searchResults.length > 0 && (
          <div className="space-y-2">
            {searchResults.map((r) => (
              <div key={r.evidence_id} className="p-3 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs">
                <div className="flex items-center justify-between text-sky-400 font-mono mb-1">
                  <span>
                    {r.doc_name} ({r.page_or_row})
                  </span>
                  <span>
                    {r.retrieval_type} &bull; Score: {r.score.toFixed(2)} ({r.confidence_tier})
                  </span>
                </div>
                <p className="text-slate-300">{r.text}</p>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* External Data Connectors */}
      <Card title="External Data Connectors" subtitle="Archival/Demo status is explicitly distinguished from live API connections">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {connectors.map((c) => {
            const slug = CONNECTOR_SLUGS[c.source_name];
            return (
              <div key={c.source_name} className="p-4 rounded-lg bg-[#0B0F17] border border-[#1F2937] space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{c.source_name}</span>
                  <StatusBadge status={c.is_demo_fallback ? 'ARCHIVAL / DEMO' : 'LIVE API'} />
                </div>
                <p className="text-slate-400">{c.status_message}</p>
                <div className="flex items-center justify-between pt-2">
                  <span className="font-mono text-slate-500">Records synced: {c.records_synced}</span>
                  {slug && (
                    <button
                      type="button"
                      onClick={() => handleSync(c.source_name)}
                      disabled={syncing === slug}
                      className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 inline-flex items-center gap-1"
                    >
                      <RefreshCw className={`h-3 w-3 ${syncing === slug ? 'animate-spin' : ''}`} />
                      Sync
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
};
