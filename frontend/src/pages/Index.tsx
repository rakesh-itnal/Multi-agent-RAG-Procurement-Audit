import { useState } from "react";
import { KeyRound, Upload, MessageSquare, ShieldCheck, Monitor } from "lucide-react";
import ApiKeyDialog from "@/components/ApiKeyDialog";
import DocumentUploadTab from "@/components/DocumentUploadTab";
import RagQATab from "@/components/RagQATab";
import AuditTab from "@/components/AuditTab";
import SystemStatusTab from "@/components/SystemStatusTab";
import { Button } from "@/components/ui/button";
import { useAppMode } from "@/hooks/use-app-mode";
import { useGeminiKey } from "@/lib/geminiKey";

const TABS = [
  
  { id: "qa", label: "RAG Q&A", shortLabel: "Q&A", icon: MessageSquare },
  { id: "audit", label: "Procurement Audit", shortLabel: "Audit", icon: ShieldCheck },
  { id: "upload", label: "Index Documents", shortLabel: "Documents", icon: Upload },
  { id: "status", label: "System Status", shortLabel: "Status", icon: Monitor },
  
] as const;

type TabId = (typeof TABS)[number]["id"];

const Index = () => {
  const [activeTab, setActiveTab] = useState<TabId>("upload");
  const [keyDialogOpen, setKeyDialogOpen] = useState(false);
  const isPublic = useAppMode() === "public";
  const hasKey = !!useGeminiKey();

  return (
    <div className="min-h-screen bg-background md:flex">
      {isPublic && <ApiKeyDialog open={keyDialogOpen} onOpenChange={setKeyDialogOpen} />}

      {/* Phone: top bar (the sidebar below is for wider screens) */}
      <header className="md:hidden sticky top-0 z-20 flex items-center justify-between gap-3 border-b border-border bg-card px-4 py-3">
        <h1 className="text-base font-bold font-heading text-foreground">Meridian AI</h1>
        {isPublic && (
          <Button variant="outline" size="sm" onClick={() => setKeyDialogOpen(true)}>
            <KeyRound /> {hasKey ? "Key added" : "Add key"}
          </Button>
        )}
      </header>

      {/* Sidebar */}
      <aside className="hidden md:flex w-[260px] shrink-0 border-r border-border bg-card/60 backdrop-blur flex-col">
        {/* Logo */}
        <div className="px-5 pt-6 pb-5">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-primary to-accent flex items-center justify-center text-base font-extrabold text-primary-foreground shrink-0 font-heading shadow-lg shadow-primary/20">
              M
            </div>
            <div>
              <h1 className="text-sm font-bold font-heading text-foreground tracking-tight leading-tight">
                Meridian AI
              </h1>
              <p className="text-[10px] text-muted-foreground leading-tight">
                Procurement Intelligence
              </p>
            </div>
          </div>
        </div>

        {/* Section label */}
        <div className="px-5 pt-2 pb-2">
          <span className="text-[10px] font-semibold uppercase tracking-widest text-muted-foreground/60">Platform</span>
        </div>

        {/* Nav */}
        <nav className="flex-1 px-3 space-y-0.5">
          {TABS.map((tab) => {
            const isActive = activeTab === tab.id;
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`group w-full flex items-center gap-3.5 px-4 py-3.5 rounded-lg text-sm font-medium transition-all relative
                  ${isActive
                    ? "bg-primary/10 text-primary font-semibold"
                    : "text-muted-foreground hover:text-foreground hover:bg-muted/50"
                  }`}
              >
                {isActive && (
                  <span className="absolute left-0 top-1/2 -translate-y-1/2 w-[3px] h-6 rounded-r-full bg-primary" />
                )}
                <span className={`flex items-center justify-center w-9 h-9 rounded-lg transition-colors
                  ${isActive ? "bg-primary/15" : "bg-muted/50 group-hover:bg-muted"}`}>
                  <Icon className="w-[18px] h-[18px] shrink-0" />
                </span>
                {tab.label}
              </button>
            );
          })}
        </nav>

        {isPublic && (
          <div className="px-3 pb-3">
            <Button variant="outline" className="w-full justify-start" onClick={() => setKeyDialogOpen(true)}>
              <KeyRound /> {hasKey ? "Gemini key added" : "Add Gemini key"}
            </Button>
          </div>
        )}

        {/* Footer */}
        <div className="p-4 border-t border-border/50 mx-3 mb-2">
          <p className="text-[10px] text-muted-foreground/50 text-center tracking-wide">Aldermoor Industries · Hamburg (fictional demo company)</p>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 md:overflow-auto pb-20 md:pb-0">
        <div className="max-w-6xl mx-auto px-4 py-5 md:px-8 md:py-8">
          {isPublic && !hasKey && (
            <div className="mb-6 flex flex-wrap items-center justify-between gap-4 rounded-lg border border-primary/30 bg-primary/5 p-4">
              <p className="text-sm text-foreground">
                Add your own Gemini API key to start. It is free from Google and stays in this browser.
              </p>
              <Button size="sm" onClick={() => setKeyDialogOpen(true)}>Add Gemini key</Button>
            </div>
          )}
          {activeTab === "upload" && <DocumentUploadTab />}
          {activeTab === "qa" && <RagQATab />}
          {activeTab === "audit" && <AuditTab />}
          {activeTab === "status" && <SystemStatusTab />}
        </div>
      </main>

      {/* Phone: bottom tabs */}
      <nav
        aria-label="Pages"
        className="md:hidden fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-border bg-card pb-[env(safe-area-inset-bottom)]"
      >
        {TABS.map(({ id, shortLabel, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id)}
            aria-current={activeTab === id ? "page" : undefined}
            className={`flex min-h-14 flex-col items-center justify-center gap-1 text-xs font-medium
              ${activeTab === id ? "text-primary" : "text-muted-foreground"}`}
          >
            <Icon className="h-5 w-5" />
            {shortLabel}
          </button>
        ))}
      </nav>
    </div>
  );
};

export default Index;
