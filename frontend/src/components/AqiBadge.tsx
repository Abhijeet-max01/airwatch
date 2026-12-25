import { getAqiStyle } from "@/lib/aqi";

export function AqiBadge({
  category,
  aqi,
  isEstimate,
}: {
  category?: string | null;
  aqi?: number | null;
  isEstimate?: boolean;
}) {
  const style = getAqiStyle(category);
  return (
    <span
      title={
        isEstimate
          ? "Estimated sub-index (fewer than 3 CPCB pollutants available)"
          : "CPCB NAQI category"
      }
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style.bg} ${style.text} ${style.border}`}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ backgroundColor: style.hex }}
      />
      {aqi !== undefined && aqi !== null ? `${aqi} · ` : ""}
      {category || "Unknown"}
      {isEstimate ? " (Est.)" : ""}
    </span>
  );
}
