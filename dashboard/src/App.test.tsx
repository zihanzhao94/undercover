import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { claim, claimRoutes, stubApi, summary } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("opens a claim from the queue and goes back", async () => {
  stubApi({ "/api/claims": [summary], ...claimRoutes(claim) });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "CLM-1001" }));
  expect(await screen.findByText(claim.story)).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: "Back to the queue" }));
  expect(
    await screen.findByRole("heading", { name: "Claims queue" }),
  ).toBeDefined();
});
