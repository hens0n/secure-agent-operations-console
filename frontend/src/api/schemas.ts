import { z } from "zod";

export const UserSchema = z.object({
  id: z.string(),
  username: z.string(),
  role: z.enum(["operator", "reviewer"]),
  display_name: z.string(),
});
export type User = z.infer<typeof UserSchema>;

export const CatalogSchema = z.object({
  policies: z.array(z.string()),
  control_families: z.array(z.string()),
});
export type Catalog = z.infer<typeof CatalogSchema>;

export const TaskSchema = z.object({
  id: z.string(),
  policy_id: z.string(),
  control_ids: z.array(z.string()),
  status: z.string(),
  submitted_by: z.string(),
  created_at: z.string(),
});
export type Task = z.infer<typeof TaskSchema>;

export const ControlRunSchema = z.object({
  control_id: z.string(),
  status: z.string(),
  iterations_used: z.number(),
  tokens_used: z.number(),
  has_note: z.boolean(),
  error: z.string().nullable(),
});
export type ControlRun = z.infer<typeof ControlRunSchema>;

export const TaskStatusSchema = TaskSchema.extend({
  control_runs: z.array(ControlRunSchema),
});
export type TaskStatus = z.infer<typeof TaskStatusSchema>;

export const QueueItemSchema = z.object({
  draft_id: z.string(),
  task_id: z.string(),
  policy_id: z.string(),
  control_ids: z.array(z.string()),
  status: z.string(),
  submitted_by: z.string(),
  created_at: z.string(),
});
export type QueueItem = z.infer<typeof QueueItemSchema>;

export const ToolCallSchema = z.object({
  tool_name: z.string(),
  args: z.record(z.string(), z.unknown()),
  result: z.record(z.string(), z.unknown()).nullable(),
  allowed: z.boolean(),
});
export const PolicyEventSchema = z.object({
  kind: z.string(),
  detail: z.record(z.string(), z.unknown()),
});
export const ControlRunDetailSchema = z.object({
  control_id: z.string(),
  status: z.string(),
  iterations_used: z.number(),
  tokens_used: z.number(),
  note: z.record(z.string(), z.unknown()).nullable(),
  transcript: z.record(z.string(), z.unknown()).nullable(),
  tool_calls: z.array(ToolCallSchema),
  policy_events: z.array(PolicyEventSchema),
  error: z.string().nullable(),
});
export const DraftDetailSchema = z.object({
  draft_id: z.string(),
  task_id: z.string(),
  policy_id: z.string(),
  control_ids: z.array(z.string()),
  status: z.string(),
  submitted_by: z.string(),
  compiled_markdown: z.string(),
  control_runs: z.array(ControlRunDetailSchema),
});
export type DraftDetail = z.infer<typeof DraftDetailSchema>;

export const ApproveOutSchema = z.object({
  draft_id: z.string(),
  decision: z.string(),
  decided_by: z.string(),
});

export const ApproveWithEditsRequestSchema = z.object({
  edited_markdown: z.string().min(1),
});
export type ApproveWithEditsRequest = z.infer<typeof ApproveWithEditsRequestSchema>;

export const RejectRequestSchema = z.object({
  comment: z.string().min(1),
});
export type RejectRequestPayload = z.infer<typeof RejectRequestSchema>;

export const SubmitTaskFormSchema = z.object({
  policy_id: z.string().min(1, "Pick a policy"),
  control_ids: z.array(z.string()).min(1, "Select at least one control"),
});
export type SubmitTaskForm = z.infer<typeof SubmitTaskFormSchema>;
