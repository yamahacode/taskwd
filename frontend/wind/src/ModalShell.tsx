import { useRef, type ReactNode } from 'react';
import { useModalKeyboard } from './useModalKeyboard';

/** Backdrop for modal dialogs: outside click and Escape close; Tab is trapped; focus is restored. */
export function ModalShell({ onClose, children, fallbackFocusSelector }: { onClose: () => void; children: ReactNode; fallbackFocusSelector?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useModalKeyboard(ref, onClose, fallbackFocusSelector);
  return <div ref={ref} className="wind-modal-backdrop" role="presentation"
    onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}>{children}</div>;
}
