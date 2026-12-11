import { useEffect, useState } from "react";
import { api } from "./api";
import { date, label, money, STATES, VERDICTS } from "./format";
import { StateChip } from "./StateChip";
import type { ClaimSummary, Status } from "./types";

export const QUEUE_REFRESH_MS = 3000;

function Counts({ claims }: Readonly<{ claims: ClaimSummary[] }>) {
  const states = Object.keys(STATES) as Status[];
  return (
    <ul className="counts" aria-label="Claims by state">
      {states.map((status) => (
        <li key={status}>
          <span className="count">
            {claims.filter((claim) => claim.status === status).length}
          </span>
          <StateChip status={status} />
        </li>
      ))}
    </ul>
  );
}

function Row({
  claim,
  onOpen,
}: Readonly<{
  claim: ClaimSummary;
  onOpen: (claimId: string) => void;
}>) {
  return (
    <tr>
      <td>
        <button
          type="button"
          className="link mono"
          onClick={() => {
            onOpen(claim.claim_id);
          }}
        >
          {claim.claim_id}
        </button>
      </td>
      <td>{claim.customer_name}</td>
      <td>{label(claim.claim_type)}</td>
      <td className="mono">{date(claim.submitted_on)}</td>
      <td className="mono number">{money(claim.amount_claimed)}</td>
      <td>
        <StateChip status={claim.status} />
      </td>
      <td>
        {claim.decision && VERDICTS[claim.decision]}
        {claim.paid && ", paid"}
      </td>
      <td className="mono number">
        {claim.payout !== null && money(claim.payout)}
      </td>
    </tr>
  );
}

export function Queue({
  onOpen,
}: Readonly<{ onOpen: (claimId: string) => void }>) {
  const [claims, setClaims] = useState<ClaimSummary[] | null>(null);

  useEffect(() => {
    const load = () => {
      void api.claims().then(setClaims);
    };
    load();
    const timer = setInterval(load, QUEUE_REFRESH_MS);
    return () => {
      clearInterval(timer);
    };
  }, []);

  if (!claims) return <p className="muted">Loading the queue</p>;

  return (
    <section className="panel">
      <h1>Claims queue</h1>
      <Counts claims={claims} />
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Claim</th>
              <th scope="col">Customer</th>
              <th scope="col">Type</th>
              <th scope="col">Submitted</th>
              <th scope="col" className="number">
                Claimed
              </th>
              <th scope="col">State</th>
              <th scope="col">Decision</th>
              <th scope="col" className="number">
                Payout
              </th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <Row key={claim.claim_id} claim={claim} onOpen={onOpen} />
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
