import { HealthStatus, Investigation } from '../types';

const API_BASE = '/api/v1';

export async function fetchHealth(): Promise<HealthStatus> {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) throw new Error('Health probe failed');
    return await res.json();
  } catch (err) {
    return {
      status: 'demo',
      project: 'NexusAI (Client Standalone Mode)',
      version: '1.0.0',
      demo_mode: true,
      environment: 'development',
      services: {
        database: { status: 'healthy', details: 'SQLite Local Engine' },
        knowledge_graph: { status: 'healthy', details: 'In-Memory NetworkX Topology' },
        llm_engine: { status: 'healthy', details: 'Deterministic Grounded Inference' },
        vector_store: { status: 'healthy', details: 'Local Hybrid Retrieval' },
      },
    };
  }
}

export async function fetchInvestigations(): Promise<Investigation[]> {
  try {
    const res = await fetch(`${API_BASE}/investigations`);
    if (!res.ok) throw new Error('Failed to fetch investigations');
    return await res.json();
  } catch {
    return [];
  }
}

export async function createInvestigation(payload: {
  title: string;
  description?: string;
  target_entity: string;
  scenario_parameters?: Record<string, any>;
}): Promise<any> {
  const res = await fetch(`${API_BASE}/investigations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error('Failed to create investigation');
  return res.json();
}

export async function runInvestigation(id: string): Promise<any> {
  const res = await fetch(`${API_BASE}/investigations/${id}/run`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error('Failed to run investigation');
  return res.json();
}

export async function fetchInvestigationStatus(id: string): Promise<any> {
  const res = await fetch(`${API_BASE}/investigations/${id}/status`);
  if (!res.ok) throw new Error('Failed to fetch status');
  return res.json();
}

export async function fetchInvestigationAgents(id: string): Promise<any> {
  const res = await fetch(`${API_BASE}/investigations/${id}/agents`);
  if (!res.ok) throw new Error('Failed to fetch agent execution history');
  return res.json();
}

export async function fetchInvestigationResults(id: string): Promise<any> {
  const res = await fetch(`${API_BASE}/investigations/${id}/results`);
  if (!res.ok) throw new Error('Failed to fetch investigation results');
  return res.json();
}

export async function fetchFinancialAnalysis(statement?: any): Promise<any> {
  const res = await fetch(`${API_BASE}/analytics/financial`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: statement ? JSON.stringify(statement) : undefined,
  });
  if (!res.ok) throw new Error('Failed to calculate financial metrics');
  return res.json();
}

export async function fetchSupplierRiskReport(suppliers?: any): Promise<any> {
  const res = await fetch(`${API_BASE}/analytics/suppliers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: suppliers ? JSON.stringify(suppliers) : undefined,
  });
  if (!res.ok) throw new Error('Failed to analyze suppliers');
  return res.json();
}

export async function fetchOperationalReport(inventory?: any): Promise<any> {
  const res = await fetch(`${API_BASE}/analytics/operational`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: inventory ? JSON.stringify(inventory) : undefined,
  });
  if (!res.ok) throw new Error('Failed to analyze inventory operations');
  return res.json();
}

export async function runScenarioSimulation(params: any): Promise<any> {
  const res = await fetch(`${API_BASE}/analytics/simulation`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error('Failed to run scenario simulation');
  return res.json();
}

export async function fetchCrossDomainPropagation(supplierId: string = 'SUP-001', disruptionDays: number = 45): Promise<any> {
  const res = await fetch(`${API_BASE}/analytics/propagation`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ supplier_id: supplierId, disruption_days: disruptionDays }),
  });
  if (!res.ok) throw new Error('Failed to trace cross-domain risk');
  return res.json();
}

export async function fetchDefaultDatasets(): Promise<any> {
  const res = await fetch(`${API_BASE}/analytics/datasets/default`);
  if (!res.ok) throw new Error('Failed to fetch default datasets');
  return res.json();
}
