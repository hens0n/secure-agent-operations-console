import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { api } from "@/api/client";

export function RejectDialog({ draftId }: { draftId: string }): JSX.Element {
  const [open, setOpen] = useState(false);
  const [comment, setComment] = useState("");
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const mut = useMutation({
    mutationFn: () => api.rejectDraft(draftId, comment),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["reviews"] });
      setOpen(false);
      navigate("/reviewer");
    },
  });

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="destructive">Reject</Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Reject draft</DialogTitle>
          <DialogDescription>
            Explain why this draft is rejected. The reason will be stored in the audit trail
            and shown to the operator.
          </DialogDescription>
        </DialogHeader>
        <Textarea
          rows={6}
          placeholder="Required: reason for rejection"
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
        <DialogFooter>
          <Button variant="ghost" onClick={() => setOpen(false)}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            onClick={() => mut.mutate()}
            disabled={comment.trim().length === 0 || mut.isPending}
          >
            {mut.isPending ? "Rejecting…" : "Reject"}
          </Button>
        </DialogFooter>
        {mut.isError && (
          <p className="text-destructive text-sm">{(mut.error as Error).message}</p>
        )}
      </DialogContent>
    </Dialog>
  );
}
