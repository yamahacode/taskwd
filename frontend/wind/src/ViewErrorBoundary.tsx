import { Component, type ReactNode } from 'react';
import { Button } from '@uipath/apollo-wind/components/ui';
import { resetLazyViews } from './lazyViews';

type Props = { children: ReactNode; resetKey: string };
type State = { failed: boolean };

/** Catches a view that failed to download or render, so one bad chunk never blanks the whole shell. */
export class ViewErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };
  static getDerivedStateFromError(): State { return { failed: true }; }
  componentDidUpdate(previous: Props) {
    if (this.state.failed && previous.resetKey !== this.props.resetKey) this.setState({ failed: false });
  }
  retry = () => { resetLazyViews(); this.setState({ failed: false }); };
  render() {
    if (!this.state.failed) return this.props.children;
    return <div role="alert" className="wind-note" data-surface="view-load-error">
      <p>This view could not be loaded. Check your connection to the local TaskAFDY server and try again.
        Some browsers remember a failed download until the page is reloaded; if trying again does not help, reload the page.</p>
      <div className="wind-actions">
        <Button size="sm" variant="outline" onClick={this.retry}>Try again</Button>
        <Button size="sm" variant="outline" onClick={() => window.location.reload()}>Reload page</Button>
      </div>
    </div>;
  }
}
