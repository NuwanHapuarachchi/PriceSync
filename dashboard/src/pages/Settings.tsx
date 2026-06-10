import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";

export function Settings() {
  return (
    <div>
      <PageHeader title="Settings" description="Account, integrations, and alert rules." />
      <div className="grid gap-6 p-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Workspace</CardTitle><CardDescription>Identity and defaults for this org.</CardDescription></CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-2"><Label>Workspace name</Label><Input defaultValue="TheByteForce" /></div>
            <div className="grid gap-2"><Label>Default currency</Label><Input defaultValue="USD" className="font-mono" /></div>
            <div className="grid gap-2"><Label>Default crawl frequency</Label><Input defaultValue="every 30 minutes" /></div>
            <Separator />
            <div className="flex items-center justify-between">
              <div><Label>Auto-promote on failure</Label><p className="text-xs text-muted-foreground mt-0.5">After 3 fails on T1, escalate to T2 automatically.</p></div>
              <Switch defaultChecked />
            </div>
            <div className="flex items-center justify-between">
              <div><Label>Cost-cap enforcement</Label><p className="text-xs text-muted-foreground mt-0.5">Pause Plan X when daily spend exceeds $400.</p></div>
              <Switch defaultChecked />
            </div>
            <div className="pt-2"><Button>Save changes</Button></div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Integrations</CardTitle><CardDescription>Connected services.</CardDescription></CardHeader>
          <CardContent className="space-y-3">
            {[
              ["Torch Labs Proxy", "Connected · 3 sub-accounts", true],
              ["AWS S3 evidence bucket", "pricesync-evidence-prod", true],
              ["Slack #pricing-alerts", "Connected", true],
              ["PagerDuty", "Not connected", false],
            ].map(([name, sub, ok]) => (
              <div key={name as string} className="flex items-center justify-between rounded-md border border-border p-3">
                <div>
                  <div className="text-sm font-medium">{name}</div>
                  <div className="text-xs text-muted-foreground">{sub}</div>
                </div>
                <span className={`h-2 w-2 rounded-full ${ok ? "bg-success" : "bg-muted-foreground"}`} />
              </div>
            ))}
          </CardContent>
        </Card>

        <Card className="lg:col-span-3 border-destructive/40">
          <CardHeader><CardTitle className="text-destructive">Danger zone</CardTitle><CardDescription>Irreversible workspace actions.</CardDescription></CardHeader>
          <CardContent className="flex items-center justify-between">
            <div><div className="text-sm font-medium">Delete workspace</div><div className="text-xs text-muted-foreground">Removes all SKUs, jobs, evidence, and ML artifacts.</div></div>
            <Button variant="destructive">Delete workspace</Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
