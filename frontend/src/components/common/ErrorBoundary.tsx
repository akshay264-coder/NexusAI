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
        <div
          role="alert"
          className="rounded-lg bg-[var(--status-critical-bg)] border border-[var(--status-critical-border)] p-5 max-w-xl mx-auto my-8 space-y-3"
        >
          <div className="flex items-center gap-2 text-[var(--status-critical)] font-semibold text-[13px]">
            <AlertTriangle className="h-4 w-4 shrink-0" strokeWidth={1.75} />
            Workspace Render Failure
          </div>
          <p className="text-xs text-nexus-text leading-relaxed">{this.state.message}</p>
          <button
            type="button"
            onClick={() => this.setState({ hasError: false, message: '' })}
            className="px-3 py-1.5 rounded-md bg-nexus-surface hover:bg-nexus-elevated border border-nexus-border text-xs font-medium text-nexus-text inline-flex items-center gap-1.5 transition-colors duration-150"
          >
            <RotateCcw className="h-3.5 w-3.5" strokeWidth={1.75} /> Reset Workspace
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
