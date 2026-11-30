"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bot,
  BrainCircuit,
  FileText,
  Globe2,
  LayoutDashboard,
  MapPin,
  Wind,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Command Center", icon: LayoutDashboard },
  { href: "/map", label: "Spatial Map", icon: Globe2 },
  { href: "/cities", label: "City Analytics", icon: MapPin },
  { href: "/ml", label: "ML & Forecasts", icon: BrainCircuit },
  { href: "/assistant", label: "AI & NL2SQL", icon: Bot },
  { href: "/pipeline", label: "Data Observatory", icon: Activity },
  { href: "/reports", label: "AI Briefings", icon: FileText },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="min-h-screen bg-[#060b13] text-slate-100 lg:flex">
      {/* Sidebar */}
      <aside className="border-b border-[#1e2d44] bg-[#0a111c] lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:shrink-0 lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between px-5 py-4 lg:border-b lg:border-[#1e2d44]">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-500/15 ring-1 ring-emerald-500/40">
              <Wind className="h-5 w-5 text-emerald-400" />
            </div>
            <div>
              <div className="text-base font-bold tracking-tight text-white">
                AirWatch
              </div>
              <div className="text-[11px] font-medium text-emerald-400/90">
                Environmental Intelligence
              </div>
            </div>
          </Link>
        </div>

        <nav className="flex gap-1 overflow-x-auto px-3 py-2 lg:flex-col lg:py-4">
          {NAV_ITEMS.map((item) => {
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  active
                    ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30"
                    : "text-slate-400 hover:bg-[#121d2f] hover:text-slate-100"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="hidden px-4 py-4 lg:mt-auto lg:block">
          <div className="rounded-xl border border-[#1e2d44] bg-[#0d1522] p-3.5 text-xs text-slate-400">
            <div className="font-semibold text-slate-200">
              Medallion Architecture
            </div>
            <p className="mt-1 leading-relaxed">
              OpenAQ v3 + Open-Meteo + Copernicus CAMS + NASA POWER & EONET →
              Bronze/Silver/Gold dbt → LightGBM + Grounded AI.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-x-hidden">
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </div>
      </main>
    </div>
  );
}
