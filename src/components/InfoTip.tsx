import { useEffect, useId, useRef, useState } from 'react';
import { Info } from 'lucide-react';

interface InfoTipProps {
  title: string;
  content: string;
  example?: string;
  align?: 'start' | 'end';
  className?: string;
}

type PopoverElement = HTMLDivElement & {
  showPopover?: () => void;
  hidePopover?: () => void;
};

type ToggleEventLike = Event & { newState?: string };

/**
 * Accessible click/tap toggletip built on the native HTML Popover API
 * with CSS Anchor Positioning (@supports gated) and viewport-clamped fallback.
 */
export function InfoTip({
  title,
  content,
  example,
  align = 'start',
  className,
}: InfoTipProps) {
  const rawId = useId();
  const safeId = rawId.replace(/[^a-zA-Z0-9_-]/g, '');
  const tipId = `infotip-${safeId}`;
  const titleId = `infotip-title-${safeId}`;
  const anchorToken = `--tip-${safeId}`;

  const triggerRef = useRef<HTMLButtonElement>(null);
  const popRef = useRef<PopoverElement>(null);
  const closedByPointerDownRef = useRef(false);

  const [open, setOpen] = useState(false);
  const [fallbackOpen, setFallbackOpen] = useState(false);

  const supportsPopover =
    typeof HTMLElement !== 'undefined' && Object.hasOwn(HTMLElement.prototype, 'popover');

  const positionFallback = () => {
    const trigger = triggerRef.current;
    const pop = popRef.current;
    if (!trigger || !pop) return;

    const isMobile = window.matchMedia('(max-width: 600px)').matches;
    const supportsAnchor =
      typeof CSS !== 'undefined' &&
      typeof CSS.supports === 'function' &&
      CSS.supports('position-area: block-start');

    if (isMobile || supportsAnchor) {
      pop.style.inset = '';
      pop.style.margin = '';
      pop.style.top = '';
      pop.style.left = '';
      return;
    }

    // JS viewport-clamped positioning for desktop browsers without CSS Anchor Positioning
    pop.style.inset = 'auto';
    pop.style.margin = '0';

    const rect = trigger.getBoundingClientRect();
    const popWidth = Math.min(312, window.innerWidth - 24);
    const popHeight = pop.offsetHeight || 132;
    const gap = 8;

    let left = align === 'end' ? rect.right - popWidth : rect.left - 8;
    left = Math.max(12, Math.min(left, window.innerWidth - popWidth - 12));

    let top = rect.top - popHeight - gap;
    if (top < 12) {
      top = Math.min(rect.bottom + gap, window.innerHeight - popHeight - 12);
    }
    top = Math.max(12, top);

    pop.style.left = `${Math.round(left)}px`;
    pop.style.top = `${Math.round(top)}px`;
  };

  useEffect(() => {
    const pop = popRef.current;
    if (!pop || !supportsPopover) return;

    const onToggle = (evt: Event) => {
      const nextOpen = (evt as ToggleEventLike).newState === 'open';
      setOpen(nextOpen);
      if (nextOpen) {
        positionFallback();
        requestAnimationFrame(() => positionFallback());
      } else {
        pop.style.inset = '';
        pop.style.margin = '';
        pop.style.top = '';
        pop.style.left = '';
      }
    };

    pop.addEventListener('toggle', onToggle);
    return () => pop.removeEventListener('toggle', onToggle);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [supportsPopover, align]);

  useEffect(() => {
    if (!open || !supportsPopover) return;
    const isMobile = () => window.matchMedia('(max-width: 600px)').matches;
    const supportsAnchor =
      typeof CSS !== 'undefined' &&
      typeof CSS.supports === 'function' &&
      CSS.supports('position-area: block-start');

    const onReposition = () => {
      if (!isMobile() && triggerRef.current && popRef.current) {
        const rect = triggerRef.current.getBoundingClientRect();
        if (rect.top < 72 || rect.bottom > window.innerHeight - 12) {
          popRef.current.hidePopover?.();
          return;
        }
      }
      if (!supportsAnchor) {
        positionFallback();
      }
    };
    window.addEventListener('resize', onReposition);
    window.addEventListener('scroll', onReposition, { passive: true, capture: true });
    return () => {
      window.removeEventListener('resize', onReposition);
      window.removeEventListener('scroll', onReposition, true);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, supportsPopover, align]);

  useEffect(() => {
    if (supportsPopover || !fallbackOpen) return;
    const onPointerDown = (e: PointerEvent) => {
      const target = e.target as Node;
      if (
        triggerRef.current &&
        !triggerRef.current.contains(target) &&
        popRef.current &&
        !popRef.current.contains(target)
      ) {
        setFallbackOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setFallbackOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [fallbackOpen, supportsPopover]);

  const isExpanded = supportsPopover ? open : fallbackOpen;

  const handlePointerDown = () => {
    const pop = popRef.current;
    closedByPointerDownRef.current = Boolean(
      supportsPopover && pop && typeof pop.matches === 'function' && pop.matches(':popover-open'),
    );
  };

  const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    const pop = popRef.current;
    if (!supportsPopover || !pop || typeof pop.showPopover !== 'function') {
      setFallbackOpen((prev) => !prev);
      return;
    }

    if (closedByPointerDownRef.current) {
      closedByPointerDownRef.current = false;
      if (pop.matches(':popover-open')) {
        pop.hidePopover?.();
      }
      return;
    }

    if (pop.matches(':popover-open')) {
      pop.hidePopover?.();
    } else {
      pop.showPopover();
    }
  };

  return (
    <span className={`infotip-wrap ${className ?? ''}`} onClick={(e) => e.stopPropagation()}>
      <button
        ref={triggerRef}
        type="button"
        className={`infotip-trigger ${isExpanded ? 'is-open' : ''}`}
        aria-label={`查看「${title}」说明`}
        aria-expanded={isExpanded}
        aria-controls={tipId}
        style={{ anchorName: anchorToken } as React.CSSProperties}
        onPointerDown={handlePointerDown}
        onClick={handleClick}
      >
        <Info size={14} strokeWidth={2.2} aria-hidden="true" />
      </button>

      {supportsPopover ? (
        <div
          ref={popRef}
          id={tipId}
          role="tooltip"
          aria-labelledby={titleId}
          className={`infotip-popover ${align === 'end' ? 'is-align-end' : ''}`}
          style={{ positionAnchor: anchorToken } as React.CSSProperties}
          {...({ popover: 'auto' } as Record<string, string>)}
        >
          <p id={titleId} className="infotip-title">
            {title}
          </p>
          <p className="infotip-body">{content}</p>
          {example ? <p className="infotip-example tabular">{example}</p> : null}
        </div>
      ) : fallbackOpen ? (
        <div
          ref={popRef}
          id={tipId}
          role="tooltip"
          aria-labelledby={titleId}
          className="infotip-popover infotip-popover-fallback"
        >
          <p id={titleId} className="infotip-title">
            {title}
          </p>
          <p className="infotip-body">{content}</p>
          {example ? <p className="infotip-example tabular">{example}</p> : null}
        </div>
      ) : null}
    </span>
  );
}
