import { AlertTriangle, Database, RefreshCw } from "lucide-react";

export function LoadingPanel({ label = "Loading environmental data..." }: { label?: string }) {
  return (
    <div className="flex min-h-[260px] flex-col items-center justify-center rounded-2xl border border-slate-200 bg-white p-8 text-slate-500 shadow-xs">
      <RefreshCw className="mb-3 h-6 w-6 animate-spin text-teal-700" />
      <p className="text-sm font-medium text-slate-700">{label}</p>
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
    <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-rose-900">
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-rose-950">
            Unable to Load Environmental Data
          </h3>
          <p className="text-xs leading-relaxed text-rose-800">{message}</p>
          {onRetry && (
            <button
              onClick={onRetry}
              className="rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-100"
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
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
      <Database className="mb-3 h-6 w-6 text-slate-400" />
      <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-500">{description}</p>
    </div>
  );
}
