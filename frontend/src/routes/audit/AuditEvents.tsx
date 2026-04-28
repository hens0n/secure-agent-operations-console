import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/api/client";

const KNOWN_KINDS = [
  "role_violation",
  "tool_blocked",
  "quota_exceeded",
  "injection_pattern_detected",
  "output_forbidden_language",
  "output_system_prompt_leak",
];

export function AuditEvents(): JSX.Element {
  const [params, setParams] = useSearchParams();
  const kind = params.get("kind") ?? undefined;
  const events = useQuery({
    queryKey: ["audit", "events", kind ?? "all"],
    queryFn: () => api.listAuditEvents(kind),
    refetchInterval: 5000,
  });

  if (events.isLoading) return <p>Loading…</p>;
  if (events.isError)
    return <p className="text-destructive">{(events.error as Error).message}</p>;
  const items = events.data ?? [];

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <Button asChild variant="ghost">
          <Link to="/audit">← Audit log</Link>
        </Button>
        <h2 className="text-xl font-semibold">Policy events</h2>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Filter</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          <Button
            variant={kind === undefined ? "default" : "outline"}
            size="sm"
            onClick={() => setParams({})}
          >
            All
          </Button>
          {KNOWN_KINDS.map((k) => (
            <Button
              key={k}
              variant={kind === k ? "default" : "outline"}
              size="sm"
              onClick={() => setParams({ kind: k })}
            >
              {k}
            </Button>
          ))}
        </CardContent>
      </Card>

      {items.length === 0 ? (
        <p className="text-muted-foreground">No events.</p>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>When</TableHead>
              <TableHead>Kind</TableHead>
              <TableHead>Actor</TableHead>
              <TableHead>Scope</TableHead>
              <TableHead>Detail</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((ev) => (
              <TableRow key={ev.id}>
                <TableCell className="text-xs whitespace-nowrap">
                  {new Date(ev.created_at).toLocaleString()}
                </TableCell>
                <TableCell>
                  <Badge variant="outline">{ev.kind}</Badge>
                </TableCell>
                <TableCell className="text-xs">
                  {ev.actor_role ? `${ev.actor_role}` : "—"}
                </TableCell>
                <TableCell className="text-xs">
                  {ev.run_id
                    ? `run ${ev.run_id.slice(0, 8)}`
                    : ev.control_run_id
                      ? `control_run ${ev.control_run_id.slice(0, 8)}`
                      : "global"}
                </TableCell>
                <TableCell>
                  <code className="text-xs">{JSON.stringify(ev.detail)}</code>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
