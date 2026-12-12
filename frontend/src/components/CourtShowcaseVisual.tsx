import { useState } from "react";

interface CourtShowcaseVisualProps {
  imageUrl?: string | null;
  alt: string;
  sportType?: string;
  className?: string;
}

function resolveDefaultPhoto(sportType?: string): string {
  const lower = (sportType ?? "").toLowerCase();
  if (lower.includes("badminton")) return "/assets/sport-badminton.jpg";
  if (lower.includes("pickleball")) return "/assets/sport-pickleball.jpg";
  if (lower.includes("facility") || lower.includes("arena") || lower.includes("court")) {
    return "/assets/facility-gallery.jpg";
  }
  return "/assets/hero-arena.jpg";
}

/**
 * Displays Admin CMS photography when configured, or falls back seamlessly to
 * curated local high-resolution arena photography without external network dependencies.
 */
export function CourtShowcaseVisual({
  imageUrl,
  alt,
  sportType,
  className = "h-64 w-full",
}: CourtShowcaseVisualProps) {
  const [customFailed, setCustomFailed] = useState(false);
  const customSrc = imageUrl?.trim();
  const fallbackSrc = resolveDefaultPhoto(sportType);
  const src = customSrc && !customFailed ? customSrc : fallbackSrc;

  return (
    <div className={`relative overflow-hidden bg-obsidian-950 ${className}`}>
      <img
        src={src}
        alt={alt}
        loading="lazy"
        onError={() => {
          if (customSrc && !customFailed) setCustomFailed(true);
        }}
        className="h-full w-full object-cover transition-transform duration-700 ease-out group-hover:scale-[1.03]"
      />
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-obsidian-950/65 via-transparent to-transparent" />
    </div>
  );
}
