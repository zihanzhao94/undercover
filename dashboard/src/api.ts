import type {
  Claim,
  ClaimSummary,
  Customer,
  Handler,
  Instructions,
  Policy,
  Step,
} from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    const { detail } = (await response.json()) as { detail: string };
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

function post<T>(path: string, body: object): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const api = {
  claims: () => request<ClaimSummary[]>("/api/claims"),
  claim: (claimId: string) => request<Claim>(`/api/claims/${claimId}`),
  policy: (claimId: string) => request<Policy>(`/api/claims/${claimId}/policy`),
  customer: (claimId: string) =>
    request<Customer>(`/api/claims/${claimId}/customer`),
  steps: (claimId: string) => request<Step[]>(`/api/claims/${claimId}/steps`),
  instructions: () => request<Instructions>("/api/instructions"),
  handlers: () => request<Handler[]>("/api/handlers"),
  signOff: (claimId: string, handlerId: string) =>
    post<Claim>(`/api/claims/${claimId}/sign-off`, { handler_id: handlerId }),
  pay: (claimId: string, amount: number) =>
    post<Claim>(`/api/claims/${claimId}/payment`, { amount }),
};
