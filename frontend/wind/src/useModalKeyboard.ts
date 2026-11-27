import { useEffect, type RefObject } from 'react';
import { FOCUSABLE, nextFocusIndex } from './modalFocus.mjs';

/** Escape closes, Tab/Shift+Tab stay inside the dialog, focus returns to the opener on close. */
export function useModalKeyboard(ref: RefObject<HTMLElement | null>, onClose: () => void, fallbackFocusSelector?: string) {
  useEffect(() => {
    // Capture the opener before shifting focus. React's native autoFocus happens
    // during commit, before this effect, so modal controls use this hook instead.
    const opener = document.activeElement as HTMLElement | null;
    const root = ref.current;
    const initial = root?.querySelector<HTMLElement>('[data-initial-focus]')
      ?? root?.querySelector<HTMLElement>(FOCUSABLE);
    initial?.focus();
    const onKey = (event: KeyboardEvent) => {
      const root = ref.current;
      if (!root) return;
      if (event.key === 'Escape') { event.preventDefault(); onClose(); return; }
      if (event.key !== 'Tab') return;
      const items = [...root.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(el => el.offsetParent !== null || el === document.activeElement);
      if (!items.length) { event.preventDefault(); return; }
      const index = nextFocusIndex(items.length, items.indexOf(document.activeElement as HTMLElement), event.shiftKey);
      const inside = root.contains(document.activeElement);
      const edge = event.shiftKey ? index === items.length - 1 : index === 0;
      if (!inside || edge) { event.preventDefault(); items[index].focus(); }
    };
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      const target = opener && document.contains(opener) ? opener
        : fallbackFocusSelector ? document.querySelector<HTMLElement>(fallbackFocusSelector) : null;
      target?.focus();
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}
