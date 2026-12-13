import "@testing-library/jest-dom/vitest";

import { configure } from "@testing-library/react";

// The first test also pays for loading the lazy page modules.
configure({ asyncUtilTimeout: 5000 });

// jsdom has no layout engine; Recharts only needs the observer to exist.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
