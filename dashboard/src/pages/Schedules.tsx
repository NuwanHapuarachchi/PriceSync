import { useState, type FormEvent } from "react";
import { formatDistanceToNow } from "date-fns";
import { Plus, Play, Trash2, CalendarClock } from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/page-header";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  useSchedules,
  useSkusRaw,
  useCreateSchedule,
  useUpdateSchedule,
  useDeleteSchedule,
  useRunScheduleNow,
} from "@/hooks/use-api";
import type { CrawlSchedule } from "@/lib/types";

const FREQ_PRESETS = [
  { label: "Every 15 minutes", type: "interval" as const, minutes: 15 },
  { label: "Every 30 minutes", type: "interval" as const, minutes: 30 },
  { label: "Every hour", type: "interval" as const, minutes: 60 },
  { label: "Every 6 hours", type: "interval" as const, minutes: 360 },
  { label: "Every 12 hours", type: "interval" as const, minutes: 720 },
  { label: "Every 24 hours", type: "interval" as const, minutes: 1440 },
  { label: "Daily at a set time…", type: "daily" as const, minutes: 0 },
];

function frequencyLabel(s: CrawlSchedule): string {
  if (s.frequency_type === "daily") return `Daily at ${s.time_of_day ?? "--:--"} UTC`;
  const m = s.interval_minutes ?? 0;
  if (m >= 1440 && m % 1440 === 0) return `Every ${m / 1440} day${m / 1440 > 1 ? "s" : ""}`;
  if (m >= 60 && m % 60 === 0) return `Every ${m / 60} hour${m / 60 > 1 ? "s" : ""}`;
  return `Every ${m} min`;
}

const selectClass =
  "h-9 w-full rounded-md border border-border bg-background px-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring";

export function Schedules() {
  const { data: schedules, isLoading, error } = useSchedules();
  const { data: skus } = useSkusRaw();
  const createSchedule = useCreateSchedule();
  const updateSchedule = useUpdateSchedule();
  const deleteSchedule = useDeleteSchedule();
  const runNow = useRunScheduleNow();

  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [scope, setScope] = useState(""); // "" = all SKUs
  const [freqIdx, setFreqIdx] = useState(3); // default "Every 6 hours"
  const [timeOfDay, setTimeOfDay] = useState("09:00");
  const [geo, setGeo] = useState("US");

  const preset = FREQ_PRESETS[freqIdx];

  function skuName(id: string | null): string {
    if (!id) return "All SKUs";
    const s = skus?.find((x) => x.sku_id === id);
    return s?.product_name || s?.internal_sku || "1 SKU";
  }

  function resetForm() {
    setName("");
    setScope("");
    setFreqIdx(3);
    setTimeOfDay("09:00");
    setGeo("US");
  }

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!name.trim()) {
      toast.error("Name is required");
      return;
    }
    createSchedule.mutate(
      {
        name: name.trim(),
        sku_id: scope || null,
        geo: geo.trim() || null,
        frequency_type: preset.type,
        interval_minutes: preset.type === "interval" ? preset.minutes : null,
        time_of_day: preset.type === "daily" ? timeOfDay : null,
        enabled: true,
      },
      {
        onSuccess: () => {
          toast.success("Schedule created");
          setOpen(false);
          resetForm();
        },
        onError: (err) => toast.error(err instanceof Error ? err.message : "Failed to create schedule"),
      },
    );
  }

  function handleDelete(s: CrawlSchedule) {
    if (!window.confirm(`Delete schedule "${s.name}"?`)) return;
    deleteSchedule.mutate(s.id, {
      onSuccess: () => toast.success("Schedule deleted"),
      onError: (err) => toast.error(err instanceof Error ? err.message : "Delete failed"),
    });
  }

  return (
    <div>
      <PageHeader
        title="Schedules"
        description="Recurring crawl jobs that run automatically."
        actions={
          <Button size="sm" onClick={() => setOpen(true)}>
            <Plus className="mr-1.5 h-3.5 w-3.5" /> New schedule
          </Button>
        }
      />

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>New crawl schedule</DialogTitle>
            <DialogDescription>Automatically crawl on a recurring cadence.</DialogDescription>
          </DialogHeader>
          <form onSubmit={submit} className="space-y-4">
            <div className="grid gap-2">
              <Label htmlFor="sched-name">Name</Label>
              <Input
                id="sched-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Daily electronics check"
              />
            </div>
            <div className="grid gap-2">
              <Label htmlFor="sched-scope">Apply to</Label>
              <select
                id="sched-scope"
                className={selectClass}
                value={scope}
                onChange={(e) => setScope(e.target.value)}
              >
                <option value="">All active SKUs</option>
                {(skus ?? []).map((s) => (
                  <option key={s.sku_id} value={s.sku_id}>
                    {s.product_name || s.internal_sku}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="grid gap-2">
                <Label htmlFor="sched-freq">Runs</Label>
                <select
                  id="sched-freq"
                  className={selectClass}
                  value={freqIdx}
                  onChange={(e) => setFreqIdx(Number(e.target.value))}
                >
                  {FREQ_PRESETS.map((p, i) => (
                    <option key={i} value={i}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </div>
              {preset.type === "daily" ? (
                <div className="grid gap-2">
                  <Label htmlFor="sched-time">Time (UTC)</Label>
                  <Input
                    id="sched-time"
                    type="time"
                    value={timeOfDay}
                    onChange={(e) => setTimeOfDay(e.target.value)}
                  />
                </div>
              ) : (
                <div className="grid gap-2">
                  <Label htmlFor="sched-geo">Country</Label>
                  <Input id="sched-geo" value={geo} onChange={(e) => setGeo(e.target.value)} placeholder="US" />
                </div>
              )}
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={createSchedule.isPending}>
                {createSchedule.isPending ? "Creating…" : "Create schedule"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <div className="space-y-4 p-6">
        {error ? (
          <Card className="p-8 text-center">
            <p className="text-sm text-destructive">Failed to load schedules: {error.message}</p>
          </Card>
        ) : isLoading ? (
          <Card className="p-4">
            <div className="space-y-3">
              {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-12 w-full" />)}
            </div>
          </Card>
        ) : (schedules ?? []).length === 0 ? (
          <Card className="p-10 text-center">
            <CalendarClock className="mx-auto mb-3 h-8 w-8 text-muted-foreground" />
            <p className="text-sm text-muted-foreground">
              No schedules yet. Create one to crawl automatically on a cadence.
            </p>
          </Card>
        ) : (
          <Card className="overflow-hidden p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-4 py-3 text-left font-medium">Name</th>
                    <th className="px-4 py-3 text-left font-medium">Applies to</th>
                    <th className="px-4 py-3 text-left font-medium">Cadence</th>
                    <th className="px-4 py-3 text-left font-medium">Next run</th>
                    <th className="px-4 py-3 text-left font-medium">Last run</th>
                    <th className="px-4 py-3 text-left font-medium">Enabled</th>
                    <th className="px-4 py-3 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {(schedules ?? []).map((s) => (
                    <tr key={s.id}>
                      <td className="px-4 py-3 font-medium">{s.name}</td>
                      <td className="px-4 py-3 text-muted-foreground">{skuName(s.sku_id)}</td>
                      <td className="px-4 py-3">{frequencyLabel(s)}</td>
                      <td className="px-4 py-3 text-xs text-muted-foreground">
                        {s.enabled && s.next_run_at
                          ? formatDistanceToNow(new Date(s.next_run_at), { addSuffix: true })
                          : "—"}
                      </td>
                      <td className="px-4 py-3 text-xs text-muted-foreground">
                        {s.last_run_at
                          ? formatDistanceToNow(new Date(s.last_run_at), { addSuffix: true })
                          : "never"}
                      </td>
                      <td className="px-4 py-3">
                        <Switch
                          checked={s.enabled}
                          onCheckedChange={(v) =>
                            updateSchedule.mutate({ id: s.id, payload: { enabled: v } })
                          }
                          aria-label={`Toggle ${s.name}`}
                        />
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-7 w-7"
                            aria-label="Run now"
                            disabled={runNow.isPending}
                            onClick={() => runNow.mutate(s.id)}
                          >
                            <Play className="h-3.5 w-3.5" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-7 w-7 text-muted-foreground hover:text-destructive"
                            aria-label="Delete"
                            onClick={() => handleDelete(s)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
