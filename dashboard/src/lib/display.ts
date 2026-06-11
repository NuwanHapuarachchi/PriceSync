import type { AlertSeverity, SkuStatus } from "./types";

export function statusColor(s: SkuStatus) {
  return {
    healthy: "bg-success/15 text-success border-success/30",
    undercut: "bg-destructive/15 text-destructive border-destructive/30",
    stale: "bg-warning/20 text-warning-foreground border-warning/40",
    paused: "bg-muted text-muted-foreground border-border",
  }[s];
}

export function severityColor(s: AlertSeverity) {
  return {
    critical: "bg-destructive/15 text-destructive border-destructive/30",
    warning: "bg-warning/20 text-warning-foreground border-warning/40",
    info: "bg-info/15 text-info border-info/30",
  }[s];
}
