import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/api/client";

function statusVariant(status: string): "default" | "secondary" | "destructive" {
  if (status === "rejected") return "destructive";
  if (status === "finalized") return "default";
  return "secondary";
}

export function AuditList(): JSX.Element {
  const list = useQuery({
    queryKey: ["audit", "list"],
    queryFn: api.listAudit,
    refetchInterval: 5000,
  });

  if (list.isLoading) return <p>Loading…</p>;
  if (list.isError)
    return <p className="text-destructive">{(list.error as Error).message}</p>;
  const items = list.data ?? [];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">Audit log</h2>
        <Button asChild variant="outline" size="sm">
          <Link to="/audit/events?kind=role_violation">View global events →</Link>
        </Button>
      </div>
      {items.length === 0 ? (
        <p className="text-muted-foreground">No tasks yet.</p>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Task</TableHead>
              <TableHead>Policy</TableHead>
              <TableHead>Controls</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Submitted by</TableHead>
              <TableHead>Decision</TableHead>
              <TableHead>Decided by</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((item) => (
              <TableRow key={item.task_id}>
                <TableCell>
                  <Link
                    to={`/audit/${item.task_id}`}
                    className="hover:underline font-mono text-xs"
                  >
                    {item.task_id.slice(0, 8)}
                  </Link>
                </TableCell>
                <TableCell>{item.policy_id}</TableCell>
                <TableCell>{item.control_ids.join(", ")}</TableCell>
                <TableCell>
                  <Badge variant={statusVariant(item.status)}>{item.status}</Badge>
                </TableCell>
                <TableCell>{item.submitted_by}</TableCell>
                <TableCell>{item.decision ?? "—"}</TableCell>
                <TableCell>{item.decided_by ?? "—"}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
