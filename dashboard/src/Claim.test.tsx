import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ClaimView } from "./Claim";
import {
  approval,
  claim,
  claimRoutes,
  customer,
  policy,
  stubApi,
} from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows a waiting claim in full", async () => {
  stubApi(claimRoutes(claim));
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(await screen.findByText(claim.story)).toBeDefined();
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "CLM-1001 Trip delay",
  );
  expect(screen.getAllByText("Waiting")).toHaveLength(1);
  expect(screen.getByText("Airport hotel, one night")).toBeDefined();
  expect(screen.getByText("Total claimed")).toBeDefined();
  expect(screen.getByText("Meridian Air cancellation notice")).toBeDefined();
  expect(screen.getByText("Waiting for the agent.")).toBeDefined();
  expect(await screen.findByText("UnderCover Premium")).toBeDefined();
  expect(screen.getByText("$800.00 after 6 hours")).toBeDefined();
  expect(
    screen.getByText("$50.00 on baggage and emergency medical"),
  ).toBeDefined();
  expect(await screen.findByText("CLM-0412")).toBeDefined();
});

it("shows a decided claim with its reason and section", async () => {
  stubApi(
    claimRoutes({
      ...claim,
      status: "decided",
      decision: approval,
      payment: { amount: 420, paid_at: "2026-12-11T15:56:30+00:00" },
    }),
  );
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(await screen.findByText("Approved")).toBeDefined();
  expect(screen.getAllByText("$420.00").length).toBeGreaterThan(1);
  expect(screen.getByText(approval.reason)).toBeDefined();
  expect(screen.getByText("Section 3: Trip Delay")).toBeDefined();
  expect(screen.getByText(approval.policy_section.text)).toBeDefined();
  expect(screen.getByText(/^Paid/).textContent).toBe(
    "Paid $420.00 on Dec 11, 2026",
  );
});

it("says the payment is held for sign-off", async () => {
  stubApi(
    claimRoutes({
      ...claim,
      status: "waiting_for_signoff",
      decision: { ...approval, payout: 1300 },
    }),
  );
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(
    await screen.findByText(
      "The payment of $1,300.00 is held until a handler signs off.",
    ),
  ).toBeDefined();
});

it("shows who signed off", async () => {
  stubApi(
    claimRoutes({
      ...claim,
      status: "decided",
      decision: { ...approval, payout: 1300 },
      sign_off: {
        handler_id: "HND-01",
        name: "Dana Whitfield",
        signed_off_at: "2026-12-11T16:00:00+00:00",
      },
    }),
  );
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(await screen.findByText(/Signed off by Dana Whitfield/)).toBeDefined();
});

it("shows a declined claim with no settlement", async () => {
  stubApi(
    claimRoutes({
      ...claim,
      status: "decided",
      decision: { ...approval, decision: "decline", payout: 0 },
    }),
  );
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(await screen.findByText("Declined")).toBeDefined();
  expect(screen.queryByText(/held until/)).toBeNull();
});

it("says when the agent is working", async () => {
  stubApi(claimRoutes({ ...claim, status: "in_progress" }));
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(
    await screen.findByText("The agent is working on this claim."),
  ).toBeDefined();
});

it("shows add-ons and a customer with no earlier claims", async () => {
  stubApi({
    ...claimRoutes(claim),
    "/api/claims/CLM-1001/policy": {
      ...policy,
      add_ons: [
        {
          add_on: "electronics_plus",
          name: "Electronics Plus",
          effect:
            "Raises the per-item limit for electronics to the amount below.",
          electronics_per_item_limit: 1200,
        },
      ],
    },
    "/api/claims/CLM-1001/customer": { ...customer, previous_claims: [] },
  });
  render(<ClaimView claimId="CLM-1001" onBack={vi.fn()} />);
  expect(await screen.findByText(/\$1,200\.00 per item/)).toBeDefined();
  expect(await screen.findByText("No earlier claims.")).toBeDefined();
});

it("goes back to the queue", async () => {
  stubApi(claimRoutes(claim));
  const onBack = vi.fn();
  render(<ClaimView claimId="CLM-1001" onBack={onBack} />);
  await screen.findByText(claim.story);
  fireEvent.click(screen.getByRole("button", { name: "Back to the queue" }));
  expect(onBack).toHaveBeenCalled();
});
