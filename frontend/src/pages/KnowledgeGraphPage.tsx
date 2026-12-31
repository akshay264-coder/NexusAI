import React, { useEffect, useMemo, useRef, useState } from 'react';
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
import { RefreshCw, Search, GitBranch, Eye, RotateCcw, Crosshair } from 'lucide-react';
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
  formatCurrency,
  useToast,
} from '../components/common/UI';
import { useTheme } from '../context/ThemeContext';

const NODE_TYPE_COLORS: Record<string, string> = {
  Supplier: '#92400E',
  Component: '#1D4ED8',
  Material: '#475569',
  InventoryItem: '#047857',
  Facility: '#334155',
  Product: '#0F172A',
  FinancialMetric: '#B91C1C',
  Risk: '#991B1B',
  Event: '#9A3412',
  Scenario: '#526071',
  Document: '#526071',
  Country: '#047857',
  Port: '#334155',
  Company: '#0F172A',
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

const RISK_TIER_RANK: Record<string, number> = {
  CRITICAL: 4,
  HIGH: 3,
  MEDIUM: 2,
  MODERATE: 2,
  LOW: 1,
};

function pickHighestRiskNode(nodes: GraphNode[]): GraphNode | null {
  if (nodes.length === 0) return null;
  const suppliers = nodes.filter((n) => n.node_type === 'Supplier');
  const pool = suppliers.length > 0 ? suppliers : nodes;
  return [...pool].sort((a, b) => {
    const aa = a.attributes || {};
    const ab = b.attributes || {};
    const critDiff = Number(ab.criticality_score ?? -1) - Number(aa.criticality_score ?? -1);
    if (critDiff !== 0) return critDiff;
    const riskA = RISK_TIER_RANK[String(aa.risk_level ?? aa.criticality_tier ?? '').toUpperCase()] ?? 0;
    const riskB = RISK_TIER_RANK[String(ab.risk_level ?? ab.criticality_tier ?? '').toUpperCase()] ?? 0;
    if (riskB !== riskA) return riskB - riskA;
    const spendA = Number(aa.annual_spend_usd ?? aa.spend_share_pct ?? -1);
    const spendB = Number(ab.annual_spend_usd ?? ab.spend_share_pct ?? -1);
    return spendB - spendA;
  })[0];
}

const LABEL_ACRONYMS: Record<string, string> = {
  id: 'ID',
  ids: 'IDs',
  usd: '(USD)',
  pct: '(%)',
  hhi: 'HHI',
  sku: 'SKU',
  dos: 'Days of Supply',
  url: 'URL',
};

function formatAttributeLabel(key: string): string {
  return key
    .split('_')
    .filter(Boolean)
    .map((word) => {
      const lower = word.toLowerCase();
      if (LABEL_ACRONYMS[lower]) return LABEL_ACRONYMS[lower];
      return word.charAt(0).toUpperCase() + word.slice(1);
    })
    .join(' ');
}

function formatAttributeValue(key: string, value: unknown): string {
  if (value === null || value === undefined || value === '') return 'Not provided';
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (typeof value === 'number') {
    if (Number.isNaN(value)) return 'Not provided';
    const lk = key.toLowerCase();
    if (lk.endsWith('_usd')) return formatCurrency(value, true);
    if (lk.endsWith('_pct')) return `${value.toFixed(1)}%`;
    if (lk.endsWith('_days')) return `${value}d`;
    return value.toLocaleString();
  }
  if (Array.isArray(value)) {
    if (value.length === 0) return 'None';
    if (value.every((v) => typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean')) {
      return value.join(', ');
    }
    return `${value.length} items`;
  }
  if (typeof value === 'object') {
    const entries = Object.entries(value as Record<string, unknown>);
    if (entries.length === 0) return 'None';
    return entries.map(([k, v]) => `${formatAttributeLabel(k)}: ${formatAttributeValue(k, v)}`).join('; ');
  }
  return String(value);
}

const EXCLUDED_BLAST_RELS = new Set(['LOCATED_IN', 'USES_COMPONENT', 'MENTIONS']);

interface KnowledgeGraphPageProps {
  refreshVersion?: number;
  focusEntityId?: string | null;
  onFocusEntityConsumed?: () => void;
  onInvestigateEntity?: (entity: { id: string; name: string; nodeType: string }) => void;
  onInspectGraph?: () => void;
}

export const KnowledgeGraphPage: React.FC<KnowledgeGraphPageProps> = ({
  refreshVersion = 0,
  focusEntityId = null,
  onFocusEntityConsumed,
  onInvestigateEntity,
  onInspectGraph,
}) => {
  const { theme, chartTheme } = useTheme();
  const { pushToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [topology, setTopology] = useState<GraphTopology | null>(null);
  const [search, setSearch] = useState('');
  const [nodeTypeFilter, setNodeTypeFilter] = useState('ALL');
  const [relTypeFilter, setRelTypeFilter] = useState('ALL');
  const [viewMode, setViewMode] = useState<'overview' | 'focus' | 'trace'>('overview');
  const [showAllNodes, setShowAllNodes] = useState(false);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);
  const [traceDirection, setTraceDirection] = useState<'downstream' | 'upstream' | 'both'>('downstream');
  const [traceResult, setTraceResult] = useState<TraversalResult | null>(null);
  const [rebuilding, setRebuilding] = useState(false);
  const hasAutoSelectedRef = useRef(false);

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

  // Open on the ?entity= deep link if provided, or otherwise the highest-risk supplier path.
  useEffect(() => {
    if (!topology || topology.nodes.length === 0) return;
    if (focusEntityId) {
      const target =
        topology.nodes.find((n) => n.id === focusEntityId || n.canonical_id === focusEntityId) || null;
      if (target) {
        setSelectedNode(target);
        setSelectedEdge(null);
        setShowAllNodes(false);
        setViewMode('overview');
        hasAutoSelectedRef.current = true;
      }
      onFocusEntityConsumed?.();
      return;
    }
    if (!hasAutoSelectedRef.current) {
      const highest = pickHighestRiskNode(topology.nodes);
      if (highest) {
        setSelectedNode(highest);
        setSelectedEdge(null);
        setShowAllNodes(false);
        setViewMode('overview');
      }
      hasAutoSelectedRef.current = true;
    }
  }, [topology, focusEntityId, onFocusEntityConsumed]);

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
      onInspectGraph?.();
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

  // Client-side 2-hop downstream blast-radius BFS from selectedNode
  // Excludes structural/geographic metadata edges (e.g. LOCATED_IN) so countries aren't counted as impacted downstream entities
  const blastRadius = useMemo(() => {
    const hopByNode = new Map<string, number>();
    const edgeSet = new Set<string>();
    if (!topology || !selectedNode) {
      return { hopByNode, edgeSet, hop1Count: 0, hop2Count: 0, totalImpacted: 0 };
    }
    hopByNode.set(selectedNode.id, 0);
    const queue: Array<{ id: string; depth: number }> = [{ id: selectedNode.id, depth: 0 }];
    while (queue.length > 0) {
      const curr = queue.shift()!;
      if (curr.depth >= 2) continue;
      for (const e of topology.edges) {
        if (e.source_id === curr.id && !EXCLUDED_BLAST_RELS.has(e.relationship_type)) {
          edgeSet.add(e.id);
          const nextDepth = curr.depth + 1;
          const prev = hopByNode.get(e.target_id);
          if (prev === undefined || nextDepth < prev) {
            hopByNode.set(e.target_id, nextDepth);
            queue.push({ id: e.target_id, depth: nextDepth });
          }
        }
      }
    }
    let hop1Count = 0;
    let hop2Count = 0;
    hopByNode.forEach((depth) => {
      if (depth === 1) hop1Count += 1;
      else if (depth === 2) hop2Count += 1;
    });
    return { hopByNode, edgeSet, hop1Count, hop2Count, totalImpacted: hop1Count + hop2Count };
  }, [topology, selectedNode]);

  const handleResetFocus = () => {
    setSelectedNode(null);
    setSelectedEdge(null);
    setTraceResult(null);
    setShowAllNodes(true);
    if (viewMode === 'focus') setViewMode('overview');
  };

  const deriveRiskLevel = (node: GraphNode): string => {
    const attrs = node.attributes || {};
    const raw =
      attrs.risk_level ??
      attrs.criticality_tier ??
      (attrs.single_source === true ? 'HIGH' : null);
    if (raw) return String(raw).toUpperCase();
    return 'Not rated';
  };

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
      const matchesRiskPath =
        showAllNodes || !selectedNode || search.trim().length > 0 || nodeTypeFilter !== 'ALL'
          ? true
          : blastRadius.hopByNode.has(n.id);
      const matchesView =
        viewMode === 'overview'
          ? matchesRiskPath
          : viewMode === 'focus'
          ? !selectedNode || focusIds.has(n.id)
          : highlightedNodeIds.size === 0 || highlightedNodeIds.has(n.id);
      return matchesType && matchesSearch && matchesView;
    });
    const visibleIds = new Set(filteredNodes.map((n) => n.id));

    const isDark = theme === 'dark';
    const hasBlastSelection = Boolean(selectedNode);
    const colCounters: Record<number, number> = {};
    const rfNodes: Node[] = filteredNodes.map((n) => {
      const col = COLUMN_ORDER[n.node_type] ?? 3;
      const row = colCounters[col] ?? 0;
      colCounters[col] = row + 1;
      const hopDepth = blastRadius.hopByNode.get(n.id);
      const isTraceHit = highlightedNodeIds.has(n.id);
      const isOrigin = hopDepth === 0;
      const isHop1 = hopDepth === 1;
      const isHop2 = hopDepth === 2;
      const isActive = isOrigin || isHop1 || isHop2 || isTraceHit;
      const shouldDim = hasBlastSelection && !isActive;
      const categoryColor = NODE_TYPE_COLORS[n.node_type] || chartTheme.primary;
      const borderColor = isOrigin
        ? '#E11D48'
        : isHop1
        ? '#D97706'
        : isHop2
        ? '#F43F5E'
        : isTraceHit
        ? chartTheme.primary
        : isDark
        ? '#3F3F46'
        : '#E4E4E7';
      const bgColor = isOrigin
        ? isDark
          ? 'rgba(225, 29, 72, 0.22)'
          : '#FFF1F2'
        : isHop1
        ? isDark
          ? 'rgba(217, 119, 6, 0.20)'
          : '#FFFBEB'
        : isHop2
        ? isDark
          ? 'rgba(244, 63, 94, 0.16)'
          : '#FFF1F2'
        : isDark
        ? '#111113'
        : '#FFFFFF';
      return {
        id: n.id,
        position: { x: col * 245, y: row * 86 },
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        data: {
          label: (
            <div className="text-left">
              <div
                className="flex items-center justify-between gap-1 text-[9px] font-mono font-semibold uppercase tracking-wide"
                style={{ color: isOrigin ? '#E11D48' : isHop1 ? '#D97706' : isHop2 ? '#F43F5E' : isDark ? '#A1A1AA' : categoryColor }}
              >
                <span>{n.node_type}</span>
                {isOrigin && <span>ORIGIN</span>}
                {isHop1 && <span>+1 HOP</span>}
                {isHop2 && <span>+2 HOP</span>}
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
          background: bgColor,
          borderTop: isActive ? `1.5px solid ${borderColor}` : `1px solid ${borderColor}`,
          borderRight: isActive ? `1.5px solid ${borderColor}` : `1px solid ${borderColor}`,
          borderBottom: isActive ? `1.5px solid ${borderColor}` : `1px solid ${borderColor}`,
          borderLeft: `3.5px solid ${isActive ? borderColor : categoryColor}`,
          borderRadius: '6px',
          padding: '7px 10px',
          width: 190,
          opacity: shouldDim ? 0.2 : 1,
          transition: 'opacity 150ms ease, border-color 150ms ease',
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
      const isBlastEdge = blastRadius.edgeSet.has(e.id);
      const isHighlighted = highlightedEdgeIds.has(e.id) || isBlastEdge;
      const shouldDimEdge = hasBlastSelection && !isHighlighted;
      const isUncertain =
        e.provenance.provenance_type === 'INFERRED' || e.provenance.provenance_type === 'ASSUMED';
      const showLabel = isHighlighted || filteredEdges.length <= 25;
      const strokeColor = isBlastEdge
        ? '#E11D48'
        : highlightedEdgeIds.has(e.id)
        ? chartTheme.primary
        : isUncertain
        ? chartTheme.warning
        : isDark
        ? '#475569'
        : '#94A3B8';
      return {
        id: e.id,
        source: e.source_id,
        target: e.target_id,
        label: showLabel ? e.relationship_type : undefined,
        animated: isHighlighted,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: strokeColor,
        },
        style: {
          stroke: strokeColor,
          strokeWidth: isHighlighted ? 2.4 : 1.3,
          strokeDasharray: isUncertain ? '5,4' : undefined,
          opacity: shouldDimEdge ? 0.2 : 1,
          transition: 'opacity 150ms ease',
        },
        labelStyle: { fill: isDark ? '#CBD5E1' : '#334155', fontSize: 9, fontWeight: 500 },
        labelBgStyle: { fill: isDark ? '#0B1220' : '#FFFFFF', fillOpacity: 0.9 },
      };
    });

    return { flowNodes: rfNodes, flowEdges: rfEdges, nodeTypes: nTypes, relTypes: rTypes };
  }, [topology, nodeTypeFilter, relTypeFilter, search, viewMode, showAllNodes, selectedNode, blastRadius, highlightedNodeIds, highlightedEdgeIds, theme, chartTheme]);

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
              <Button
                variant="secondary"
                size="sm"
                aria-pressed={showAllNodes}
                onClick={() => {
                  setShowAllNodes((prev) => !prev);
                  if (viewMode === 'focus') setViewMode('overview');
                }}
              >
                <Eye className="h-3.5 w-3.5" strokeWidth={1.75} />
                {showAllNodes ? 'Highest-risk path' : 'Show all nodes'}
              </Button>
              {(traceResult || selectedNode || selectedEdge) && (
                <Button variant="secondary" size="sm" onClick={handleResetFocus}>
                  <RotateCcw className="h-3.5 w-3.5" strokeWidth={1.75} />
                  Reset Focus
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
          className="xl:col-span-2 h-[380px] sm:h-[480px] xl:h-[560px] rounded-xl border border-nexus-border overflow-hidden relative"
        >
          <ReactFlow
            nodes={flowNodes}
            edges={flowEdges}
            fitView
            onNodeClick={(_, node) => {
              const found = topology.nodes.find((n) => n.id === node.id) || null;
              setSelectedNode(found);
              setSelectedEdge(null);
              onInspectGraph?.();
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
              {/* Blast-Radius Summary */}
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded-md bg-nexus-elevated border border-nexus-border p-2.5">
                  <div className="text-[10px] font-mono uppercase text-nexus-muted">Node Type</div>
                  <div className="text-xs font-semibold text-nexus-text mt-0.5 truncate">
                    {selectedNode.node_type}
                  </div>
                </div>
                <div className="rounded-md bg-nexus-elevated border border-nexus-border p-2.5">
                  <div className="text-[10px] font-mono uppercase text-nexus-muted">Risk Level</div>
                  <div className="text-xs font-semibold text-nexus-text mt-0.5">
                    {deriveRiskLevel(selectedNode)}
                  </div>
                </div>
              </div>

              <div className="rounded-md border border-[#E11D48]/30 bg-[#FFF1F2]/70 dark:bg-[#E11D48]/10 px-3 py-2.5 flex items-center justify-between gap-2">
                <div>
                  <div className="text-[10px] font-mono uppercase tracking-wide text-[#BE123C] dark:text-[#FDA4AF]">
                    2-Hop Blast Radius
                  </div>
                  <div className="text-[11px] text-nexus-muted tabular-nums mt-0.5">
                    {blastRadius.hop1Count} direct · {blastRadius.hop2Count} 2-hop downstream
                  </div>
                </div>
                <div className="text-lg font-semibold tabular-nums text-[#E11D48] dark:text-[#FB7185]">
                  {blastRadius.totalImpacted}
                </div>
              </div>

              <div className="space-y-2">
                {onInvestigateEntity && (
                  <Button
                    className="w-full"
                    onClick={() =>
                      onInvestigateEntity({
                        id: selectedNode.id,
                        name: selectedNode.name,
                        nodeType: selectedNode.node_type,
                      })
                    }
                  >
                    <Crosshair className="h-3.5 w-3.5" strokeWidth={1.75} />
                    Investigate this Entity
                  </Button>
                )}

                <Button variant="secondary" className="w-full" onClick={() => handleTrace(selectedNode.id)}>
                  <GitBranch className="h-3.5 w-3.5" />
                  Trace {traceDirection} paths
                </Button>
              </div>

              {traceResult && (
                <div className="p-3 rounded-md bg-nexus-elevated border border-nexus-border text-nexus-text leading-relaxed">
                  <strong>{traceResult.message}</strong> ({traceResult.reachable_nodes.length} reachable nodes)
                </div>
              )}

              <div>
                <div className="text-nexus-muted font-medium mb-1.5">Entity Details</div>
                {Object.keys(selectedNode.attributes || {}).length > 0 ? (
                  <dl className="divide-y divide-nexus-border rounded-md bg-nexus-elevated/60 border border-nexus-border max-h-60 overflow-y-auto">
                    {Object.entries(selectedNode.attributes).map(([key, value]) => (
                      <div key={key} className="px-3 py-2 flex items-start justify-between gap-3">
                        <dt className="text-[11px] text-nexus-muted shrink-0">
                          {formatAttributeLabel(key)}
                        </dt>
                        <dd className="text-[11px] font-medium text-nexus-text text-right tabular-nums break-words min-w-0">
                          {formatAttributeValue(key, value)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="text-[11px] text-nexus-muted italic">
                    No additional details recorded for this entity.
                  </p>
                )}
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
