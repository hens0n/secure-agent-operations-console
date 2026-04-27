import { describe, it, expect, beforeEach, vi } from "vitest";
import { api, ApiError } from "./client";

describe("api client", () => {
  beforeEach(() => {
    global.fetch = vi.fn() as typeof fetch;
  });

  it("parses a Catalog response", async () => {
    (global.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce(
      new Response(
        JSON.stringify({ policies: ["sample"], control_families: ["AC"] }),
        { status: 200, headers: { "content-type": "application/json" } },
      ),
    );
    const c = await api.catalog();
    expect(c.policies).toEqual(["sample"]);
  });

  it("throws ApiError with detail on 403", async () => {
    (global.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "nope" }), {
        status: 403,
        headers: { "content-type": "application/json" },
      }),
    );
    await expect(api.catalog()).rejects.toBeInstanceOf(ApiError);
  });

  it("rejects when the response shape is wrong (Zod)", async () => {
    (global.fetch as ReturnType<typeof vi.fn>).mockResolvedValueOnce(
      new Response(JSON.stringify({ wrong: "shape" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    await expect(api.catalog()).rejects.toBeTruthy();
  });
});
