import React, { useEffect, useRef, useState } from "react";
import { Outlet, NavLink, useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { VERSION_LABEL } from "@/constants/version";
import { TickMark } from "@/components/TickMark";
import {
  Home, Users, CalendarDays, AudioLines, Award, FileSignature,
  MessagesSquare, Wallet, Settings, LogOut, MoreHorizontal, X,
} from "lucide-react";

/*
 * AppLayout (Phase 2A) — grouped sidebar on desktop (Clínica / Gestão),
 * slim topbar + bottom nav (max 5) with a "Mais" sheet on mobile.
 * Routes, permission gates and logout behavior are unchanged from the
 * previous layout; only labels were shortened so nothing truncates.
 */

const ROLE_LABELS = {
  doctor: "Fonoaudiólogo(a)",
  secretary: "Secretaria",
  patient: "Paciente",
  unassigned: "Equipe",
};

function roleLabel(user, isMaster) {
  if (isMaster) return "Proprietário(a)";
  const raw = user?.role || "";
  return ROLE_LABELS[raw] || (raw ? raw[0].toUpperCase() + raw.slice(1) : "Equipe");
}

function SidebarLink({ item }) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      className={({ isActive }) =>
        `relative flex min-h-11 items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ochre ${
          isActive
            ? "bg-sage/60 font-semibold text-pine-dark"
            : "font-medium text-ink-soft hover:bg-mist hover:text-ink"
        }`
      }
    >
      {({ isActive }) => (
        <>
          {isActive && (
            <span
              aria-hidden="true"
              className="absolute left-0 top-1/2 h-6 w-[3px] -translate-y-1/2 rounded-full bg-ochre"
            />
          )}
          <Icon
            size={19}
            strokeWidth={isActive ? 2.4 : 2}
            aria-hidden="true"
            className={isActive ? "shrink-0 text-pine" : "shrink-0 text-ink-soft"}
          />
          <span className="truncate">{item.label}</span>
        </>
      )}
    </NavLink>
  );
}

function BottomLink({ item }) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      aria-label={item.ariaLabel || item.label}
      className={({ isActive }) =>
        `relative flex min-h-14 flex-col items-center justify-center gap-0.5 px-1 py-1.5 text-[11px] leading-tight transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ochre ${
          isActive ? "font-semibold text-pine-dark" : "font-medium text-ink-soft"
        }`
      }
    >
      {({ isActive }) => (
        <>
          {isActive && (
            <span
              aria-hidden="true"
              className="absolute left-1/2 top-0 h-[3px] w-8 -translate-x-1/2 rounded-b-full bg-ochre"
            />
          )}
          <Icon
            size={21}
            strokeWidth={isActive ? 2.4 : 2}
            aria-hidden="true"
            className={isActive ? "text-pine" : "text-ink-soft"}
          />
          <span>{item.mobileLabel || item.label}</span>
        </>
      )}
    </NavLink>
  );
}

export default function AppLayout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [isMoreOpen, setIsMoreOpen] = useState(false);
  const closeMoreRef = useRef(null);

  // Permissões: dono/doutor vê tudo; equipe vê conforme user.permissions
  const isMaster = user?.role === "doctor" || user?.isOwner;
  const p = user?.permissions || {};

  const groups = [
    {
      label: "Clínica",
      items: [
        { to: "/dashboard", icon: Home, label: "Início", show: true },
        { to: "/agenda", icon: CalendarDays, label: "Agenda", show: isMaster || p.agenda },
        { to: "/patients", icon: Users, label: "Pacientes", show: isMaster || p.agenda },
        {
          to: "/voice-lab",
          icon: AudioLines,
          label: "Análise vocal",
          mobileLabel: "Voz",
          ariaLabel: "Análise vocal",
          show: isMaster || p.clinical,
        },
        { to: "/voice-challenges", icon: Award, label: "Desafios vocais", show: isMaster || p.clinical },
        { to: "/copilot", icon: MessagesSquare, label: "Copiloto", show: isMaster || p.clinical },
      ],
    },
    {
      label: "Gestão",
      items: [
        { to: "/packages", icon: Wallet, label: "Financeiro", show: isMaster || p.financial },
        { to: "/documents", icon: FileSignature, label: "Documentos", show: isMaster },
        { to: "/settings", icon: Settings, label: "Configurações", show: isMaster },
      ],
    },
  ]
    .map((group) => ({ ...group, items: group.items.filter((item) => item.show) }))
    .filter((group) => group.items.length > 0);

  const allItems = groups.flatMap((group) => group.items);

  // Mobile bottom nav: Início, Agenda, Pacientes, Voz (+ Mais) — max 5,
  // permission-filtered. Everything else lives in the Mais sheet.
  const bottomItems = ["/dashboard", "/agenda", "/patients", "/voice-lab"]
    .map((to) => allItems.find((item) => item.to === to))
    .filter(Boolean);
  const sheetGroups = groups
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => !bottomItems.includes(item)),
    }))
    .filter((group) => group.items.length > 0);
  const hasSheetItems = sheetGroups.length > 0;
  const isSheetRouteActive = sheetGroups.some((group) =>
    group.items.some((item) => location.pathname.startsWith(item.to))
  );

  const closeMore = () => setIsMoreOpen(false);

  useEffect(() => {
    setIsMoreOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!isMoreOpen) return undefined;
    closeMoreRef.current?.focus();
    const onKeyDown = (event) => {
      if (event.key === "Escape") setIsMoreOpen(false);
    };
    document.addEventListener("keydown", onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [isMoreOpen]);

  const userBlock = (
    <div className="flex items-center gap-3">
      <div
        aria-hidden="true"
        className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-sage font-heading text-base font-semibold uppercase text-pine-dark"
      >
        {user?.name?.[0] || "U"}
      </div>
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-semibold text-ink">{user?.name || "Usuário"}</div>
        <div className="truncate text-xs text-ink-soft">{user?.email || ""}</div>
      </div>
    </div>
  );

  const logoutButton = (
    <button
      type="button"
      onClick={logout}
      className="flex min-h-11 w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-ink-soft transition-colors hover:bg-mist hover:text-rose-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ochre"
    >
      <LogOut size={18} aria-hidden="true" className="shrink-0" />
      Sair
    </button>
  );

  return (
    <div className="relative flex min-h-dvh bg-mist">
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-[70] focus:rounded-md focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-pine-dark"
      >
        Pular para o conteúdo
      </a>

      {/* ===== Topbar móvel (fina, sem hambúrguer) ===== */}
      <header className="fixed inset-x-0 top-0 z-40 flex h-14 items-center justify-between border-b border-line bg-white px-4 lg:hidden">
        <div className="flex items-center gap-2.5">
          <TickMark size={30} />
          <span className="font-heading text-base font-semibold text-ink">VoxIntelligence</span>
        </div>
        <span className="text-xs font-medium text-ink-soft">{roleLabel(user, isMaster)}</span>
      </header>

      {/* ===== Sidebar desktop ===== */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-line bg-white lg:flex">
        <div className="shrink-0 px-5 pb-4 pt-6">
          <div className="flex items-center gap-3">
            <TickMark size={36} />
            <div className="min-w-0">
              <div className="truncate font-heading text-base font-semibold leading-tight text-ink">
                VoxIntelligence
              </div>
              <div className="text-xs font-medium text-ink-soft">{roleLabel(user, isMaster)}</div>
            </div>
          </div>
        </div>

        <nav aria-label="Navegação principal" className="custom-scrollbar flex-1 overflow-y-auto px-3 pb-4">
          {groups.map((group, groupIndex) => (
            <div key={group.label} className={groupIndex > 0 ? "mt-6" : ""}>
              <h2 className="px-3 pb-1.5 text-xs font-semibold text-ink-soft">{group.label}</h2>
              <div className="space-y-0.5">
                {group.items.map((item) => (
                  <SidebarLink key={item.to} item={item} />
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="shrink-0 border-t border-line px-5 py-4">
          {userBlock}
          <p className="mt-3 text-xs text-ink-soft">{VERSION_LABEL}</p>
          <div className="mt-1 -ml-3">{logoutButton}</div>
        </div>
      </aside>

      {/* ===== Conteúdo ===== */}
      <main
        id="conteudo"
        tabIndex={-1}
        className="min-h-dvh min-w-0 flex-1 overflow-x-hidden pb-20 pt-14 focus:outline-none lg:ml-64 lg:pb-0 lg:pt-0"
      >
        <Outlet />
      </main>

      {/* ===== Bottom nav móvel (máx. 5) ===== */}
      <nav
        aria-label="Navegação principal móvel"
        className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] lg:hidden"
      >
        <div
          className="grid"
          style={{
            gridTemplateColumns: `repeat(${bottomItems.length + (hasSheetItems ? 1 : 0)}, minmax(0, 1fr))`,
          }}
        >
          {bottomItems.map((item) => (
            <BottomLink key={item.to} item={item} />
          ))}
          {hasSheetItems && (
            <button
              type="button"
              onClick={() => setIsMoreOpen(true)}
              aria-haspopup="dialog"
              aria-expanded={isMoreOpen}
              aria-label="Mais opções de navegação"
              className={`relative flex min-h-14 flex-col items-center justify-center gap-0.5 px-1 py-1.5 text-[11px] leading-tight transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ochre ${
                isSheetRouteActive ? "font-semibold text-pine-dark" : "font-medium text-ink-soft"
              }`}
            >
              {isSheetRouteActive && (
                <span
                  aria-hidden="true"
                  className="absolute left-1/2 top-0 h-[3px] w-8 -translate-x-1/2 rounded-b-full bg-ochre"
                />
              )}
              <MoreHorizontal
                size={21}
                aria-hidden="true"
                className={isSheetRouteActive ? "text-pine" : "text-ink-soft"}
              />
              <span>Mais</span>
            </button>
          )}
        </div>
      </nav>

      {/* ===== Folha "Mais" (móvel) ===== */}
      {isMoreOpen && (
        <div className="fixed inset-0 z-[60] lg:hidden">
          <button
            type="button"
            aria-label="Fechar menu"
            onClick={closeMore}
            className="absolute inset-0 h-full w-full cursor-default bg-ink/60"
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Mais opções de navegação"
            className="absolute inset-x-0 bottom-0 max-h-[85dvh] overflow-y-auto rounded-t-2xl bg-white p-4 pb-[max(1rem,env(safe-area-inset-bottom))] shadow-lg animate-in slide-in-from-bottom duration-200"
          >
            <div className="mb-2 flex items-start justify-between gap-3">
              <div className="min-w-0 flex-1 pt-1">{userBlock}</div>
              <button
                type="button"
                ref={closeMoreRef}
                onClick={closeMore}
                aria-label="Fechar"
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-md text-ink-soft transition-colors hover:bg-mist hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ochre"
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>

            <nav aria-label="Mais opções">
              {sheetGroups.map((group) => (
                <div key={group.label} className="mt-4 first:mt-2">
                  <h2 className="px-3 pb-1.5 text-xs font-semibold text-ink-soft">{group.label}</h2>
                  <div className="space-y-0.5">
                    {group.items.map((item) => (
                      <SidebarLink key={item.to} item={item} />
                    ))}
                  </div>
                </div>
              ))}
            </nav>

            <div className="mt-5 border-t border-line pt-3">
              <p className="px-3 text-xs text-ink-soft">{VERSION_LABEL}</p>
              <div className="mt-1">{logoutButton}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
