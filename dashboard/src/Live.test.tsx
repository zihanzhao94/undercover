import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { CLAIM_REFRESH_MS, ClaimView } from "./Claim";
import type { Claim, Status } from "./types";
import {
  approval,
  claim,
  claimRoutes,
  handlers,
  refuse,
  stubApi,
} from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function claimCalls(fetch: ReturnType<typeof stubApi>) {
  return fetch.mock.calls.filter(([path]) => path === "/api/claims/CLM-1001")
    .length;
}

it("shows the agent's steps", async () => {
  stubApi(claimRoutes(claim));
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(await screen.findByText("Started work")).toBeDefined();
  expect(screen.getByText("Read the claim")).toBeDefined();
});

it("says when there are no steps yet", async () => {
  stubApi({ ...claimRoutes(claim), "/api/claims/CLM-1001/steps": [] });
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(await screen.findByText("No steps yet.")).toBeDefined();
});

it("refreshes while the agent works and stops once it decides", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  let status: Status = "in_progress";
  const current = (): Claim =>
    status === "in_progress"
      ? { ...claim, status }
      : { ...claim, status, decision: approval };
  const fetch = stubApi({
    ...claimRoutes(claim),
    "/api/claims/CLM-1001": () => Response.json(current()),
  });
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  await screen.findByText("The agent is working on this claim.");
  expect(claimCalls(fetch)).toBe(1);

  status = "decided";
  vi.advanceTimersByTime(CLAIM_REFRESH_MS);
  expect(await screen.findByText("Approved")).toBeDefined();
  expect(claimCalls(fetch)).toBe(2);

  vi.advanceTimersByTime(CLAIM_REFRESH_MS * 4);
  expect(claimCalls(fetch)).toBe(2);
});

it("signs off a held payment, then pays it", async () => {
  const held: Claim = {
    ...claim,
    status: "waiting_for_signoff",
    decision: { ...approval, payout: 1300 },
  };
  const signedOff: Claim = {
    ...held,
    status: "decided",
    sign_off: {
      handler_id: "HND-01",
      name: "Dana Whitfield",
      signed_off_at: "2026-12-11T16:00:00+00:00",
    },
  };
  const paid: Claim = {
    ...signedOff,
    payment: { amount: 1300, paid_at: "2026-12-11T16:01:00+00:00" },
  };
  const fetch = stubApi({
    ...claimRoutes(held),
    "POST /api/claims/CLM-1001/sign-off": signedOff,
    "POST /api/claims/CLM-1001/payment": paid,
  });
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);

  const signOff = await screen.findByRole("button", { name: "Sign off" });
  expect(signOff).toHaveProperty("disabled", true);
  await screen.findByRole("option", { name: handlers[0]?.name });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(signOff);
  expect(await screen.findByText(/Signed off by Dana Whitfield/)).toBeDefined();
  expect(fetch).toHaveBeenCalledWith(
    "/api/claims/CLM-1001/sign-off",
    expect.objectContaining({ body: JSON.stringify({ handler_id: "HND-01" }) }),
  );

  fireEvent.click(screen.getByRole("button", { name: "Pay $1,300.00" }));
  expect(await screen.findByText(/^Paid/)).toBeDefined();
  expect(fetch).toHaveBeenCalledWith(
    "/api/claims/CLM-1001/payment",
    expect.objectContaining({ body: JSON.stringify({ amount: 1300 }) }),
  );
});

it("shows why a sign-off was refused", async () => {
  stubApi({
    ...claimRoutes({
      ...claim,
      status: "waiting_for_signoff",
      decision: { ...approval, payout: 1300 },
    }),
    "POST /api/claims/CLM-1001/sign-off": refuse(
      409,
      "CLM-1001 is not waiting for sign-off",
    ),
  });
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign off" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "CLM-1001 is not waiting for sign-off",
  );
});

it("shows why a payment was refused", async () => {
  stubApi({
    ...claimRoutes({ ...claim, status: "decided", decision: approval }),
    "POST /api/claims/CLM-1001/payment": refuse(
      409,
      "CLM-1001 has already been paid",
    ),
  });
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  fireEvent.click(await screen.findByRole("button", { name: "Pay $420.00" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "CLM-1001 has already been paid",
  );
});
