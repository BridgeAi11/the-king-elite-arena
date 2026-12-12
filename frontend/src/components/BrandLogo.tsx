import { useState } from "react";

interface BrandLogoProps {
  /** "full" displays the emblem alongside the wordmark; "compact" renders only the scaled emblem for collapsed sidebars / tight mobile slots. */
  variant?: "full" | "compact";
  /** Light text for obsidian/dark surfaces, dark text for white surfaces. */
  theme?: "dark" | "light";
  /** Override rendered emblem sizing cleanly while preserving exact square aspect ratio. */
  size?: "sm" | "md" | "lg";
  subtitle?: string;
  showText?: boolean;
  logoUrl?: string;
  className?: string;
}

const SIZE_CLASSES: Record<NonNullable<BrandLogoProps["size"]>, string> = {
  sm: "h-9 w-9",
  md: "h-11 w-11",
  lg: "h-16 w-16",
};

export function BrandLogo({
  variant = "full",
  theme = "dark",
  size = "md",
  subtitle = "Badminton & Pickleball",
  showText = true,
  logoUrl = "/assets/king-elite-logo.png",
  className = "",
}: BrandLogoProps) {
  const [imgError, setImgError] = useState(false);
  const src = logoUrl?.trim() ? logoUrl.trim() : "/assets/king-elite-logo.png";

  const emblem = imgError ? (
    <div
      className={`${SIZE_CLASSES[size]} shrink-0 rounded-xl border border-red-600/40 bg-obsidian-900 flex items-center justify-center text-xs font-extrabold tracking-tight text-white shadow-sm`}
      aria-label="The King Elite Arena"
    >
      KE
    </div>
  ) : (
    <img
      src={src}
      alt="The King Elite Arena official logo"
      onError={() => setImgError(true)}
      className={`${SIZE_CLASSES[size]} shrink-0 object-contain select-none`}
      draggable={false}
    />
  );

  if (variant === "compact" || !showText) {
    return <div className={`inline-flex items-center justify-center shrink-0 ${className}`}>{emblem}</div>;
  }

  return (
    <div className={`inline-flex items-center gap-2.5 min-w-0 ${className}`}>
      {emblem}
      <div className="min-w-0 leading-tight">
        <span
          className={`block text-[13px] sm:text-sm font-extrabold tracking-wide uppercase leading-tight ${
            theme === "dark" ? "text-white" : "text-[#171717]"
          }`}
        >
          The King Elite Arena
        </span>
        {subtitle ? (
          <span
            className={`block truncate text-[10px] sm:text-[11px] font-semibold tracking-wider uppercase ${
              theme === "dark" ? "text-red-400" : "text-[#E52424]"
            }`}
          >
            {subtitle}
          </span>
        ) : null}
      </div>
    </div>
  );
}
