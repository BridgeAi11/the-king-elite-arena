import type { ButtonHTMLAttributes, ReactNode } from "react";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "dark" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  children: ReactNode;
}

const VARIANT_CLASSES: Record<NonNullable<ButtonProps["variant"]>, string> = {
  primary:
    "bg-[#E52424] text-white hover:bg-red-700 focus-visible:ring-[#E52424] border border-transparent",
  dark: "bg-[#171717] text-white hover:bg-zinc-800 focus-visible:ring-[#171717] border border-transparent",
  secondary:
    "bg-white text-[#252525] hover:bg-[#F3F4F6] border border-[#E5E7EB] focus-visible:ring-zinc-400",
  ghost:
    "bg-transparent text-[#252525] hover:bg-[#F3F4F6] border border-transparent focus-visible:ring-zinc-400",
  danger:
    "bg-red-700 text-white hover:bg-red-800 focus-visible:ring-red-700 border border-transparent",
};

const SIZE_CLASSES: Record<NonNullable<ButtonProps["size"]>, string> = {
  sm: "h-8 px-3 text-xs rounded-lg",
  md: "h-9 px-4 text-sm rounded-lg",
  lg: "h-11 px-5 text-sm sm:text-base rounded-lg",
};

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 font-semibold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
