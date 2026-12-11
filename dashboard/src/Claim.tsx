import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { DecisionPanel } from "./Decision";
import { date, label, money } from "./format";
import { CustomerPanel, PolicyPanel } from "./Record";
import { StateChip } from "./StateChip";
import { Steps } from "./Steps";
import type { Claim, Customer, Policy, Step } from "./types";

export const CLAIM_REFRESH_MS = 1500;

function Items({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel" aria-labelledby="items-heading">
      <h2 id="items-heading">Items claimed</h2>
      <table>
        <thead>
          <tr>
            <th scope="col">Item</th>
            <th scope="col">Category</th>
            <th scope="col" className="number">
              Amount
            </th>
          </tr>
        </thead>
        <tbody>
          {claim.items.map((item) => (
            <tr key={item.description}>
              <td>{item.description}</td>
              <td>{label(item.category)}</td>
              <td className="mono number">{money(item.amount)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" colSpan={2}>
              Total claimed
            </th>
            <td className="mono number">{money(claim.amount_claimed)}</td>
          </tr>
        </tfoot>
      </table>
    </section>
  );
}

function Documents({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <section className="panel" aria-labelledby="documents-heading">
      <h2 id="documents-heading">Documents</h2>
      {claim.documents.map((document) => (
        <details key={document.name} className="document">
          <summary>
            {document.name}{" "}
            <span className="muted">{label(document.type)}</span>
          </summary>
          <p>{document.content}</p>
        </details>
      ))}
    </section>
  );
}

function Heading({ claim }: Readonly<{ claim: Claim }>) {
  return (
    <header className="claim-heading">
      <div className="title-row">
        <h1>
          <span className="mono">{claim.claim_id}</span>{" "}
          {label(claim.claim_type)}
        </h1>
        <StateChip status={claim.status} />
      </div>
      <p className="summary">{claim.summary}</p>
      <dl className="facts inline">
        <dt>Customer</dt>
        <dd>{claim.customer_name}</dd>
        <dt>Incident</dt>
        <dd>
          <span className="mono">{date(claim.incident_date)}</span>,{" "}
          {claim.incident_location}
        </dd>
        <dt>Submitted</dt>
        <dd className="mono">{date(claim.submitted_on)}</dd>
        <dt>Claimed</dt>
        <dd className="mono">{money(claim.amount_claimed)}</dd>
      </dl>
    </header>
  );
}

export function ClaimView({
  claimId,
  onBack,
}: Readonly<{
  claimId: string;
  onBack: () => void;
}>) {
  const [claim, setClaim] = useState<Claim | null>(null);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [steps, setSteps] = useState<Step[]>([]);

  const load = useCallback(() => {
    void Promise.all([api.claim(claimId), api.steps(claimId)]).then(
      ([found, trail]) => {
        setClaim(found);
        setSteps(trail);
      },
    );
  }, [claimId]);

  useEffect(() => {
    load();
    void api.policy(claimId).then(setPolicy);
    void api.customer(claimId).then(setCustomer);
  }, [claimId, load]);

  const live = claim?.status === "waiting" || claim?.status === "in_progress";
  useEffect(() => {
    if (!live) return;
    const timer = setInterval(load, CLAIM_REFRESH_MS);
    return () => {
      clearInterval(timer);
    };
  }, [live, load]);

  return (
    <>
      <button type="button" className="back" onClick={onBack}>
        Back to the queue
      </button>
      {claim ? (
        <>
          <Heading claim={claim} />
          <div className="claim-grid">
            <div className="stack">
              <section className="panel" aria-labelledby="story-heading">
                <h2 id="story-heading">In the customer&apos;s words</h2>
                <blockquote className="story">{claim.story}</blockquote>
              </section>
              <Items claim={claim} />
              <Documents claim={claim} />
            </div>
            <div className="stack">
              <DecisionPanel claim={claim} onChange={setClaim} />
              <Steps steps={steps} />
              {policy && <PolicyPanel policy={policy} />}
              {customer && <CustomerPanel customer={customer} />}
            </div>
          </div>
        </>
      ) : (
        <p className="muted">Loading {claimId}</p>
      )}
    </>
  );
}
