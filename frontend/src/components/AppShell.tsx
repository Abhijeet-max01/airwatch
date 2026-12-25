"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bot,
  BrainCircuit,
  CloudSun,
  Compass,
  FileText,
  Flame,
  GitCompare,
  Globe2,
  LayoutDashboard,
  MapPin,
  SearchCheck,
  ShieldAlert,
  Wind,
} from "lucide-react";

const NAV_GROUPS = [
  {
    group: "Intelligence",
    items: [
      { href: "/", label: "Command Center", icon: LayoutDashboard },
      { href: "/weather", label: "Weather Intelligence", icon: CloudSun },
      { href: "/investigate", label: "Investigation Centre", icon: SearchCheck },
      { href: "/map", label: "Spatial Map", icon: Globe2 },
    ],
  },
  {
    group: "Cities & Decisions",
    items: [
      { href: "/cities", label: "City Profiles", icon: MapPin },
      { href: "/compare", label: "Comparison Lab", icon: GitCompare },
      { href: "/planner", label: "Activity Planner", icon: Compass },
      { href: "/places", label: "Places & Community", icon: ShieldAlert },
    ],
  },
  {
    group: "Analytics, ML & AI",
    items: [
      { href: "/events", label: "Events Impact", icon: Flame },
      { href: "/ml", label: "ML & Forecasting", icon: BrainCircuit },
      { href: "/assistant", label: "AI Assistant & SQL", icon: Bot },
      { href: "/reports", label: "Briefings & Export", icon: FileText },
    ],
  },
  {
    group: "Data Platform",
    items: [{ href: "/pipeline", label: "Data Observatory", icon: Activity }],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  return (
    <div className="min-h-screen bg-[#f6f7f9] text-slate-900 lg:flex">
      {/* Sidebar */}
      <aside className="border-b border-slate-800 bg-[#0f172a] text-slate-100 lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-64 lg:shrink-0 lg:flex-col lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between px-5 py-4 lg:border-b lg:border-slate-800">
          <Link href="/" className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-500/15 ring-1 ring-teal-400/40">
              <Wind className="h-5 w-5 text-teal-300" />
            </div>
            <div>
              <div className="text-base font-bold tracking-tight text-white">
                AirWatch
              </div>
              <div className="text-[11px] font-medium text-slate-400">
                India Environmental Intelligence
              </div>
            </div>
          </Link>
        </div>

        <nav className="flex gap-2 overflow-x-auto px-3 py-2 lg:flex-1 lg:flex-col lg:gap-4 lg:overflow-y-auto lg:py-4">
          {NAV_GROUPS.map((grp) => (
            <div key={grp.group} className="flex items-center gap-1 lg:block">
              <div className="hidden px-3 pb-1.5 text-[10px] font-semibold tracking-wider text-slate-400 uppercase lg:block">
                {grp.group}
              </div>
              <div className="flex gap-1 lg:flex-col lg:space-y-0.5">
                {grp.items.map((item) => {
                  const active =
                    item.href === "/"
                      ? pathname === "/"
                      : pathname.startsWith(item.href);
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors lg:text-[13px] ${
                        active
                          ? "bg-teal-500/20 text-white ring-1 ring-teal-400/35"
                          : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0 text-teal-300/90" />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="hidden border-t border-slate-800 px-4 py-3 text-[11px] text-slate-400 lg:block">
          <div className="font-semibold text-slate-200">Grounded Telemetry</div>
          <p className="mt-0.5 leading-relaxed">
            OpenAQ · Open-Meteo · CAMS · NASA POWER &amp; EONET
          </p>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-x-hidden">
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {children}
        </div>
      </main>
    </div>
  );
}
