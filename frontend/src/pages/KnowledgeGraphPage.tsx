import React, { useEffect, useMemo, useState } from 'react';
import ReactFlow, {
  Background,
  Controls,
  Edge,
  MarkerType,
  MiniMap,
  Node,
  Position,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { RefreshCw, Search, GitBranch } from 'lucide-react';
import { api } from '../services/api';
import { GraphEdge, GraphNode, GraphTopology, TraversalResult } from '../types';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  ProvenanceBadge,
} from '../components/common/UI';

const NODE_TYPE_COLORS: Record<string, string> = {
  Supplier: '#F59E0B',
  Component: '#38BDF8',
  Material: '#06B6D4',
  InventoryItem: '#10B981',
  Facility: '#A855F7',
  Product: '#3B82F6',
  FinancialMetric: '#F43F5E',
  Risk: '#EF4444',
  Event: '#FB923C',
  Scenario: '#C084FC',
  Document: '#64748B',
  Country: '#14B8A6',
  Port: '#0EA5E9',
  Company: '#FFFFFF',
};

const COLUMN_ORDER: Record<string, number> = {
  Document: 0,
  Country: 0,
  Facility: 0,
  Scenario: 0,
  Company: 1,
  Supplier: 1,
  Component: 2,
  Material: 2,
  InventoryItem: 3,
  Product: 4,
  FinancialMetric: 5,
  Risk: 5,
};

export const KnowledgeGraphPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [topology, setTopology] = useState<GraphTopology | null>(null);
  const [search, setSearch] = useState('');
  const [nodeTypeFilter, setNodeTypeFilter] = useState('ALL');
  const [relTypeFilter, setRelTypeFilter] = useState('ALL');
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);
  const [traceDirection, setTraceDirection] = useState<'downstream' | 'upstream' | 'both'>('downstream');
  const [traceResult, setTraceResult] = useState<TraversalResult | null>(null);
  const [rebuilding, setRebuilding] = useState(false);

  const loadTopology = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.fetchGraphTopology(200, 500);
      setTopology(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load knowledge graph topology.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTopology();
  }, []);

  const handleRebuild = async () => {
    setRebuilding(true);
    try {
      await api.rebuildGraph();
      await loadTopology();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to rebuild graph.');
    } finally {
      setRebuilding(false);
    }
  };

  const handleTrace = async (entityId: string) => {
    try {
      const res = await api.traceGraphEntity(entityId, traceDirection, 6);
      setTraceResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to trace entity.');
    }
  };

  const highlightedNodeIds = useMemo(() => {
    const ids = new Set<string>();
    if (traceResult) {
      ids.add(traceResult.resolved_canonical_id || traceResult.start_entity_id);
      traceResult.reachable_nodes.forEach((n) => ids.add(n.id));
    }
    return ids;
  }, [traceResult]);

  const highlightedEdgeIds = useMemo(() => {
    const ids = new Set<string>();
    if (traceResult) {
      traceResult.paths.forEach((p) => p.ordered_edges.forEach((e) => ids.add(e.id)));
    }
    return ids;
  }, [traceResult]);

  const { flowNodes, flowEdges, nodeTypes, relTypes } = useMemo(() => {
    if (!topology) {
      return { flowNodes: [], flowEdges: [], nodeTypes: [] as string[], relTypes: [] as string[] };
    }
    const nTypes = Array.from(new Set(topology.nodes.map((n) => n.node_type))).sort();
    const rTypes = Array.from(new Set(topology.edges.map((e) => e.relationship_type))).sort();

    const filteredNodes = topology.nodes.filter((n) => {
      const matchesType = nodeTypeFilter === 'ALL' || n.node_type === nodeTypeFilter;
      const matchesSearch =
        !search.trim() ||
        n.name.toLowerCase().includes(search.toLowerCase()) ||
        n.id.toLowerCase().includes(search.toLowerCase());
      return matchesType && matchesSearch;
    });
    const visibleIds = new Set(filteredNodes.map((n) => n.id));

    const colCounters: Record<number, number> = {};
    const rfNodes: Node[] = filteredNodes.map((n) => {
      const col = COLUMN_ORDER[n.node_type] ?? 3;
      const row = colCounters[col] ?? 0;
      colCounters[col] = row + 1;
      const isHighlighted = highlightedNodeIds.has(n.id);
      const borderColor = NODE_TYPE_COLORS[n.node_type] || '#38BDF8';
      return {
        id: n.id,
        position: { x: col * 250, y: row * 92 },
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        data: {
          label: (
            <div className="text-left">
              <div className="text-[9px] font-mono uppercase opacity-75" style={{ color: borderColor }}>
                {n.node_type}
              </div>
              <div className="text-[11px] font-semibold text-white truncate max-w-[165px]">{n.name}</div>
            </div>
          ),
        },
        style: {
          background: isHighlighted ? '#1E3A8A' : '#111827',
          border: isHighlighted ? '2px solid #38BDF8' : `1px solid ${borderColor}`,
          borderRadius: '8px',
          padding: '6px 10px',
          width: 190,
          color: '#F8FAFC',
        },
      };
    });

    const filteredEdges = topology.edges.filter(
      (e) =>
        visibleIds.has(e.source_id) &&
        visibleIds.has(e.target_id) &&
        (relTypeFilter === 'ALL' || e.relationship_type === relTypeFilter)
    );

    const rfEdges: Edge[] = filteredEdges.map((e) => {
      const isHighlighted = highlightedEdgeIds.has(e.id);
      const isUncertain =
        e.provenance.provenance_type === 'INFERRED' || e.provenance.provenance_type === 'ASSUMED';
      return {
        id: e.id,
        source: e.source_id,
        target: e.target_id,
        label: e.relationship_type,
        animated: isHighlighted,
        markerEnd: { type: MarkerType.ArrowClosed, color: isHighlighted ? '#38BDF8' : '#64748B' },
        style: {
          stroke: isHighlighted ? '#38BDF8' : isUncertain ? '#F59E0B' : '#475569',
          strokeWidth: isHighlighted ? 2.5 : 1.2,
          strokeDasharray: isUncertain ? '5,4' : undefined,
        },
        labelStyle: { fill: '#94A3B8', fontSize: 9 },
        labelBgStyle: { fill: '#0B0F17', fillOpacity: 0.85 },
      };
    });

    return { flowNodes: rfNodes, flowEdges: rfEdges, nodeTypes: nTypes, relTypes: rTypes };
  }, [topology, nodeTypeFilter, relTypeFilter, search, highlightedNodeIds, highlightedEdgeIds]);

  if (loading) return <LoadingState message="Loading enterprise knowledge graph..." />;
  if (error && !topology) return <ErrorBanner message={error} onRetry={loadTopology} />;
  if (!topology || topology.nodes.length === 0) {
    return (
      <EmptyState
        title="Knowledge Graph Empty"
        description="Rebuild the knowledge graph from synthetic datasets, RAG chunks, and connectors."
        action={
          <button
            type="button"
            onClick={handleRebuild}
            className="px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-medium"
          >
            Build Knowledge Graph
          </button>
        }
      />
    );
  }

  return (
    <div className="space-y-4 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Controls Bar */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-slate-400 absolute left-2.5 top-2.5" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search entity..."
                aria-label="Search graph entities"
                className="pl-8 pr-3 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-white"
              />
            </div>

            <select
              value={nodeTypeFilter}
              onChange={(e) => setNodeTypeFilter(e.target.value)}
              aria-label="Filter by node type"
              className="px-2.5 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-slate-200"
            >
              <option value="ALL">All Node Types ({topology.nodes.length})</option>
              {nodeTypes.map((nt) => (
                <option key={nt} value={nt}>
                  {nt}
                </option>
              ))}
            </select>

            <select
              value={relTypeFilter}
              onChange={(e) => setRelTypeFilter(e.target.value)}
              aria-label="Filter by relationship type"
              className="px-2.5 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-slate-200"
            >
              <option value="ALL">All Relationships ({topology.edges.length})</option>
              {relTypes.map((rt) => (
                <option key={rt} value={rt}>
                  {rt}
                </option>
              ))}
            </select>

            <select
              value={traceDirection}
              onChange={(e) => setTraceDirection(e.target.value as 'downstream' | 'upstream' | 'both')}
              aria-label="Trace direction"
              className="px-2.5 py-1.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-xs text-slate-200"
            >
              <option value="downstream">Downstream Impact</option>
              <option value="upstream">Upstream Dependencies</option>
              <option value="both">Bidirectional</option>
            </select>
          </div>

          <div className="flex items-center gap-2">
            {traceResult && (
              <button
                type="button"
                onClick={() => setTraceResult(null)}
                className="px-2.5 py-1.5 rounded-lg bg-slate-800 text-xs text-slate-300"
              >
                Clear Trace
              </button>
            )}
            <button
              type="button"
              onClick={handleRebuild}
              disabled={rebuilding}
              className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-medium inline-flex items-center gap-1.5"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${rebuilding ? 'animate-spin' : ''}`} />
              Rebuild Graph
            </button>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-3 text-[11px] text-slate-400">
          <span>Solid edges: Source-Supported / Calculated</span>
          <span>Dashed amber edges: Assumed / Inferred (requires validation)</span>
          <span className="font-mono text-sky-400">
            {topology.statistics.total_nodes} nodes &bull; {topology.statistics.total_edges} edges
          </span>
        </div>
      </Card>

      {/* Canvas + Inspector */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 h-[540px] rounded-xl bg-[#0B0F17] border border-[#1F2937] overflow-hidden">
          <ReactFlow
            nodes={flowNodes}
            edges={flowEdges}
            fitView
            onNodeClick={(_, node) => {
              const found = topology.nodes.find((n) => n.id === node.id) || null;
              setSelectedNode(found);
              setSelectedEdge(null);
            }}
            onEdgeClick={(_, edge) => {
              const found = topology.edges.find((e) => e.id === edge.id) || null;
              setSelectedEdge(found);
              setSelectedNode(null);
            }}
          >
            <Background color="#1F2937" gap={20} />
            <Controls />
            <MiniMap nodeColor="#38BDF8" maskColor="rgba(11,15,23,0.75)" />
          </ReactFlow>
        </div>

        <Card
          title={selectedNode ? selectedNode.name : selectedEdge ? selectedEdge.relationship_type : 'Inspector'}
          subtitle={
            selectedNode
              ? `${selectedNode.node_type} • ${selectedNode.canonical_id}`
              : selectedEdge
              ? `${selectedEdge.source_id} → ${selectedEdge.target_id}`
              : 'Click a node or edge to inspect provenance'
          }
        >
          {selectedNode ? (
            <div className="space-y-4 text-xs">
              <button
                type="button"
                onClick={() => handleTrace(selectedNode.id)}
                className="w-full px-3 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-medium inline-flex items-center justify-center gap-1.5"
              >
                <GitBranch className="h-3.5 w-3.5" />
                Trace {traceDirection} paths
              </button>

              {traceResult && (
                <div className="p-2.5 rounded-lg bg-blue-950/30 border border-blue-500/30 text-sky-200">
                  {traceResult.message} ({traceResult.reachable_nodes.length} reachable nodes)
                </div>
              )}

              <div>
                <div className="text-slate-400 font-medium mb-1">Attributes</div>
                <pre className="p-2.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-[11px] text-slate-300 overflow-x-auto max-h-56">
                  {JSON.stringify(selectedNode.attributes, null, 2)}
                </pre>
              </div>
            </div>
          ) : selectedEdge ? (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-slate-400">Provenance</span>
                <ProvenanceBadge type={selectedEdge.provenance.provenance_type} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-400">Confidence</span>
                <span className="font-mono text-white">{Math.round(selectedEdge.confidence_score * 100)}%</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-400">Method</span>
                <span className="font-mono text-slate-200">{selectedEdge.provenance.extraction_method}</span>
              </div>
              {selectedEdge.provenance.supporting_text && (
                <div className="p-2.5 rounded-lg bg-[#0B0F17] border border-[#1F2937] text-slate-300">
                  {selectedEdge.provenance.supporting_text}
                </div>
              )}
              <div className="text-[11px] text-slate-500 font-mono">
                Evidence IDs: {selectedEdge.evidence_ids.join(', ') || 'None recorded'}
              </div>
            </div>
          ) : (
            <EmptyState
              title="No Selection"
              description="Select any node to trace impact paths, or click any edge to inspect source provenance."
            />
          )}
        </Card>
      </div>
    </div>
  );
};
