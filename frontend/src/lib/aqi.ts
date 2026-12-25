export function getAqiStyle(category?: string | null): {
  bg: string;
  text: string;
  border: string;
  hex: string;
} {
  switch (category) {
    case "Good":
      return {
        bg: "bg-emerald-50",
        text: "text-emerald-800",
        border: "border-emerald-200",
        hex: "#0f766e",
      };
    case "Satisfactory":
      return {
        bg: "bg-lime-50",
        text: "text-lime-800",
        border: "border-lime-200",
        hex: "#4d7c0f",
      };
    case "Moderate":
      return {
        bg: "bg-amber-50",
        text: "text-amber-800",
        border: "border-amber-200",
        hex: "#b45309",
      };
    case "Poor":
      return {
        bg: "bg-orange-50",
        text: "text-orange-800",
        border: "border-orange-200",
        hex: "#c2410c",
      };
    case "Very Poor":
      return {
        bg: "bg-rose-50",
        text: "text-rose-800",
        border: "border-rose-200",
        hex: "#be123c",
      };
    case "Severe":
      return {
        bg: "bg-purple-50",
        text: "text-purple-800",
        border: "border-purple-200",
        hex: "#7e22ce",
      };
    default:
      return {
        bg: "bg-slate-100",
        text: "text-slate-700",
        border: "border-slate-200",
        hex: "#64748b",
      };
  }
}

export function fmtNum(
  val: number | string | null | undefined,
  digits = 1,
  fallback = "—"
): string {
  if (val === null || val === undefined || val === "") return fallback;
  const n = typeof val === "number" ? val : Number(val);
  if (!Number.isFinite(n)) return fallback;
  return n.toFixed(digits);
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
