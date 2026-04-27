import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { api } from "@/api/client";
import { useIdentity } from "@/identity/IdentityContext";

const KNOWN_CONTROLS = ["AC-2", "AC-3", "AC-6"];

export function SubmitTask(): JSX.Element {
  const { user } = useIdentity();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const catalog = useQuery({ queryKey: ["catalog"], queryFn: api.catalog });

  const [policyId, setPolicyId] = useState<string>("");
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const submit = useMutation({
    mutationFn: (input: { policy_id: string; control_ids: string[] }) =>
      api.submitTask(input.policy_id, input.control_ids),
    onSuccess: async (task) => {
      await queryClient.invalidateQueries({ queryKey: ["tasks"] });
      navigate(`/operator/tasks/${task.id}`);
    },
  });

  if (!user) return <p>Sign in as an operator to submit tasks.</p>;
  if (user.role !== "operator") {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Operator only</CardTitle>
        </CardHeader>
        <CardContent>
          <p>You are signed in as a {user.role}. Switch to an operator account to submit tasks.</p>
        </CardContent>
      </Card>
    );
  }

  const policies = catalog.data?.policies ?? [];

  const toggleControl = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const canSubmit = policyId !== "" && selected.size > 0 && !submit.isPending;

  return (
    <Card className="max-w-2xl">
      <CardHeader>
        <CardTitle>Submit a control-mapping task</CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="space-y-2">
          <Label htmlFor="policy">Policy</Label>
          <Select value={policyId} onValueChange={setPolicyId}>
            <SelectTrigger id="policy">
              <SelectValue placeholder="Select a policy…" />
            </SelectTrigger>
            <SelectContent>
              {policies.map((p) => (
                <SelectItem key={p} value={p}>
                  {p}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-2">
          <Label>Controls (NIST 800-53 AC family)</Label>
          <div className="flex flex-col gap-2">
            {KNOWN_CONTROLS.map((cid) => (
              <label key={cid} className="flex items-center gap-2 cursor-pointer">
                <Checkbox
                  checked={selected.has(cid)}
                  onCheckedChange={() => toggleControl(cid)}
                />
                <span>{cid}</span>
              </label>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-3">
          <Button
            disabled={!canSubmit}
            onClick={() =>
              submit.mutate({ policy_id: policyId, control_ids: Array.from(selected) })
            }
          >
            {submit.isPending ? "Submitting…" : "Submit task"}
          </Button>
          {selected.size > 0 && (
            <Badge variant="secondary">{selected.size} control(s) selected</Badge>
          )}
          {submit.isError && (
            <span className="text-destructive text-sm">{(submit.error as Error).message}</span>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
