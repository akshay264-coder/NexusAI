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
