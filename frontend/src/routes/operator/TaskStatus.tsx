import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/api/client";

export function TaskStatus(): JSX.Element {
  const { taskId = "" } = useParams();
  const task = useQuery({
    queryKey: ["task", taskId],
    queryFn: () => api.getTask(taskId),
    refetchInterval: (q) => {
      const data = q.state.data;
      return data && (data.status === "awaiting_review" || data.status === "finalized")
        ? false
        : 1500;
    },
  });

  if (task.isLoading) return <p>Loading…</p>;
  if (task.isError) return <p className="text-destructive">{(task.error as Error).message}</p>;
  if (!task.data) return <p>Not found.</p>;
  const t = task.data;
  return (
    <Card className="max-w-2xl">
      <CardHeader>
        <CardTitle>Task {t.id.slice(0, 8)}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex gap-2 items-center">
          <Badge>{t.status}</Badge>
          <span className="text-sm text-muted-foreground">policy: {t.policy_id}</span>
        </div>
        <div>
          <h3 className="font-semibold mb-2">Controls</h3>
          <ul className="space-y-1">
            {t.control_runs.map((cr) => (
              <li key={cr.control_id} className="flex items-center gap-2">
                <Badge variant="outline">{cr.control_id}</Badge>
                <span>{cr.status}</span>
                <span className="text-sm text-muted-foreground">
                  iterations: {cr.iterations_used}, tokens: {cr.tokens_used}
                </span>
                {cr.error && <span className="text-destructive text-sm">{cr.error}</span>}
              </li>
            ))}
          </ul>
        </div>
        {t.status === "awaiting_review" && (
          <p className="text-sm">
            Draft is in the reviewer queue.{" "}
            <Link className="underline" to="/reviewer">
              Switch to a reviewer to act on it.
            </Link>
          </p>
        )}
        {t.status === "finalized" && (
          <p className="text-sm text-green-700">This task has been approved.</p>
        )}
        <Button asChild variant="ghost">
          <Link to="/operator">← Submit another</Link>
        </Button>
      </CardContent>
    </Card>
  );
}
