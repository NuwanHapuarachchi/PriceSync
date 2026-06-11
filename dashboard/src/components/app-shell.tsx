import { Outlet } from "react-router-dom";
import { useEffect, useState, type ReactNode } from "react";
import { Bell, Moon, Search, Sun } from "lucide-react";
import { SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { AppSidebar } from "@/components/app-sidebar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { useHealth } from "@/hooks/use-api";

function ThemeToggle() {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    const stored = localStorage.getItem("ps-theme");
    const initial = stored ? stored === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    setDark(initial);
    document.documentElement.classList.toggle("dark", initial);
  }, []);
  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={() => {
        const next = !dark;
        setDark(next);
        document.documentElement.classList.toggle("dark", next);
        localStorage.setItem("ps-theme", next ? "dark" : "light");
      }}
      aria-label="Toggle theme"
    >
      {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </Button>
  );
}

export function AppShell({ children }: { children?: ReactNode }) {
  // F-3 fix: drive the status badge from the real health endpoint
  const { data: health, isError } = useHealth();
  const isHealthy = health?.status === "ok" && !isError;
  const envLabel = health?.environment ?? "connecting…";

  return (
    <SidebarProvider>
      <div className="flex min-h-screen w-full bg-background">
        <AppSidebar />
        <div className="flex flex-1 flex-col min-w-0">
          <header className="sticky top-0 z-30 flex h-14 items-center gap-2 border-b border-border bg-background/80 px-3 backdrop-blur supports-[backdrop-filter]:bg-background/60">
            <SidebarTrigger />
            <Separator orientation="vertical" className="h-5" />
            <div className="relative hidden md:flex flex-1 max-w-md">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                placeholder="Search SKUs, jobs, alerts…"
                className="h-9 pl-8 bg-muted/40 border-transparent focus-visible:bg-background"
              />
              <kbd className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 hidden md:inline-flex h-5 select-none items-center gap-1 rounded border border-border bg-muted px-1.5 font-mono text-[10px] text-muted-foreground">
                ⌘K
              </kbd>
            </div>
            <div className="flex-1 md:hidden" />
            <div className="flex items-center gap-1.5">
              {/* F-3 fix: live health status badge instead of hardcoded "production" */}
              <Badge variant="outline" className="hidden sm:inline-flex gap-1 font-mono text-[10px]">
                <span className={`h-1.5 w-1.5 rounded-full ${isHealthy ? "bg-success" : "bg-destructive"}`} />
                {envLabel}
              </Badge>
              <ThemeToggle />
              <Button variant="ghost" size="icon" className="relative" aria-label="Alerts">
                <Bell className="h-4 w-4" />
                <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-destructive ring-2 ring-background" />
              </Button>
            </div>
          </header>
          <main className="flex-1 min-w-0">
            {children ?? <Outlet />}
          </main>
        </div>
      </div>
    </SidebarProvider>
  );
}

