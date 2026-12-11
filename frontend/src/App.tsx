import { Suspense, lazy } from "react";
import { Navigate, Outlet, Route, Routes } from "react-router-dom";

import { useAuth } from "@/features/auth/auth-context";
import { LoginPage } from "@/features/auth/login-page";
import { AppLayout } from "@/layouts/app-layout";
import { Spinner } from "@/components/spinner";

// Code splitting por rota: o bundle inicial não carrega editor/kanban antes de
// serem necessários.
const BacklogPage = lazy(() =>
  import("@/features/tickets/backlog-page").then((m) => ({ default: m.BacklogPage })),
);
const ClientDetailPage = lazy(() =>
  import("@/features/clients/client-detail-page").then((m) => ({
    default: m.ClientDetailPage,
  })),
);
const ClientsPage = lazy(() =>
  import("@/features/clients/clients-page").then((m) => ({ default: m.ClientsPage })),
);
const SearchPage = lazy(() =>
  import("@/features/search/search-page").then((m) => ({ default: m.SearchPage })),
);
const EditTicketPage = lazy(() =>
  import("@/features/tickets/edit-ticket-page").then((m) => ({ default: m.EditTicketPage })),
);
const NewTicketPage = lazy(() =>
  import("@/features/tickets/new-ticket-page").then((m) => ({ default: m.NewTicketPage })),
);
const TicketDetailPage = lazy(() =>
  import("@/features/tickets/ticket-detail-page").then((m) => ({
    default: m.TicketDetailPage,
  })),
);
const SprintBoardPage = lazy(() =>
  import("@/features/sprints/sprint-board-page").then((m) => ({
    default: m.SprintBoardPage,
  })),
);
const SprintsPage = lazy(() =>
  import("@/features/sprints/sprints-page").then((m) => ({ default: m.SprintsPage })),
);
const UsersPage = lazy(() =>
  import("@/features/users/users-page").then((m) => ({ default: m.UsersPage })),
);

function PageFallback() {
  return (
    <div className="flex min-h-64 items-center justify-center" role="status" aria-live="polite">
      <Spinner className="size-8" />
      <span className="sr-only">Carregando página...</span>
    </div>
  );
}

/** Exige sessão autenticada; redireciona para o login quando necessário. */
function RequireAuth() {
  const { status } = useAuth();
  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner className="size-8" />
      </div>
    );
  }
  if (status !== "authenticated") {
    return <Navigate to="/login" replace />;
  }
  return <Outlet />;
}

/** Rota restrita ao perfil administrador. */
function RequireAdmin() {
  const { user } = useAuth();
  if (user?.role !== "ADMIN") {
    return <Navigate to="/" replace />;
  }
  return <Outlet />;
}

/** Área pública: já autenticado é enviada para a aplicação. */
function PublicRoute() {
  const { status } = useAuth();
  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner className="size-8" />
      </div>
    );
  }
  if (status === "authenticated") {
    return <Navigate to="/" replace />;
  }
  return <LoginPage />;
}

function NotFoundPage() {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
      <h1 className="text-3xl font-semibold">404</h1>
      <p className="text-muted-foreground">Página não encontrada.</p>
      <a href="/" className="text-primary underline-offset-4 hover:underline">
        Voltar para a aplicação
      </a>
    </div>
  );
}

export function App() {
  return (
    <Suspense fallback={<PageFallback />}>
      <Routes>
        <Route path="/login" element={<PublicRoute />} />
        <Route element={<RequireAuth />}>
          <Route element={<AppLayout />}>
            <Route index element={<Navigate to="/backlog" replace />} />
            <Route path="/backlog" element={<BacklogPage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/sprints" element={<SprintsPage />} />
            <Route path="/sprints/:id" element={<SprintBoardPage />} />
            <Route path="/tickets/new" element={<NewTicketPage />} />
            <Route path="/tickets/:id" element={<TicketDetailPage />} />
            <Route path="/tickets/:id/edit" element={<EditTicketPage />} />
            <Route path="/clients" element={<ClientsPage />} />
            <Route path="/clients/:id" element={<ClientDetailPage />} />
            <Route element={<RequireAdmin />}>
              <Route path="/users" element={<UsersPage />} />
            </Route>
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Routes>
    </Suspense>
  );
}
