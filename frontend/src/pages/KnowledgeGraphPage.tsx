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
import { RefreshCw, Search, GitBranch, Eye } from 'lucide-react';
import { api } from '../services/api';
import { GraphEdge, GraphNode, GraphTopology, TraversalResult } from '../types';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  LoadingState,
  ProvenanceBadge,
  Select,
  Tabs,
  useToast,
} from '../components/common/UI';
import { useTheme } from '../context/ThemeContext';

const NODE_TYPE_COLORS: Record<string, string> = {
  Supplier: '#B45309',
  Component: '#2563EB',
  Material: '#52525B',
  InventoryItem: '#059669',
  Facility: '#3F3F46',
  Product: '#18181B',
  FinancialMetric: '#DC2626',
  Risk: '#B91C1C',
  Event: '#C2410C',
  Scenario: '#71717A',
  Document: '#71717A',
  Country: '#047857',
  Port: '#334155',
  Company: '#18181B',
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

interface KnowledgeGraphPageProps {
  refreshVersion?: number;
}

export const KnowledgeGraphPage: React.FC<KnowledgeGraphPageProps> = ({ refreshVersion = 0 }) => {
  const { theme, chartTheme } = useTheme();
  const { pushToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [topology, setTopology] = useState<GraphTopology | null>(null);
  const [search, setSearch] = useState('');
  const [nodeTypeFilter, setNodeTypeFilter] = useState('ALL');
  const [relTypeFilter, setRelTypeFilter] = useState('ALL');
  const [viewMode, setViewMode] = useState<'overview' | 'focus' | 'trace'>('overview');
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
  }, [refreshVersion]);

  const handleRebuild = async () => {
    setRebuilding(true);
    try {
      await api.rebuildGraph();
      await loadTopology();
      pushToast('Knowledge graph rebuilt from enterprise datasets and RAG evidence.', 'success');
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
      pushToast(`Traced ${res.total_paths} causal path(s) across ${res.reachable_nodes.length} nodes.`, 'info');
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

    // Compute neighbor set for Focus mode
    const focusIds = new Set<string>();
    if (viewMode === 'focus' && selectedNode) {
      focusIds.add(selectedNode.id);
      topology.edges.forEach((e) => {
        if (e.source_id === selectedNode.id) focusIds.add(e.target_id);
        if (e.target_id === selectedNode.id) focusIds.add(e.source_id);
      });
    }

    const filteredNodes = topology.nodes.filter((n) => {
      const matchesType = nodeTypeFilter === 'ALL' || n.node_type === nodeTypeFilter;
      const matchesSearch =
        !search.trim() ||
        n.name.toLowerCase().includes(search.toLowerCase()) ||
        n.id.toLowerCase().includes(search.toLowerCase());
      const matchesView =
        viewMode === 'overview'
          ? true
          : viewMode === 'focus'
          ? !selectedNode || focusIds.has(n.id)
          : highlightedNodeIds.size === 0 || highlightedNodeIds.has(n.id);
      return matchesType && matchesSearch && matchesView;
    });
    const visibleIds = new Set(filteredNodes.map((n) => n.id));

    const isDark = theme === 'dark';
    const colCounters: Record<number, number> = {};
    const rfNodes: Node[] = filteredNodes.map((n) => {
      const col = COLUMN_ORDER[n.node_type] ?? 3;
      const row = colCounters[col] ?? 0;
      colCounters[col] = row + 1;
      const isHighlighted = highlightedNodeIds.has(n.id) || selectedNode?.id === n.id;
      const categoryColor = NODE_TYPE_COLORS[n.node_type] || chartTheme.primary;
      return {
        id: n.id,
        position: { x: col * 245, y: row * 86 },
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        data: {
          label: (
            <div className="text-left">
              <div
                className="text-[9px] font-mono font-semibold uppercase tracking-wide"
                style={{ color: isHighlighted && isDark ? '#F4F4F5' : isDark ? '#A1A1AA' : categoryColor }}
              >
                {n.node_type}
              </div>
              <div
                className="text-[11px] font-medium truncate max-w-[165px]"
                style={{ color: isDark ? '#F4F4F5' : '#18181B' }}
              >
                {n.name}
              </div>
            </div>
          ),
        },
        style: {
          background: isHighlighted
            ? isDark
              ? '#27272A'
              : '#F4F4F5'
            : isDark
            ? '#111113'
            : '#FFFFFF',
          borderTop: isHighlighted
            ? `1.5px solid ${isDark ? '#F4F4F5' : '#18181B'}`
            : `1px solid ${isDark ? '#3F3F46' : '#E4E4E7'}`,
          borderRight: isHighlighted
            ? `1.5px solid ${isDark ? '#F4F4F5' : '#18181B'}`
            : `1px solid ${isDark ? '#3F3F46' : '#E4E4E7'}`,
          borderBottom: isHighlighted
            ? `1.5px solid ${isDark ? '#F4F4F5' : '#18181B'}`
            : `1px solid ${isDark ? '#3F3F46' : '#E4E4E7'}`,
          borderLeft: `3px solid ${categoryColor}`,
          borderRadius: '6px',
          padding: '7px 10px',
          width: 190,
          boxShadow: 'none',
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
      const showLabel = isHighlighted || filteredEdges.length <= 25;
      return {
        id: e.id,
        source: e.source_id,
        target: e.target_id,
        label: showLabel ? e.relationship_type : undefined,
        animated: isHighlighted,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isHighlighted ? chartTheme.primary : isUncertain ? chartTheme.warning : chartTheme.axisTick,
        },
        style: {
          stroke: isHighlighted
            ? chartTheme.primary
            : isUncertain
            ? chartTheme.warning
            : isDark
            ? '#475569'
            : '#94A3B8',
          strokeWidth: isHighlighted ? 2.4 : 1.3,
          strokeDasharray: isUncertain ? '5,4' : undefined,
        },
        labelStyle: { fill: isDark ? '#CBD5E1' : '#334155', fontSize: 9, fontWeight: 500 },
        labelBgStyle: { fill: isDark ? '#0B1220' : '#FFFFFF', fillOpacity: 0.9 },
      };
    });

    return { flowNodes: rfNodes, flowEdges: rfEdges, nodeTypes: nTypes, relTypes: rTypes };
  }, [topology, nodeTypeFilter, relTypeFilter, search, viewMode, selectedNode, highlightedNodeIds, highlightedEdgeIds, theme, chartTheme]);

  if (loading) return <LoadingState message="Loading enterprise knowledge graph..." />;
  if (error && !topology) return <ErrorBanner message={error} onRetry={loadTopology} />;
  if (!topology || topology.nodes.length === 0) {
    return (
      <EmptyState
        title="Knowledge Graph Empty"
        description="Rebuild the knowledge graph from synthetic datasets, RAG chunks, and connectors."
        action={<Button onClick={handleRebuild}>Build Knowledge Graph</Button>}
      />
    );
  }

  return (
    <div className="space-y-4 max-w-7xl mx-auto">
      {error && <ErrorBanner message={error} />}

      {/* Controls & View Modes */}
      <Card>
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="h-3.5 w-3.5 text-nexus-muted absolute left-2.5 top-2.5" aria-hidden="true" />
                <Input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search entity..."
                  aria-label="Search graph entities"
                  className="pl-8 py-1.5 w-44 sm:w-52"
                />
              </div>

              <Select
                value={nodeTypeFilter}
                onChange={(e) => setNodeTypeFilter(e.target.value)}
                aria-label="Filter by node type"
                className="w-40 py-1.5"
              >
                <option value="ALL">All Node Types ({topology.nodes.length})</option>
                {nodeTypes.map((nt) => (
                  <option key={nt} value={nt}>
                    {nt}
                  </option>
                ))}
              </Select>

              <Select
                value={relTypeFilter}
                onChange={(e) => setRelTypeFilter(e.target.value)}
                aria-label="Filter by relationship type"
                className="w-44 py-1.5"
              >
                <option value="ALL">All Relationships ({topology.edges.length})</option>
                {relTypes.map((rt) => (
                  <option key={rt} value={rt}>
                    {rt}
                  </option>
                ))}
              </Select>

              <Select
                value={traceDirection}
                onChange={(e) => setTraceDirection(e.target.value as 'downstream' | 'upstream' | 'both')}
                aria-label="Trace direction"
                className="w-40 py-1.5"
              >
                <option value="downstream">Downstream Impact</option>
                <option value="upstream">Upstream Dependencies</option>
                <option value="both">Bidirectional</option>
              </Select>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Tabs
                activeId={viewMode}
                onChange={(id) => setViewMode(id as typeof viewMode)}
                items={[
                  { id: 'overview', label: 'Overview' },
                  { id: 'focus', label: 'Focus' },
                  { id: 'trace', label: 'Trace' },
                ]}
              />
              {traceResult && (
                <Button variant="secondary" size="sm" onClick={() => setTraceResult(null)}>
                  Clear Trace
                </Button>
              )}
              <Button size="sm" loading={rebuilding} onClick={handleRebuild}>
                {!rebuilding && <RefreshCw className="h-3.5 w-3.5" />}
                Rebuild Graph
              </Button>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-nexus-border text-[11px] text-nexus-muted">
            <div className="flex flex-wrap items-center gap-4">
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block w-5 h-0.5 bg-nexus-muted" />
                Solid edge: Source-Supported / Calculated
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block w-5 border-t-2 border-dashed border-[var(--status-warning)]" />
                Dashed amber: Assumed / Inferred (requires validation)
              </span>
            </div>
            <span className="flex flex-wrap items-center gap-2 font-mono text-nexus-muted tabular-nums">
              <span className="px-1.5 py-0.5 rounded bg-nexus-elevated border border-nexus-border text-[10px]">
                Seed: {topology.nodes.filter((n) => !n.attributes?.uploaded).length} &middot; Live Uploaded:{' '}
                {topology.nodes.filter((n) => Boolean(n.attributes?.uploaded)).length}
              </span>
              <span>
                Showing {flowNodes.length}/{topology.statistics.total_nodes} nodes &middot; {flowEdges.length}/
                {topology.statistics.total_edges} edges
              </span>
            </span>
          </div>
        </div>
      </Card>

      {/* Canvas + Inspector */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div
          style={{ backgroundColor: chartTheme.graphBg }}
          className="xl:col-span-2 h-[540px] rounded-lg border border-nexus-border overflow-hidden relative"
        >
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
            <Background color={chartTheme.graphDot} gap={20} />
            <Controls />
            <MiniMap
              nodeColor="#71717A"
              maskColor={theme === 'dark' ? 'rgba(10,10,11,0.72)' : 'rgba(250,250,250,0.72)'}
            />
          </ReactFlow>
        </div>

        <Card
          title={selectedNode ? selectedNode.name : selectedEdge ? selectedEdge.relationship_type : 'Entity Inspector'}
          subtitle={
            selectedNode
              ? `${selectedNode.node_type} • ${selectedNode.canonical_id}`
              : selectedEdge
              ? `${selectedEdge.source_id} → ${selectedEdge.target_id}`
              : 'Click any node or edge to inspect provenance & trace'
          }
          action={
            selectedNode && viewMode !== 'focus' ? (
              <Button variant="ghost" size="sm" onClick={() => setViewMode('focus')}>
                <Eye className="h-3.5 w-3.5" /> Focus
              </Button>
            ) : undefined
          }
        >
          {selectedNode ? (
            <div className="space-y-4 text-xs">
              <Button className="w-full" onClick={() => handleTrace(selectedNode.id)}>
                <GitBranch className="h-3.5 w-3.5" />
                Trace {traceDirection} paths
              </Button>

              {traceResult && (
                <div className="p-3 rounded-md bg-nexus-elevated border border-nexus-border text-nexus-text leading-relaxed">
                  <strong>{traceResult.message}</strong> ({traceResult.reachable_nodes.length} reachable nodes)
                </div>
              )}

              <div>
                <div className="text-nexus-muted font-medium mb-1.5">Entity Attributes</div>
                <pre className="p-3 rounded-md bg-nexus-elevated border border-nexus-border text-[11px] font-mono text-nexus-text overflow-x-auto max-h-60">
                  {JSON.stringify(selectedNode.attributes, null, 2)}
                </pre>
              </div>
            </div>
          ) : selectedEdge ? (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-nexus-muted">Provenance</span>
                <ProvenanceBadge type={selectedEdge.provenance.provenance_type} />
              </div>
              <div className="flex items-center justify-between">
                <span className="text-nexus-muted">Confidence</span>
                <span className="font-mono font-semibold text-nexus-text tabular-nums">
                  {Math.round(selectedEdge.confidence_score * 100)}%
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-nexus-muted">Extraction Method</span>
                <span className="font-mono text-nexus-text">{selectedEdge.provenance.extraction_method}</span>
              </div>
              {selectedEdge.provenance.supporting_text && (
                <div className="p-3 rounded-lg bg-nexus-elevated border border-nexus-border text-nexus-text leading-relaxed">
                  {selectedEdge.provenance.supporting_text}
                </div>
              )}
              <div className="text-[11px] text-nexus-muted font-mono break-all">
                Evidence IDs: {selectedEdge.evidence_ids.join(', ') || 'None recorded'}
              </div>
            </div>
          ) : (
            <EmptyState
              title="No Entity Selected"
              description="Select any node to trace downstream/upstream paths, or click any edge to inspect source provenance."
            />
          )}
        </Card>
      </div>
    </div>
  );
};
