import { Check, ChevronDown } from "lucide-react";
import {
  Children,
  isValidElement,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectChangeEvent {
  target: {
    value: string;
    name?: string;
  };
}

export interface SelectProps {
  label?: string;
  options?: SelectOption[];
  children?: ReactNode;
  value?: string | number | readonly string[];
  defaultValue?: string | number;
  onChange?: (event: SelectChangeEvent) => void;
  onValueChange?: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  required?: boolean;
  name?: string;
  id?: string;
  className?: string;
  wrapperClassName?: string;
  "aria-label"?: string;
}

function extractNodeText(node: ReactNode): string {
  if (node === null || node === undefined || typeof node === "boolean") return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(extractNodeText).join("");
  if (isValidElement<{ children?: ReactNode }>(node)) {
    return extractNodeText(node.props.children);
  }
  return "";
}

function extractOptionsFromChildren(children: ReactNode): SelectOption[] {
  const list: SelectOption[] = [];
  Children.forEach(children, (child) => {
    if (!isValidElement<{ value?: string | number; disabled?: boolean; children?: ReactNode }>(child)) {
      return;
    }
    if (child.type === "option") {
      const text = extractNodeText(child.props.children).trim();
      const val =
        child.props.value !== undefined ? String(child.props.value) : text;
      list.push({
        value: val,
        label: text || val,
        disabled: Boolean(child.props.disabled),
      });
    } else if (child.props.children) {
      list.push(...extractOptionsFromChildren(child.props.children));
    }
  });
  return list;
}

interface MenuCoords {
  top?: number;
  bottom?: number;
  left: number;
  width: number;
  maxHeight: number;
  openUp: boolean;
}

export function Select({
  label,
  options,
  children,
  value,
  defaultValue,
  onChange,
  onValueChange,
  placeholder,
  disabled = false,
  required = false,
  name,
  id,
  className = "",
  wrapperClassName = "",
  "aria-label": ariaLabel,
}: SelectProps) {
  const generatedId = useId();
  const selectId = id || generatedId;
  const listboxId = `${selectId}-listbox`;

  const resolvedOptions = useMemo(() => {
    const base: SelectOption[] = [];
    if (placeholder) {
      base.push({ value: "", label: placeholder });
    }
    if (options && options.length > 0) {
      base.push(...options);
    }
    if (children) {
      base.push(...extractOptionsFromChildren(children));
    }
    return base;
  }, [placeholder, options, children]);

  const isControlled = value !== undefined;
  const [internalValue, setInternalValue] = useState<string>(
    defaultValue !== undefined ? String(defaultValue) : ""
  );
  const currentValue = isControlled
    ? Array.isArray(value)
      ? String(value[0] ?? "")
      : String(value ?? "")
    : internalValue;

  const selectedOption =
    resolvedOptions.find((opt) => opt.value === currentValue) ?? resolvedOptions[0];

  const [open, setOpen] = useState(false);
  const [highlightedIndex, setHighlightedIndex] = useState<number>(-1);
  const [menuCoords, setMenuCoords] = useState<MenuCoords | null>(null);

  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);

  const updateMenuPosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;
    const rect = trigger.getBoundingClientRect();
    const viewportW = window.innerWidth;
    const viewportH = window.innerHeight;
    const margin = 8;

    const desiredWidth = Math.max(rect.width, 180);
    const width = Math.min(viewportW - margin * 2, desiredWidth);
    const left = Math.max(margin, Math.min(rect.left, viewportW - width - margin));

    const spaceBelow = viewportH - rect.bottom - margin;
    const spaceAbove = rect.top - margin;
    const openUp = spaceBelow < 210 && spaceAbove > spaceBelow;
    const availableHeight = openUp ? spaceAbove : spaceBelow;
    const maxHeight = Math.max(120, Math.min(260, availableHeight));

    setMenuCoords({
      left,
      width,
      maxHeight,
      openUp,
      top: openUp ? undefined : rect.bottom + 4,
      bottom: openUp ? viewportH - rect.top + 4 : undefined,
    });
  }, []);

  useEffect(() => {
    if (!open) return;
    updateMenuPosition();

    const selectedIdx = resolvedOptions.findIndex((o) => o.value === currentValue);
    setHighlightedIndex(selectedIdx >= 0 ? selectedIdx : 0);

    const handleReposition = () => updateMenuPosition();
    const handleOutside = (event: MouseEvent | TouchEvent) => {
      const target = event.target as Node | null;
      if (
        target &&
        !triggerRef.current?.contains(target) &&
        !menuRef.current?.contains(target)
      ) {
        setOpen(false);
      }
    };

    window.addEventListener("resize", handleReposition);
    window.addEventListener("scroll", handleReposition, true);
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("touchstart", handleOutside, { passive: true });
    return () => {
      window.removeEventListener("resize", handleReposition);
      window.removeEventListener("scroll", handleReposition, true);
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("touchstart", handleOutside);
    };
  }, [open, currentValue, resolvedOptions, updateMenuPosition]);

  const commitValue = useCallback(
    (nextVal: string) => {
      if (!isControlled) {
        setInternalValue(nextVal);
      }
      onValueChange?.(nextVal);
      onChange?.({ target: { value: nextVal, name } });
      setOpen(false);
      triggerRef.current?.focus();
    },
    [isControlled, name, onChange, onValueChange]
  );

  const handleKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
    if (disabled) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!open) {
        setOpen(true);
      } else {
        setHighlightedIndex((prev) => Math.min(resolvedOptions.length - 1, prev + 1));
      }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) {
        setOpen(true);
      } else {
        setHighlightedIndex((prev) => Math.max(0, prev - 1));
      }
    } else if (e.key === "Home" && open) {
      e.preventDefault();
      setHighlightedIndex(0);
    } else if (e.key === "End" && open) {
      e.preventDefault();
      setHighlightedIndex(resolvedOptions.length - 1);
    } else if ((e.key === "Enter" || e.key === " ") && open) {
      e.preventDefault();
      const opt = resolvedOptions[highlightedIndex];
      if (opt && !opt.disabled) {
        commitValue(opt.value);
      }
    } else if (e.key === "Escape" && open) {
      e.preventDefault();
      setOpen(false);
    }
  };

  return (
    <div className={`relative min-w-0 w-full ${wrapperClassName}`}>
      {label ? (
        <label htmlFor={selectId} className="mb-1 block text-xs font-semibold text-[#4B5563]">
          {label}
        </label>
      ) : null}

      {required ? (
        <input
          type="text"
          tabIndex={-1}
          aria-hidden="true"
          required
          value={currentValue}
          onChange={() => {}}
          className="pointer-events-none absolute bottom-0 left-0 h-0 w-full opacity-0"
        />
      ) : null}

      <button
        ref={triggerRef}
        id={selectId}
        type="button"
        disabled={disabled}
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listboxId : undefined}
        onClick={() => !disabled && setOpen((prev) => !prev)}
        onKeyDown={handleKeyDown}
        className={`flex min-h-[38px] w-full min-w-0 max-w-full items-center justify-between gap-2 rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-left text-sm text-[#171717] transition hover:border-zinc-300 focus:border-[#E52424] focus:outline-none focus:ring-2 focus:ring-[#E52424]/15 disabled:cursor-not-allowed disabled:bg-[#F3F4F6] disabled:text-[#525252] ${className}`}
      >
        <span className={`min-w-0 flex-1 truncate ${selectedOption ? "text-[#171717]" : "text-[#525252]"}`}>
          {selectedOption?.label || placeholder || "Select..."}
        </span>
        <ChevronDown
          className={`h-4 w-4 shrink-0 text-[#525252] transition-transform duration-150 ${
            open ? "rotate-180 text-[#E52424]" : ""
          }`}
        />
      </button>

      {open && menuCoords && typeof document !== "undefined"
        ? createPortal(
            <div
              ref={menuRef}
              id={listboxId}
              role="listbox"
              aria-label={ariaLabel || label || "Options"}
              style={{
                position: "fixed",
                top: menuCoords.top,
                bottom: menuCoords.bottom,
                left: menuCoords.left,
                width: menuCoords.width,
                maxHeight: menuCoords.maxHeight,
              }}
              className="z-[9999] overflow-y-auto rounded-lg border border-[#E5E7EB] bg-white py-1 shadow-xl"
            >
              {resolvedOptions.length === 0 ? (
                <div className="px-3 py-2.5 text-xs text-[#525252]">No options available</div>
              ) : (
                resolvedOptions.map((opt, idx) => {
                  const isSelected = opt.value === currentValue;
                  const isHighlighted = idx === highlightedIndex;
                  return (
                    <button
                      key={`${opt.value}-${idx}`}
                      type="button"
                      role="option"
                      aria-selected={isSelected}
                      disabled={opt.disabled}
                      onMouseEnter={() => setHighlightedIndex(idx)}
                      onClick={() => !opt.disabled && commitValue(opt.value)}
                      className={`flex min-h-[40px] w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-45 ${
                        isSelected
                          ? "bg-red-50 font-semibold text-[#E52424]"
                          : isHighlighted
                          ? "bg-[#F3F4F6] text-[#171717]"
                          : "text-[#252525] hover:bg-[#F3F4F6]"
                      }`}
                    >
                      <span className="min-w-0 flex-1 break-words leading-snug">{opt.label}</span>
                      {isSelected ? (
                        <Check className="h-4 w-4 shrink-0 text-[#E52424]" />
                      ) : null}
                    </button>
                  );
                })
              )}
            </div>,
            document.body
          )
        : null}
    </div>
  );
}
