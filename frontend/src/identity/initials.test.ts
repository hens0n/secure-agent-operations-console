import { describe, expect, it } from "vitest";

import { initials } from "./initials";

describe("initials", () => {
  it("strips non-letters before taking first char", () => {
    expect(initials("Alice (Operator)")).toBe("A");
    expect(initials("Bob (Operator)")).toBe("B");
  });

  it("uses up to two initials for multi-word names", () => {
    expect(initials("Alice Wonderland")).toBe("AW");
    expect(initials("Carol J. Smith")).toBe("CS");
  });

  it("returns empty string for unusable input", () => {
    expect(initials("")).toBe("");
    expect(initials("()()")).toBe("");
  });
});
