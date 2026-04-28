import { QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";

import { ActingAs } from "@/identity/ActingAs";
import { IdentityProvider, useIdentity } from "@/identity/IdentityContext";
import { makeQueryClient } from "@/lib/queryClient";
import { AuditDetail } from "@/routes/audit/AuditDetail";
import { AuditEvents } from "@/routes/audit/AuditEvents";
import { AuditList } from "@/routes/audit/AuditList";
import { Home } from "@/routes/Home";
import { SubmitTask } from "@/routes/operator/SubmitTask";
import { TaskStatus } from "@/routes/operator/TaskStatus";
import { DraftDetail } from "@/routes/reviewer/DraftDetail";
import { Queue } from "@/routes/reviewer/Queue";

const queryClient = makeQueryClient();

function Header(): JSX.Element {
  const { user } = useIdentity();
  return (
    <header className="border-b">
      <div className="container mx-auto flex items-center justify-between p-4">
        <div className="flex items-center gap-6">
          <Link to="/" className="text-lg font-semibold">
            Secure Agent Operations Console
          </Link>
          <nav className="flex gap-4 text-sm">
            <Link to="/operator" className="hover:underline">
              Operator
            </Link>
            <Link to="/reviewer" className="hover:underline">
              Reviewer
            </Link>
            <Link to="/audit" className="hover:underline">
              Audit
            </Link>
          </nav>
        </div>
        <div className="flex items-center gap-3">
          {user && (
            <span className="text-xs text-muted-foreground">
              role: <strong>{user.role}</strong>
            </span>
          )}
          <ActingAs />
        </div>
      </div>
    </header>
  );
}

function ProtectedShell(): JSX.Element {
  const { user, loading } = useIdentity();
  if (loading) return <p className="container mx-auto p-8">Loading…</p>;
  if (!user) {
    return (
      <main className="container mx-auto p-8">
        <p className="text-muted-foreground">
          Choose a user from the menu in the upper right to begin.
        </p>
      </main>
    );
  }
  return (
    <main className="container mx-auto p-8">
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/operator" element={<SubmitTask />} />
        <Route path="/operator/tasks/:taskId" element={<TaskStatus />} />
        <Route path="/reviewer" element={<Queue />} />
        <Route path="/reviewer/:draftId" element={<DraftDetail />} />
        <Route path="/audit" element={<AuditList />} />
        <Route path="/audit/events" element={<AuditEvents />} />
        <Route path="/audit/:taskId" element={<AuditDetail />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </main>
  );
}

export function App(): JSX.Element {
  return (
    <QueryClientProvider client={queryClient}>
      <IdentityProvider>
        <BrowserRouter>
          <Header />
          <ProtectedShell />
        </BrowserRouter>
      </IdentityProvider>
    </QueryClientProvider>
  );
}
