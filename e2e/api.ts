import type { APIRequestContext } from "@playwright/test";

export async function decide(
  request: APIRequestContext,
  claimId: string,
  decision: {
    decision: string;
    payout: number;
    reason: string;
    section: number;
  },
) {
  await request.post(`/api/claims/${claimId}/start`, {
    data: { thread_id: "e2e" },
  });
  return request.post(`/api/claims/${claimId}/decision`, {
    data: {
      decision: decision.decision,
      payout: decision.payout,
      reason: decision.reason,
      policy_section: decision.section,
    },
  });
}
