/** Layout da área autenticada: menu lateral, cabeçalho, pesquisa global e usuário. */
import { useEffect, useState, type ReactNode } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Building2,
  Inbox,
  Keyboard,
  KeyRound,
  Layers,
  LogOut,
  Menu,
  Plus,
  Search,
  Users,
  X,
} from "lucide-react";

import { useAuth } from "@/features/auth/auth-context";
import { ChangePasswordDialog } from "@/features/auth/change-password-dialog";
import { NotificationBell } from "@/features/notifications/notification-bell";
import { GlobalSearch } from "@/features/search/global-search";
import { RecentTicketsMenu } from "@/features/search/recent-tickets-menu";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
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
  { to: "/search", label: "Pesquisa", icon: Search },
  { to: "/sprints", label: "Sprints", icon: Layers },
  { to: "/clients", label: "Clientes", icon: Building2 },
  { to: "/users", label: "Usuários", icon: Users, adminOnly: true },
];

const SHORTCUTS = [
  { keys: "Ctrl + K  (⌘ + K)", description: "Abrir a pesquisa global em qualquer tela" },
  { keys: "↑ / ↓", description: "Navegar pelos resultados da pesquisa rápida" },
  { keys: "Enter", description: "Abrir o resultado selecionado" },
  { keys: "Esc", description: "Fechar a pesquisa" },
  { keys: "Alt + N", description: "Criar um novo atendimento" },
  { keys: "Alt + B", description: "Ir para o Backlog" },
  { keys: "Alt + S", description: "Ir para Sprints" },
  { keys: "Alt + P", description: "Abrir a pesquisa avançada" },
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
  const { user, logout, expireSession } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [shortcutsOpen, setShortcutsOpen] = useState(false);
  const [passwordOpen, setPasswordOpen] = useState(false);

  const navItems = NAV_ITEMS.filter((item) => !item.adminOnly || user?.role === "ADMIN");

  // Atalhos globais. Ctrl+K/Cmd+K abre a pesquisa; Alt+N/B/S/P são ações
  // rápidas. Não usamos combinações que o navegador ou o Tiptap já reservam
  // (por exemplo Ctrl+B/I/U do editor).
  useEffect(() => {
    function handleShortcut(event: KeyboardEvent) {
      const key = event.key.toLowerCase();
      if ((event.ctrlKey || event.metaKey) && !event.altKey && key === "k") {
        event.preventDefault();
        setSearchOpen(true);
        return;
      }
      if (event.altKey && !event.ctrlKey && !event.metaKey) {
        if (key === "n") {
          event.preventDefault();
          navigate("/tickets/new");
        } else if (key === "b") {
          event.preventDefault();
          navigate("/backlog");
        } else if (key === "s") {
          event.preventDefault();
          navigate("/sprints");
        } else if (key === "p") {
          event.preventDefault();
          navigate("/search");
        }
      }
    }
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, [navigate]);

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
        <div
          data-testid="sidebar-brand"
          className="relative z-10 flex h-14 w-60 shrink-0 items-center gap-2 bg-sidebar px-4"
        >
          <img
            src="/brand/favicon-32.png"
            alt=""
            className="shrink-0 object-contain"
          />
          <div className="leading-tight">
            <p className="text-sm font-semibold">Gestão de Atendimentos</p>
            <p className="text-xs whitespace-nowrap text-sidebar-foreground/60">
              Kanzen Informática
            </p>
          </div>
        </div>
        <nav
          aria-label="Navegação principal"
          className="relative flex flex-col gap-1 p-3"
        >
          <span
            aria-hidden
            className="pointer-events-none absolute inset-x-0 top-0 h-7 bg-gradient-to-b from-black/35 via-black/10 to-transparent"
          />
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
            <div
              data-testid="sidebar-brand"
              className="relative z-10 flex h-14 w-60 shrink-0 items-center gap-2 bg-sidebar px-4"
            >
              <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary text-sm font-bold text-primary-foreground">
                K
              </span>
              <div className="leading-tight">
                <p className="text-sm font-semibold">Kanzen</p>
                <p className="text-xs whitespace-nowrap text-sidebar-foreground/60">
                  Gestão de Atendimentos
                </p>
              </div>
            </div>
            <nav
              aria-label="Navegação principal"
              className="relative flex flex-col gap-1 p-3"
            >
              <span
                aria-hidden
                className="pointer-events-none absolute inset-x-0 top-0 h-7 bg-gradient-to-b from-black/80 via-black/30 to-transparent"
              />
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
        <header className="flex h-14 items-center gap-2 bg-sidebar px-3 text-sidebar-foreground sm:gap-3 sm:px-4 md:grid md:grid-cols-[minmax(12rem,1fr)_minmax(0,auto)_minmax(12rem,1fr)] xl:grid-cols-[minmax(20rem,1fr)_minmax(0,auto)_minmax(20rem,1fr)]">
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

          <div className="flex min-w-0 items-center justify-center gap-2 md:col-start-2">
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              aria-label="Pesquisar atendimentos (Ctrl+K)"
              aria-keyshortcuts="Control+K Meta+K"
              data-testid="global-search-trigger"
              className="flex h-9 min-w-0 flex-1 max-w-md items-center gap-2 rounded-md border border-white/15 bg-white/10 px-3 text-sm text-sidebar-foreground/75 outline-none transition-colors hover:bg-white/15 hover:text-white focus-visible:ring-2 focus-visible:ring-white/40"
            >
              <Search className="size-4 shrink-0" />
              <span className="truncate">Pesquisar atendimentos...</span>
              <kbd className="ml-auto hidden shrink-0 rounded-md border border-white/20 bg-black/10 px-1.5 py-0.5 font-mono text-[10px] text-sidebar-foreground/70 sm:inline">
                Ctrl K
              </kbd>
            </button>

            <button
              type="button"
              onClick={() => navigate("/tickets/new")}
              aria-label="Novo Atendimento (Alt N)"
              aria-keyshortcuts="Alt+N"
              title="Novo Atendimento (Alt N)"
              data-testid="new-ticket-trigger"
              className="flex h-9 shrink-0 items-center gap-2 rounded-md border border-white/15 bg-white/10 px-3 text-sm text-sidebar-foreground/75 outline-none transition-colors hover:bg-white/15 hover:text-white focus-visible:ring-2 focus-visible:ring-white/40"
            >
              <Plus className="size-4 shrink-0" />
              <span className="hidden whitespace-nowrap min-[900px]:inline">Novo Atendimento</span>
              <kbd className="hidden shrink-0 rounded-md border border-white/20 bg-black/10 px-1.5 py-0.5 font-mono text-[10px] text-sidebar-foreground/70 min-[900px]:inline">
                Alt N
              </kbd>
            </button>
          </div>

          <div className="ml-auto flex min-w-0 items-center gap-0.5 sm:gap-2 md:col-start-3 md:ml-0 md:justify-self-end">
            <RecentTicketsMenu />
            <NotificationBell />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button
                  className="flex min-w-0 cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 outline-none ring-white/30 hover:bg-white/10 focus-visible:ring-2"
                  aria-label="Menu do usuário"
                >
                  <Avatar className="size-8">
                    <AvatarFallback className="bg-primary text-xs font-semibold text-primary-foreground">
                      {user ? initials(user.name) : "??"}
                    </AvatarFallback>
                  </Avatar>
                  <span className="hidden min-w-0 max-w-32 truncate text-sm font-medium xl:block xl:max-w-56">
                    {user?.name}
                  </span>
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuLabel className="truncate">{user?.email}</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => setShortcutsOpen(true)}>
                  <Keyboard className="size-4" />
                  Atalhos de teclado
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={() => setPasswordOpen(true)}>
                  <KeyRound className="size-4" />
                  Alterar senha
                </DropdownMenuItem>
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

      <GlobalSearch open={searchOpen} onOpenChange={setSearchOpen} />

      <ChangePasswordDialog
        open={passwordOpen}
        onOpenChange={setPasswordOpen}
        onChanged={() => {
          expireSession();
          navigate("/login", { replace: true });
        }}
      />

      <Dialog open={shortcutsOpen} onOpenChange={setShortcutsOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Atalhos de teclado</DialogTitle>
            <DialogDescription>
              Atalhos globais disponíveis nas telas autenticadas. Eles não substituem os
              atalhos nativos do navegador nem os do editor de texto.
            </DialogDescription>
          </DialogHeader>
          <dl className="grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-2 text-sm">
            {SHORTCUTS.map((shortcut) => (
              <div key={shortcut.keys} className="contents">
                <dt>
                  <kbd className="rounded-md border bg-muted px-2 py-0.5 font-mono text-xs whitespace-nowrap">
                    {shortcut.keys}
                  </kbd>
                </dt>
                <dd className="text-muted-foreground">{shortcut.description}</dd>
              </div>
            ))}
          </dl>
        </DialogContent>
      </Dialog>
    </div>
  );
}
