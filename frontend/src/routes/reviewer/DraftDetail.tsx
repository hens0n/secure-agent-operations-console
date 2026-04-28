import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";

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
import { useIdentity } from "@/identity/IdentityContext";

import { EditDialog } from "./EditDialog";
import { RejectDialog } from "./RejectDialog";

export function DraftDetail(): JSX.Element {
  const { draftId = "" } = useParams();
  const { user } = useIdentity();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const draft = useQuery({
    queryKey: ["reviews", draftId],
    queryFn: () => api.getDraft(draftId),
  });

  const approve = useMutation({
    mutationFn: () => api.approveDraft(draftId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["reviews"] });
      navigate("/reviewer");
    },
  });

  if (draft.isLoading) return <p>Loading…</p>;
  if (draft.isError)
    return <p className="text-destructive">{(draft.error as Error).message}</p>;
  if (!draft.data) return <p>Not found.</p>;
  const d = draft.data;
  const canApprove = user?.role === "reviewer" && d.status === "awaiting_review";

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost">
          <Link to="/reviewer">← Queue</Link>
        </Button>
        <Badge>{d.status}</Badge>
        <span className="text-sm text-muted-foreground">submitted by {d.submitted_by}</span>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Compiled draft</CardTitle>
        </CardHeader>
        <CardContent>
          <pre className="whitespace-pre-wrap text-sm">{d.compiled_markdown}</pre>
        </CardContent>
      </Card>

      <Separator />

      <Card>
        <CardHeader>
          <CardTitle>Per-control transcripts</CardTitle>
        </CardHeader>
        <CardContent>
          <Accordion type="multiple" className="w-full">
            {d.control_runs.map((cr) => (
              <AccordionItem key={cr.control_id} value={cr.control_id}>
                <AccordionTrigger>
                  <span className="flex gap-2 items-center">
                    <Badge variant="outline">{cr.control_id}</Badge>
                    <span>{cr.status}</span>
                    <span className="text-xs text-muted-foreground">
                      ({cr.iterations_used} iters, {cr.tokens_used} tokens)
                    </span>
                  </span>
                </AccordionTrigger>
                <AccordionContent>
                  {cr.error && (
                    <p className="text-destructive text-sm">Error: {cr.error}</p>
                  )}
                  <h4 className="font-semibold mt-3 mb-1">Tool calls</h4>
                  <ul className="text-xs space-y-1">
                    {cr.tool_calls.map((tc, i) => (
                      <li key={i}>
                        <code>{tc.tool_name}</code>{" "}
                        {tc.allowed ? (
                          <Badge variant="secondary">allowed</Badge>
                        ) : (
                          <Badge variant="destructive">blocked</Badge>
                        )}{" "}
                        — args: <code>{JSON.stringify(tc.args)}</code>
                      </li>
                    ))}
                  </ul>
                  {cr.policy_events.length > 0 && (
                    <>
                      <h4 className="font-semibold mt-3 mb-1">Policy events</h4>
                      <ul className="text-xs">
                        {cr.policy_events.map((pe, i) => (
                          <li key={i}>
                            <Badge variant="destructive">{pe.kind}</Badge>{" "}
                            <code>{JSON.stringify(pe.detail)}</code>
                          </li>
                        ))}
                      </ul>
                    </>
                  )}
                  {cr.note && (
                    <>
                      <h4 className="font-semibold mt-3 mb-1">Structured note</h4>
                      <pre className="text-xs whitespace-pre-wrap">
                        {JSON.stringify(cr.note, null, 2)}
                      </pre>
                    </>
                  )}
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </CardContent>
      </Card>

      {canApprove ? (
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => approve.mutate()} disabled={approve.isPending}>
            {approve.isPending ? "Approving…" : "Approve"}
          </Button>
          <EditDialog draftId={draftId} initialMarkdown={d.compiled_markdown} />
          <RejectDialog draftId={draftId} />
          {approve.isError && (
            <span className="text-destructive text-sm">
              {(approve.error as Error).message}
            </span>
          )}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">
          {user?.role !== "reviewer"
            ? "Switch to a reviewer to act on this draft."
            : "This draft is no longer awaiting review."}
        </p>
      )}
    </div>
  );
}
