import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, it, expect, beforeEach, vi } from "vitest";

import { IdentityProvider } from "@/identity/IdentityContext";
import { SubmitTask } from "./SubmitTask";

beforeEach(() => {
  global.fetch = vi.fn(async (input: RequestInfo | URL) => {
    const url = typeof input === "string" ? input : input.toString();
    if (url.endsWith("/api/identity/me")) {
      return new Response(
        JSON.stringify({ id: "u1", username: "alice", role: "operator", display_name: "Alice" }),
        { status: 200, headers: { "content-type": "application/json" } },
      );
    }
    if (url.endsWith("/api/identity/users")) {
      return new Response(JSON.stringify([]), { status: 200 });
    }
    if (url.endsWith("/api/tasks/catalog")) {
      return new Response(
        JSON.stringify({ policies: ["sample-access-management"], control_families: ["AC"] }),
        { status: 200, headers: { "content-type": "application/json" } },
      );
    }
    return new Response(null, { status: 404 });
  }) as typeof fetch;
});

function renderForm(): void {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <IdentityProvider>
        <MemoryRouter>
          <SubmitTask />
        </MemoryRouter>
      </IdentityProvider>
    </QueryClientProvider>,
  );
}

describe("SubmitTask", () => {
  it("renders the form when signed in as operator", async () => {
    renderForm();
    expect(await screen.findByText("Submit a control-mapping task")).toBeInTheDocument();
  });
});
