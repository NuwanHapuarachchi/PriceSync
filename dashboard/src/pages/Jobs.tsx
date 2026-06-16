import { useState } from "react";
import { formatDistanceToNow } from "date-fns";
import { Play, Clipboard, Check, RefreshCw, Loader2 } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { useRecentJobs, useTriggerCrawl } from "@/hooks/use-api";

function JobIdCell({ jobId }: { jobId: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(jobId);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="flex items-center gap-2 font-mono text-xs">
      <span title={jobId} className="select-all">{jobId.slice(0, 8)}...</span>
      <button
        onClick={handleCopy}
        className="text-muted-foreground hover:text-foreground transition-colors p-0.5 rounded hover:bg-muted"
        title="Copy Job ID"
      >
        {copied ? (
          <Check className="h-3.5 w-3.5 text-emerald-500" />
        ) : (
          <Clipboard className="h-3.5 w-3.5" />
        )}
      </button>
    </div>
  );
}

function getStatusBadge(status: string) {
  switch (status) {
    case "completed":
      return (
        <Badge className="bg-emerald-500/10 text-emerald-500 border-emerald-500/20 hover:bg-emerald-500/15" variant="outline">
          Completed
        </Badge>
      );
    case "in_progress":
      return (
        <Badge className="bg-amber-500/10 text-amber-500 border-amber-500/20 hover:bg-amber-500/15 animate-pulse" variant="outline">
          In Progress
        </Badge>
      );
    case "enqueued":
      return (
        <Badge className="bg-blue-500/10 text-blue-500 border-blue-500/20 hover:bg-blue-500/15" variant="outline">
          Enqueued
        </Badge>
      );
    case "failed":
      return (
        <Badge variant="destructive">
          Failed
        </Badge>
      );
    default:
      return (
        <Badge variant="outline" className="capitalize">
          {status.replace("_", " ")}
        </Badge>
      );
  }
}

export function Jobs() {
  const { data: jobs, isLoading, error, refetch, isRefetching } = useRecentJobs();
  const triggerMutation = useTriggerCrawl();

  const handleTriggerAll = () => {
    triggerMutation.mutate({ all_active: true });
  };

  return (
    <div>
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between pr-6">
        <PageHeader
          title="Crawl Jobs"
          description="Live progress and run history of SKU competitor price crawls."
        />
        <div className="flex items-center gap-2 px-6 pb-4 sm:p-0">
          <Button
            variant="outline"
            size="icon"
            onClick={() => refetch()}
            disabled={isLoading || isRefetching}
            title="Refresh list"
          >
            <RefreshCw className={`h-4 w-4 ${isRefetching ? "animate-spin" : ""}`} />
          </Button>
          <Button
            onClick={handleTriggerAll}
            disabled={triggerMutation.isPending}
            className="flex items-center gap-2 cursor-pointer"
          >
            {triggerMutation.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            Run Crawl (All Active)
          </Button>
        </div>
      </div>

      <div className="p-6">
        <Card>
          <CardHeader>
            <CardTitle>Recent Job History</CardTitle>
            <CardDescription>
              Showing the latest crawl jobs. Page auto-polls active jobs every 5 seconds.
            </CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {isLoading ? (
              <div className="space-y-3 p-6">
                {Array.from({ length: 5 }).map((_, i) => (
                  <Skeleton key={i} className="h-12 w-full" />
                ))}
              </div>
            ) : error ? (
              <div className="p-6 text-sm text-destructive">
                Failed to load jobs: {error instanceof Error ? error.message : String(error)}
              </div>
            ) : !jobs || jobs.length === 0 ? (
              <div className="p-8 text-center text-sm text-muted-foreground">
                No crawl jobs found. Click the button above to trigger a new crawl.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-muted/40 text-xs uppercase tracking-wider text-muted-foreground border-b border-border">
                    <tr>
                      <th className="px-6 py-4 text-left font-medium">Job ID</th>
                      <th className="px-6 py-4 text-left font-medium">Status</th>
                      <th className="px-6 py-4 text-left font-medium">Triggered</th>
                      <th className="px-6 py-4 text-left font-medium">Tasks Progress</th>
                      <th className="px-6 py-4 text-left font-medium w-48">Progress Bar</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {jobs.map((job) => {
                      const percent =
                        job.tasks_enqueued > 0
                          ? Math.round((job.tasks_done / job.tasks_enqueued) * 100)
                          : 0;

                      return (
                        <tr key={job.job_id} className="hover:bg-muted/30 transition-colors">
                          <td className="px-6 py-4">
                            <JobIdCell jobId={job.job_id} />
                          </td>
                          <td className="px-6 py-4">
                            {getStatusBadge(job.status)}
                          </td>
                          <td className="px-6 py-4 text-xs text-muted-foreground" title={job.created_at ? new Date(job.created_at * 1000).toLocaleString() : undefined}>
                            {job.created_at
                              ? formatDistanceToNow(new Date(job.created_at * 1000), { addSuffix: true })
                              : "—"}
                          </td>
                          <td className="px-6 py-4 font-mono text-xs">
                            <span className="font-semibold text-foreground">{job.tasks_done}</span>
                            <span className="text-muted-foreground"> / {job.tasks_enqueued} tasks done</span>
                          </td>
                          <td className="px-6 py-4">
                            <div className="flex items-center gap-2">
                              <Progress value={percent} className="h-2 flex-1" />
                              <span className="font-mono text-xs w-10 text-right">{percent}%</span>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

