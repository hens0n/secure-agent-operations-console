import { z } from "zod";

import {
  ApproveOutSchema,
  AuditDetailSchema,
  AuditEventSchema,
  AuditListItemSchema,
  CatalogSchema,
  DraftDetailSchema,
  QueueItemSchema,
  TaskSchema,
  TaskStatusSchema,
} from "./schemas";

class ApiError extends Error {
  constructor(public readonly status: number, public readonly detail: string) {
    super(`API ${status}: ${detail}`);
  }
}

async function request<T>(
  path: string,
  init: RequestInit | undefined,
  schema: z.ZodSchema<T>,
): Promise<T> {
  const res = await fetch(path, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = (body as { detail?: string }).detail ?? detail;
    } catch {
      // ignore
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return schema.parse(await res.json());
}

export { ApiError };

export const api = {
  catalog: () => request("/api/tasks/catalog", undefined, CatalogSchema),

  submitTask: (policy_id: string, control_ids: string[]) =>
    request(
      "/api/tasks",
      { method: "POST", body: JSON.stringify({ policy_id, control_ids }) },
      TaskSchema,
    ),

  getTask: (id: string) => request(`/api/tasks/${id}`, undefined, TaskStatusSchema),

  listQueue: () => request("/api/reviews", undefined, z.array(QueueItemSchema)),

  getDraft: (id: string) => request(`/api/reviews/${id}`, undefined, DraftDetailSchema),

  approveDraft: (id: string) =>
    request(`/api/reviews/${id}/approve`, { method: "POST" }, ApproveOutSchema),

  approveDraftWithEdits: (id: string, edited_markdown: string) =>
    request(
      `/api/reviews/${id}/approve_with_edits`,
      { method: "POST", body: JSON.stringify({ edited_markdown }) },
      ApproveOutSchema,
    ),

  rejectDraft: (id: string, comment: string) =>
    request(
      `/api/reviews/${id}/reject`,
      { method: "POST", body: JSON.stringify({ comment }) },
      ApproveOutSchema,
    ),

  listAudit: () => request("/api/audit", undefined, z.array(AuditListItemSchema)),
  listAuditEvents: (kind?: string) =>
    request(
      kind ? `/api/audit/events?kind=${encodeURIComponent(kind)}` : "/api/audit/events",
      undefined,
      z.array(AuditEventSchema),
    ),
  getAudit: (id: string) => request(`/api/audit/${id}`, undefined, AuditDetailSchema),
};
