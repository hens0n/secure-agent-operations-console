import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/api/client";

export function Queue(): JSX.Element {
  const queue = useQuery({
    queryKey: ["reviews", "queue"],
    queryFn: api.listQueue,
    refetchInterval: 2000,
  });

  if (queue.isLoading) return <p>Loading…</p>;
  if (queue.isError)
    return <p className="text-destructive">{(queue.error as Error).message}</p>;
  const items = queue.data ?? [];

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">Review queue</h2>
      {items.length === 0 ? (
        <p className="text-muted-foreground">No drafts awaiting review.</p>
      ) : (
        <div className="grid gap-3">
          {items.map((q) => (
            <Card key={q.draft_id}>
              <CardHeader>
                <CardTitle className="text-base">
                  <Link to={`/reviewer/${q.draft_id}`} className="hover:underline">
                    {q.policy_id} — {q.control_ids.join(", ")}
                  </Link>
                </CardTitle>
              </CardHeader>
              <CardContent className="flex items-center gap-3 text-sm">
                <Badge>{q.status}</Badge>
                <span className="text-muted-foreground">
                  Submitted by {q.submitted_by} at {new Date(q.created_at).toLocaleString()}
                </span>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
