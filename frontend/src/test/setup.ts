import "@testing-library/jest-dom";

// jsdom does not implement ResizeObserver; Radix UI components (e.g. Select)
// require it. Provide a minimal stub so component tests can mount.
if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = class ResizeObserver {
    observe(): void {}
    unobserve(): void {}
    disconnect(): void {}
  } as unknown as typeof ResizeObserver;
}
