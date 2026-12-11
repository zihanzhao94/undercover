import { vi } from "vitest";
import type {
  Claim,
  ClaimSummary,
  Customer,
  Decision,
  Handler,
  Policy,
  Step,
} from "./types";

export function refuse(status: number, detail: string): () => Response {
  return () => Response.json({ detail }, { status });
}

export function stubApi(routes: Record<string, unknown>) {
  const fetch = vi.fn((path: string, init?: RequestInit) => {
    const key = init?.method === "POST" ? `POST ${path}` : path;
    const route = routes[key];
    if (route === undefined) {
      return Promise.reject(new Error(`No route for ${key}`));
    }
    if (typeof route === "function") {
      return Promise.resolve((route as () => Response)());
    }
    return Promise.resolve(Response.json(route));
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

export const summary: ClaimSummary = {
  claim_id: "CLM-1001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  summary: "Flight home canceled by the airline, rebooked the next morning",
  submitted_on: "2026-06-24",
  amount_claimed: 420,
  status: "waiting",
  decision: null,
  payout: null,
  paid: false,
};

export const claim: Claim = {
  claim_id: "CLM-1001",
  policy_id: "POL-2001",
  customer_id: "CUS-3001",
  customer_name: "Maya Patel",
  claim_type: "trip_delay",
  submitted_on: "2026-06-24",
  incident_date: "2026-06-18",
  incident_location: "Rome, Italy",
  summary: "Flight home canceled by the airline, rebooked the next morning",
  story: "My flight home from Rome on June 18 was canceled by Meridian Air.",
  items: [
    {
      description: "Airport hotel, one night",
      category: "accommodation",
      amount: 245,
    },
    { description: "Dinner and breakfast", category: "meals", amount: 95 },
    { description: "Taxis", category: "transport", amount: 80 },
  ],
  amount_claimed: 420,
  documents: [
    {
      name: "Meridian Air cancellation notice",
      type: "carrier_report",
      content: "Flight MA 611 was canceled because of crew availability.",
    },
    { name: "Hotel receipt", type: "receipt", content: "One night, $245.00." },
  ],
  status: "waiting",
  thread_id: null,
  decision: null,
  sign_off: null,
  payment: null,
};

export const approval: Decision = {
  decision: "approve",
  payout: 420,
  reason:
    "The flight was canceled for a crew problem and the delay was 19 hours.",
  policy_section: {
    number: 3,
    title: "Trip Delay",
    text: "We pay when your carrier delays you for at least your plan's waiting period.",
  },
  decided_at: "2026-12-11T15:56:19+00:00",
};

export const policy: Policy = {
  policy_id: "POL-2001",
  plan: {
    plan: "premium",
    name: "UnderCover Premium",
    trip_cancellation_max: 5000,
    trip_delay_waiting_hours: 6,
    trip_delay_max: 800,
    baggage_delay_waiting_hours: 12,
    baggage_delay_max: 300,
    baggage_max: 1500,
    per_item_limit: 300,
    passport_max: 250,
    emergency_medical_max: 100000,
    deductible: 50,
    deductible_applies_to: ["baggage", "emergency_medical"],
  },
  add_ons: [],
  purchased_on: "2026-04-22",
  sold_through: "Meridian Air checkout",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
  status: "active",
};

export const customer: Customer = {
  customer_id: "CUS-3001",
  name: "Maya Patel",
  customer_since: "2023-04-11",
  previous_claims: [
    {
      claim_id: "CLM-0412",
      filed_on: "2024-08-19",
      incident_date: "2024-08-09",
      claim_type: "baggage_delay",
      summary: "Checked bag arrived 30 hours late in Lisbon",
      outcome: "approved",
      amount_paid: 140,
    },
  ],
};

export const steps: Step[] = [
  { number: 1, at: "2026-12-11T15:56:19+00:00", detail: "Started work" },
  { number: 2, at: "2026-12-11T15:56:21+00:00", detail: "Read the claim" },
];

export const handlers: Handler[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
  },
  { handler_id: "HND-02", name: "Marcus Oyelaran", role: "Claims Handler" },
];

export function claimRoutes(found: Claim): Record<string, unknown> {
  return {
    [`/api/claims/${found.claim_id}`]: found,
    [`/api/claims/${found.claim_id}/policy`]: policy,
    [`/api/claims/${found.claim_id}/customer`]: customer,
    [`/api/claims/${found.claim_id}/steps`]: steps,
    "/api/handlers": handlers,
  };
}
