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

export function EditDialog({
  draftId,
  initialMarkdown,
}: {
  draftId: string;
  initialMarkdown: string;
}): JSX.Element {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState(initialMarkdown);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const mut = useMutation({
    mutationFn: () => api.approveDraftWithEdits(draftId, text),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["reviews"] });
      setOpen(false);
      navigate("/reviewer");
    },
  });

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline">Approve with edits</Button>
      </DialogTrigger>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>Approve with edits</DialogTitle>
          <DialogDescription>
            Edit the compiled draft below. The original is preserved in the audit trail.
          </DialogDescription>
        </DialogHeader>
        <Textarea
          rows={20}
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="font-mono text-sm"
        />
        <DialogFooter>
          <Button variant="ghost" onClick={() => setOpen(false)}>
            Cancel
          </Button>
          <Button
            onClick={() => mut.mutate()}
            disabled={text.trim().length === 0 || mut.isPending}
          >
            {mut.isPending ? "Saving…" : "Save and approve"}
          </Button>
        </DialogFooter>
        {mut.isError && (
          <p className="text-destructive text-sm">{(mut.error as Error).message}</p>
        )}
      </DialogContent>
    </Dialog>
  );
}
