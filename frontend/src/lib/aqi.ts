export function getAqiStyle(category?: string | null): {
  bg: string;
  text: string;
  border: string;
  hex: string;
} {
  switch (category) {
    case "Good":
      return {
        bg: "bg-emerald-500/15",
        text: "text-emerald-300",
        border: "border-emerald-500/40",
        hex: "#10b981",
      };
    case "Satisfactory":
      return {
        bg: "bg-lime-500/15",
        text: "text-lime-300",
        border: "border-lime-500/40",
        hex: "#84cc16",
      };
    case "Moderate":
      return {
        bg: "bg-amber-500/15",
        text: "text-amber-300",
        border: "border-amber-500/40",
        hex: "#f59e0b",
      };
    case "Poor":
      return {
        bg: "bg-orange-500/15",
        text: "text-orange-300",
        border: "border-orange-500/40",
        hex: "#f97316",
      };
    case "Very Poor":
      return {
        bg: "bg-rose-500/15",
        text: "text-rose-300",
        border: "border-rose-500/40",
        hex: "#f43f5e",
      };
    case "Severe":
      return {
        bg: "bg-purple-500/20",
        text: "text-purple-300",
        border: "border-purple-500/50",
        hex: "#a855f7",
      };
    default:
      return {
        bg: "bg-slate-500/15",
        text: "text-slate-300",
        border: "border-slate-500/40",
        hex: "#64748b",
      };
  }
}

export function formatUtcDate(ts?: string | null): string {
  if (!ts) return "—";
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return String(ts);
  return d.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}
