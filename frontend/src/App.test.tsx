import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { App } from "./App";

describe("App", () => {
  it("renders the title", () => {
    render(<App />);
    expect(screen.getByText("Secure Agent Operations Console")).toBeInTheDocument();
  });

  it("renders a shadcn Button", () => {
    render(<App />);
    expect(screen.getByRole("button", { name: /shadcn button works/i })).toBeInTheDocument();
  });
});
