import { useState } from "react";

import { Layout, type AppView } from "./components/Layout";
import { BrandMark } from "./components/Icons";
import { Spinner } from "./components/Feedback";
import { useAuth } from "./context/AuthContext";
import { AuditView } from "./views/AuditView";
import { LoginView } from "./views/LoginView";
import { TicketDetailView } from "./views/TicketDetailView";
import { TicketsView } from "./views/TicketsView";
import { UsersView } from "./views/UsersView";

export default function App() {
  const { user, loading } = useAuth();
  const [view, setView] = useState<AppView>("tickets");
  const [ticketId, setTicketId] = useState<number | null>(null);

  if (loading) {
    return (
      <div className="splash">
        <span className="splash__mark"><BrandMark size={44} /></span>
        <strong>FlowDesk</strong>
        <Spinner label="正在恢复会话…" />
      </div>
    );
  }

  if (!user) {
    return <LoginView />;
  }

  const canSeeAdmin = user.role === "admin";
  const safeView: AppView = !canSeeAdmin && view !== "tickets" ? "tickets" : view;

  function navigate(next: AppView) {
    setTicketId(null);
    setView(next);
  }

  return (
    <Layout current={ticketId !== null ? "tickets" : safeView} onNavigate={navigate}>
      {ticketId !== null ? (
        <TicketDetailView ticketId={ticketId} onBack={() => setTicketId(null)} />
      ) : safeView === "users" ? (
        <UsersView />
      ) : safeView === "audit" ? (
        <AuditView />
      ) : (
        <TicketsView onOpenTicket={setTicketId} />
      )}
    </Layout>
  );
}
