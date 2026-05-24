import { useEffect, useMemo, useState } from "react";
import { AppShell } from "./components/layout/AppShell";
import { installNativeWindowLifecycle } from "./lib/native";
import { ChatPage } from "./pages/ChatPage";
import { DashboardPage } from "./pages/DashboardPage";
import { RuntimePage } from "./pages/RuntimePage";
import { SecurityPage } from "./pages/SecurityPage";
import { SettingsPage } from "./pages/SettingsPage";
import { VoicePage } from "./pages/VoicePage";

export type PageKey = "dashboard" | "chat" | "runtime" | "voice" | "security" | "settings";

export default function App() {
  const [activePage, setActivePage] = useState<PageKey>("dashboard");

  useEffect(() => {
    void installNativeWindowLifecycle();
  }, []);

  const page = useMemo(() => {
    switch (activePage) {
      case "chat":
        return <ChatPage />;
      case "runtime":
        return <RuntimePage />;
      case "voice":
        return <VoicePage />;
      case "security":
        return <SecurityPage />;
      case "settings":
        return <SettingsPage />;
      default:
        return <DashboardPage />;
    }
  }, [activePage]);

  return (
    <AppShell activePage={activePage} onNavigate={setActivePage}>
      {page}
    </AppShell>
  );
}
