import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Controller, useForm } from "react-hook-form";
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
import { SubmitTaskFormSchema, type SubmitTaskForm } from "@/api/schemas";
import { useIdentity } from "@/identity/IdentityContext";

const KNOWN_CONTROLS = ["AC-2", "AC-3", "AC-6"];

export function SubmitTask(): JSX.Element {
  const { user } = useIdentity();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const catalog = useQuery({ queryKey: ["catalog"], queryFn: api.catalog });

  const form = useForm<SubmitTaskForm>({
    resolver: zodResolver(SubmitTaskFormSchema),
    defaultValues: { policy_id: "", control_ids: [] },
    mode: "onChange",
  });

  const submit = useMutation({
    mutationFn: (input: SubmitTaskForm) => api.submitTask(input.policy_id, input.control_ids),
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
  const selected = form.watch("control_ids");

  return (
    <Card className="max-w-2xl">
      <CardHeader>
        <CardTitle>Submit a control-mapping task</CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        <form
          className="space-y-6"
          onSubmit={form.handleSubmit((data) => submit.mutate(data))}
        >
          <div className="space-y-2">
            <Label htmlFor="policy">Policy</Label>
            <Controller
              control={form.control}
              name="policy_id"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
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
              )}
            />
            {form.formState.errors.policy_id && (
              <p className="text-destructive text-sm">
                {form.formState.errors.policy_id.message}
              </p>
            )}
          </div>

          <div className="space-y-2">
            <Label>Controls (NIST 800-53 AC family)</Label>
            <Controller
              control={form.control}
              name="control_ids"
              render={({ field }) => (
                <div className="flex flex-col gap-2">
                  {KNOWN_CONTROLS.map((cid) => (
                    <label key={cid} className="flex items-center gap-2 cursor-pointer">
                      <Checkbox
                        checked={field.value.includes(cid)}
                        onCheckedChange={(checked) => {
                          if (checked) field.onChange([...field.value, cid]);
                          else field.onChange(field.value.filter((c) => c !== cid));
                        }}
                      />
                      <span>{cid}</span>
                    </label>
                  ))}
                </div>
              )}
            />
            {form.formState.errors.control_ids && (
              <p className="text-destructive text-sm">
                {form.formState.errors.control_ids.message}
              </p>
            )}
          </div>

          <div className="flex items-center gap-3">
            <Button type="submit" disabled={!form.formState.isValid || submit.isPending}>
              {submit.isPending ? "Submitting…" : "Submit task"}
            </Button>
            {selected.length > 0 && (
              <Badge variant="secondary">{selected.length} control(s) selected</Badge>
            )}
            {submit.isError && (
              <span className="text-destructive text-sm">{(submit.error as Error).message}</span>
            )}
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
