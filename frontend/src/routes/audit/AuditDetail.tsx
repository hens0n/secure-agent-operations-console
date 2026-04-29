import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { api } from "@/api/client";

export function AuditDetail(): JSX.Element {
  const { taskId = "" } = useParams();
  const audit = useQuery({
    queryKey: ["audit", taskId],
    queryFn: () => api.getAudit(taskId),
  });

  if (audit.isLoading) return <p>Loading…</p>;
  if (audit.isError)
    return <p className="text-destructive">{(audit.error as Error).message}</p>;
  if (!audit.data) return <p>Not found.</p>;
  const a = audit.data;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost">
          <Link to="/audit">← Audit log</Link>
        </Button>
        <Badge>{a.status}</Badge>
        <span className="text-sm text-muted-foreground">submitted by {a.submitted_by}</span>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Task {a.task_id.slice(0, 8)}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          <p>
            <strong>Policy:</strong> {a.policy_id}
          </p>
          <p>
            <strong>Controls:</strong> {a.control_ids.join(", ")}
          </p>
          <p className="text-sm text-muted-foreground">
            Created at {new Date(a.created_at).toLocaleString()}
          </p>
        </CardContent>
      </Card>

      {a.run && (
        <Card>
          <CardHeader>
            <CardTitle>Run timing</CardTitle>
          </CardHeader>
          <CardContent className="text-sm space-y-1">
            <p>Status: {String((a.run as { status: string }).status)}</p>
            <p>
              Started:{" "}
              {(a.run as { started_at: string | null }).started_at
                ? new Date((a.run as { started_at: string }).started_at).toLocaleString()
                : "—"}
            </p>
            <p>
              Finished:{" "}
              {(a.run as { finished_at: string | null }).finished_at
                ? new Date((a.run as { finished_at: string }).finished_at).toLocaleString()
                : "—"}
            </p>
          </CardContent>
        </Card>
      )}

      {a.decision && (
        <Card>
          <CardHeader>
            <CardTitle>Decision</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            <p>
              <Badge>{a.decision.decision}</Badge> by <strong>{a.decision.decided_by}</strong>{" "}
              at {new Date(a.decision.decided_at).toLocaleString()}
            </p>
            {a.decision.comment && (
              <p>
                <strong>Comment:</strong> {a.decision.comment}
              </p>
            )}
            {a.decision.edited_markdown && (
              <div>
                <strong>Edited markdown:</strong>
                <pre className="mt-1 whitespace-pre-wrap text-xs">
                  {a.decision.edited_markdown}
                </pre>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {a.draft_markdown && (
        <Card>
          <CardHeader>
            <CardTitle>Compiled draft (original)</CardTitle>
          </CardHeader>
          <CardContent>
            <pre className="whitespace-pre-wrap text-sm">{a.draft_markdown}</pre>
          </CardContent>
        </Card>
      )}

      <Separator />

      {a.policy_events.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Run-level policy events</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm">
            {a.policy_events.map((ev, i) => (
              <div key={i} className="flex flex-wrap items-start gap-2">
                <Badge variant="destructive">{ev.kind}</Badge>
                <code className="text-xs flex-1 break-all">
                  {JSON.stringify(ev.detail)}
                </code>
                {ev.actor_role && (
                  <span className="text-xs text-muted-foreground">
                    {ev.actor_role}
                  </span>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Per-control transcripts</CardTitle>
        </CardHeader>
        <CardContent>
          <Accordion type="multiple" className="w-full">
            {a.control_runs.map((cr, i) => {
              const cast = cr as Record<string, unknown>;
              const controlId = String(cast.control_id);
              return (
                <AccordionItem key={i} value={controlId}>
                  <AccordionTrigger>
                    <span className="flex gap-2 items-center">
                      <Badge variant="outline">{controlId}</Badge>
                      <span>{String(cast.status)}</span>
                    </span>
                  </AccordionTrigger>
                  <AccordionContent>
                    <pre className="text-xs whitespace-pre-wrap">
                      {JSON.stringify(cr, null, 2)}
                    </pre>
                  </AccordionContent>
                </AccordionItem>
              );
            })}
          </Accordion>
        </CardContent>
      </Card>
    </div>
  );
}
