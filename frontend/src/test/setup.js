import "@testing-library/jest-dom/vitest";

// Stub canvas 2D context cleanly for jsdom unit tests
if (typeof HTMLCanvasElement !== "undefined") {
  HTMLCanvasElement.prototype.getContext = () => null;
}
