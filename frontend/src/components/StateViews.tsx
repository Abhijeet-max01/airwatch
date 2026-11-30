import { AlertTriangle, Database, RefreshCw } from "lucide-react";

export function LoadingPanel({ label = "Loading environmental telemetry..." }: { label?: string }) {
  return (
    <div className="flex min-h-[260px] flex-col items-center justify-center rounded-xl border border-[#1e2d44] bg-[#0d1522] p-8 text-slate-400">
      <RefreshCw className="mb-3 h-6 w-6 animate-spin text-emerald-400" />
      <p className="text-sm">{label}</p>
    </div>
  );
}

export function ErrorPanel({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="rounded-xl border border-rose-500/30 bg-rose-950/20 p-6 text-rose-200">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-rose-100">
            Backend Connection / Query Error
          </h3>
          <p className="text-xs leading-relaxed text-rose-200/80">{message}</p>
          {onRetry && (
            <button
              onClick={onRetry}
              className="rounded-lg border border-rose-400/40 bg-rose-500/20 px-3 py-1.5 text-xs font-medium text-rose-100 hover:bg-rose-500/30"
            >
              Retry Connection
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export function EmptyPanel({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#1e2d44] bg-[#0d1522]/60 p-8 text-center">
      <Database className="mb-3 h-6 w-6 text-slate-500" />
      <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-400">{description}</p>
    </div>
  );
}
