/** Layout da área autenticada: menu lateral, cabeçalho e identificação do usuário. */
import { useState, type ReactNode } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { Building2, Inbox, Layers, LogOut, Menu, Users, X } from "lucide-react";

import { useAuth } from "@/features/auth/auth-context";
import { NotificationBell } from "@/features/notifications/notification-bell";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/backlog", label: "Backlog", icon: Inbox },
  { to: "/sprints", label: "Sprints", icon: Layers },
  { to: "/clients", label: "Clientes", icon: Building2 },
  { to: "/users", label: "Usuários", icon: Users, adminOnly: true },
];

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]!.toUpperCase())
    .join("");
}

/** Rótulo que aparece apenas ao passar o mouse (usado nos itens do menu recolhido). */
function HoverLabel({ children }: { children: ReactNode }) {
  return (
    <span className="pointer-events-none absolute top-1/2 left-full z-50 ml-2 -translate-y-1/2 rounded-md bg-popover px-2 py-1 text-xs font-medium whitespace-nowrap text-popover-foreground opacity-0 shadow-md transition-opacity group-hover:opacity-100">
      {children}
    </span>
  );
}

export function AppLayout() {
  const { user, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navItems = NAV_ITEMS.filter((item) => !item.adminOnly || user?.role === "ADMIN");

  return (
    <div className="flex min-h-screen bg-background">
      <a
        href="#main-content"
        className="sr-only rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50"
      >
        Pular para o conteúdo
      </a>

      {/* Menu lateral (desktop) — largura mínima para exibir apenas os ícones. */}
      <aside
        aria-label="Menu lateral"
        className="hidden w-16 shrink-0 flex-col bg-sidebar text-sidebar-foreground md:flex"
      >
        {/* Cabeçalho do menu: container mais largo que a barra (64px) para
            exibir o texto ao lado do selo "K", como no layout original. */}
        <div className="relative z-10 flex h-14 w-60 shrink-0 items-center gap-2 border-b border-white/20 bg-sidebar px-4">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary text-sm font-bold text-primary-foreground">
            K
          </span>
          <div className="leading-tight">
            <p className="text-sm font-semibold">Kanzen</p>
            <p className="text-xs whitespace-nowrap text-sidebar-foreground/60">
              Gestão de Atendimentos
            </p>
          </div>
        </div>
        <nav aria-label="Navegação principal" className="flex flex-col gap-1 p-3">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={() => setSidebarOpen(false)}
              aria-label={label}
              className={({ isActive }) =>
                cn(
                  "group relative flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground"
                    : "text-sidebar-foreground/70 hover:bg-white/10 hover:text-sidebar-foreground",
                )
              }
            >
              <Icon className="size-4" />
              <HoverLabel>{label}</HoverLabel>
            </NavLink>
          ))}
        </nav>
      </aside>

      {/* Menu lateral (mobile) */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 md:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Menu de navegação"
        >
          <div
            className="absolute inset-0 bg-black/50"
            onClick={() => setSidebarOpen(false)}
            aria-hidden
          />
          <aside
            id="mobile-sidebar"
            aria-label="Menu lateral"
            className="absolute inset-y-0 left-0 flex w-16 flex-col bg-sidebar text-sidebar-foreground shadow-xl"
          >
            <button
              type="button"
              aria-label="Fechar menu"
              className="absolute top-3 right-3 z-20 rounded-md p-1 text-sidebar-foreground/70 hover:bg-white/10 hover:text-white focus-visible:ring-2 focus-visible:ring-white/40 focus-visible:outline-none"
              onClick={() => setSidebarOpen(false)}
            >
              <X className="size-4" />
            </button>
            <div className="relative z-10 flex h-14 w-60 shrink-0 items-center gap-2 border-b border-white/20 bg-sidebar px-4">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary text-sm font-bold text-primary-foreground">
                K
              </span>
              <div className="leading-tight">
                <p className="text-sm font-semibold">Kanzen</p>
                <p className="text-xs whitespace-nowrap text-sidebar-foreground/60">
                  Gestão de Atendimentos
                </p>
              </div>
            </div>
            <nav aria-label="Navegação principal" className="flex flex-col gap-1 p-3">
              {navItems.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  onClick={() => setSidebarOpen(false)}
                  aria-label={label}
                  className={({ isActive }) =>
                    cn(
                      "group relative flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium",
                      isActive
                        ? "bg-primary text-primary-foreground"
                        : "text-sidebar-foreground/70 hover:bg-white/10 hover:text-sidebar-foreground",
                    )
                  }
                >
                  <Icon className="size-4" />
                  <HoverLabel>{label}</HoverLabel>
                </NavLink>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Conteúdo */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center gap-3 bg-sidebar px-4 text-sidebar-foreground">
          <Button
            variant="ghost"
            size="icon"
            className="hover:bg-white/10 hover:text-white md:hidden"
            onClick={() => setSidebarOpen(true)}
            aria-label="Abrir menu"
            aria-expanded={sidebarOpen}
            aria-controls="mobile-sidebar"
          >
            <Menu className="size-4" />
          </Button>

          <div className="ml-auto flex items-center gap-3">
            <NotificationBell />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 outline-none ring-white/30 hover:bg-white/10 focus-visible:ring-2"
                  aria-label="Menu do usuário"
                >
                  <Avatar className="size-8">
                    <AvatarFallback className="bg-primary text-xs font-semibold text-primary-foreground">
                      {user ? initials(user.name) : "??"}
                    </AvatarFallback>
                  </Avatar>
                  <span className="max-w-32 truncate text-sm font-medium sm:max-w-56">
                    {user?.name}
                  </span>
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuLabel className="truncate">{user?.email}</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  variant="destructive"
                  onSelect={(event) => {
                    event.preventDefault();
                    void logout();
                  }}
                >
                  <LogOut className="size-4" />
                  Sair
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>

        {/* Sombra interna discreta no topo e à esquerda do conteúdo (substitui as
            linhas de 1px que existiam no cabeçalho e entre o menu e o conteúdo). */}
        <main
          id="main-content"
          className="flex-1 p-4 shadow-[inset_3px_3px_10px_rgba(15,23,42,0.13)] md:p-6"
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
