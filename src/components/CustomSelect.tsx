import { useEffect, useId, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Check, ChevronsUpDown } from 'lucide-react';

export interface SelectOption<T extends string = string> {
  value: T;
  label: string;
  hint?: string;
}

interface CustomSelectProps<T extends string = string> {
  id?: string;
  label?: string;
  ariaLabel?: string;
  value: T;
  options: Array<SelectOption<T>>;
  onChange: (value: T) => void;
  className?: string;
  variant?: 'pill' | 'field';
  align?: 'start' | 'end';
  leadingIcon?: ReactNode;
}

/**
 * Apple.com/cn & macOS Sequoia style accessible pop-up menu with full keyboard
 * navigation (ArrowUp/ArrowDown/Home/End/Enter/Space/Escape) and outside-click dismiss.
 */
export function CustomSelect<T extends string = string>({
  id,
  label,
  ariaLabel,
  value,
  options,
  onChange,
  className,
  variant = 'field',
  align = 'start',
  leadingIcon,
}: CustomSelectProps<T>) {
  const autoId = useId();
  const controlId = id ?? `select-${autoId}`;
  const listboxId = `listbox-${autoId}`;
  const labelId = label ? `label-${autoId}` : undefined;

  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState<number>(() =>
    Math.max(
      0,
      options.findIndex((o) => o.value === value),
    ),
  );

  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  const selectedOption = options.find((o) => o.value === value) ?? options[0];

  useEffect(() => {
    const idx = options.findIndex((o) => o.value === value);
    if (idx >= 0) setActiveIndex(idx);
  }, [value, options]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  useEffect(() => {
    if (!open || !listRef.current) return;
    const activeEl = listRef.current.children[activeIndex] as HTMLElement | undefined;
    activeEl?.scrollIntoView({ block: 'nearest' });
  }, [open, activeIndex]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (!open) {
        setOpen(true);
      } else {
        setActiveIndex((prev) => (prev + 1) % options.length);
      }
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (!open) {
        setOpen(true);
      } else {
        setActiveIndex((prev) => (prev - 1 + options.length) % options.length);
      }
    } else if (e.key === 'Home' && open) {
      e.preventDefault();
      setActiveIndex(0);
    } else if (e.key === 'End' && open) {
      e.preventDefault();
      setActiveIndex(options.length - 1);
    } else if ((e.key === 'Enter' || e.key === ' ') && open) {
      e.preventDefault();
      const target = options[activeIndex];
      if (target) {
        onChange(target.value);
      }
      setOpen(false);
    }
  };

  return (
    <div
      ref={rootRef}
      className={`cselect cselect--${variant} ${align === 'end' ? 'is-align-end' : ''} ${className ?? ''}`}
    >
      {label && (
        <label id={labelId} htmlFor={controlId} className="cselect-label">
          {label}
        </label>
      )}
      <button
        ref={triggerRef}
        id={controlId}
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listboxId}
        aria-labelledby={labelId ? `${labelId} ${controlId}` : undefined}
        aria-label={!label ? ariaLabel : undefined}
        aria-activedescendant={open ? `${listboxId}-opt-${activeIndex}` : undefined}
        className={`cselect-trigger is-${variant} ${open ? 'is-open' : ''}`}
        onClick={() => setOpen((prev) => !prev)}
        onKeyDown={handleKeyDown}
      >
        <span className="cselect-value-wrap">
          {leadingIcon ? <span className="cselect-leading-icon" aria-hidden="true">{leadingIcon}</span> : null}
          <span className="cselect-value">{selectedOption?.label ?? '请选择'}</span>
        </span>
        <ChevronsUpDown size={15} strokeWidth={2} className="cselect-chevron" aria-hidden="true" />
      </button>

      {open && (
        <ul
          ref={listRef}
          id={listboxId}
          role="listbox"
          aria-labelledby={labelId}
          aria-label={!labelId ? ariaLabel : undefined}
          className={`cselect-menu ${align === 'end' ? 'is-align-end' : ''}`}
        >
          {options.map((opt, idx) => {
            const isSelected = opt.value === value;
            const isActive = idx === activeIndex;
            return (
              <li
                key={opt.value}
                id={`${listboxId}-opt-${idx}`}
                role="option"
                aria-selected={isSelected}
                className={`cselect-option ${isSelected ? 'is-selected' : ''} ${
                  isActive ? 'is-active' : ''
                }`}
                onMouseEnter={() => setActiveIndex(idx)}
                onClick={() => {
                  onChange(opt.value);
                  setOpen(false);
                  triggerRef.current?.focus();
                }}
              >
                <span className="cselect-option-main">
                  <span className="cselect-option-label">{opt.label}</span>
                  {opt.hint ? <span className="cselect-option-hint">{opt.hint}</span> : null}
                </span>
                {isSelected ? (
                  <Check size={15} strokeWidth={2.4} className="cselect-check" aria-hidden="true" />
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
