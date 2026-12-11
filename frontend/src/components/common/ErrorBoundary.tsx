import React from 'react';
import { AlertTriangle, RotateCcw } from 'lucide-react';

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || 'Unexpected workspace rendering error.' };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div role="alert" className="rounded-xl bg-rose-950/30 border border-rose-500/40 p-6 max-w-xl mx-auto my-8 space-y-3">
          <div className="flex items-center gap-2 text-rose-300 font-semibold text-sm">
            <AlertTriangle className="h-4 w-4" />
            Workspace Render Failure
          </div>
          <p className="text-xs text-slate-300">{this.state.message}</p>
          <button
            type="button"
            onClick={() => this.setState({ hasError: false, message: '' })}
            className="px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-xs text-rose-200 inline-flex items-center gap-1.5"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Reset Workspace
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
