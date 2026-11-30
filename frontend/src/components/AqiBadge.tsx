import { getAqiStyle } from "@/lib/aqi";

export function AqiBadge({
  category,
  aqi,
}: {
  category?: string | null;
  aqi?: number | null;
}) {
  const style = getAqiStyle(category);
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style.bg} ${style.text} ${style.border}`}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ backgroundColor: style.hex }}
      />
      {aqi !== undefined && aqi !== null ? `${aqi} · ` : ""}
      {category || "Unknown"}
    </span>
  );
}
