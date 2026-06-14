import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function Jobs() {
  return (
    <div>
      <PageHeader
        title="Crawl Jobs"
        description="Run status appears after the backend exposes a recent-job index."
      />
      <div className="p-6">
        <Card>
          <CardHeader>
            <CardTitle>No job history endpoint yet</CardTitle>
            <CardDescription>
              Crawl triggers return a job id and the app polls that id to refresh data when it completes.
            </CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">
            Add a Redis-backed recent jobs index before showing queue depth, workers, or run history here.
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
