import { render, screen } from "@testing-library/react";
import { describe, it, expect, beforeEach, vi } from "vitest";
import { App } from "./App";

beforeEach(() => {
  global.fetch = vi.fn(async (input: RequestInfo | URL) => {
    const url = typeof input === "string" ? input : input.toString();
    if (url.endsWith("/api/identity/me")) return new Response(null, { status: 401 });
    if (url.endsWith("/api/identity/users")) return new Response(JSON.stringify([]), { status: 200 });
    return new Response(null, { status: 404 });
  }) as typeof fetch;
});

describe("App shell", () => {
  it("shows the header title", async () => {
    render(<App />);
    expect(await screen.findByText("Secure Agent Operations Console")).toBeInTheDocument();
  });

  it("invites the user to choose a user when not signed in", async () => {
    render(<App />);
    expect(
      await screen.findByText(/choose a user from the menu in the upper right to begin/i),
    ).toBeInTheDocument();
  });

  it("renders Operator, Reviewer, and Audit nav links", async () => {
    render(<App />);
    expect(await screen.findByRole("link", { name: "Operator" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Reviewer" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Audit" })).toBeInTheDocument();
  });
});
