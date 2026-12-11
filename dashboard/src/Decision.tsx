import { date, money, VERDICTS } from "./format";
import { PayButton, SignOffForm } from "./Settle";
import type { Claim, Decision } from "./types";

function Verdict({ decision }: Readonly<{ decision: Decision }>) {
  const { policy_section: section } = decision;
  return (
    <>
      <p className="verdict">
        <span className={`chip verdict-${decision.decision}`}>
          {VERDICTS[decision.decision]}
        </span>
        <span className="mono payout">{money(decision.payout)}</span>
      </p>
      <p>{decision.reason}</p>
      <figure className="wording">
        <figcaption>
          Section {section.number}: {section.title}
        </figcaption>
        <blockquote>{section.text}</blockquote>
      </figure>
    </>
  );
}

function Settlement({
  claim,
  onChange,
}: Readonly<{ claim: Claim; onChange: (claim: Claim) => void }>) {
  const { decision, sign_off: signOff, payment } = claim;
  if (decision?.decision !== "approve") return null;
  return (
    <div className="settlement">
      {claim.status === "waiting_for_signoff" && (
        <>
          <p className="held">
            The payment of {money(decision.payout)} is held until a handler
            signs off.
          </p>
          <SignOffForm claim={claim} onChange={onChange} />
        </>
      )}
      {signOff && (
        <p>
          Signed off by {signOff.name} on{" "}
          <span className="mono">
            {date(signOff.signed_off_at.slice(0, 10))}
          </span>
        </p>
      )}
      {payment ? (
        <p>
          Paid <span className="mono">{money(payment.amount)}</span> on{" "}
          <span className="mono">{date(payment.paid_at.slice(0, 10))}</span>
        </p>
      ) : (
        claim.status === "decided" && (
          <PayButton
            claim={claim}
            amount={decision.payout}
            onChange={onChange}
          />
        )
      )}
    </div>
  );
}

export function DecisionPanel({
  claim,
  onChange,
}: Readonly<{ claim: Claim; onChange: (claim: Claim) => void }>) {
  return (
    <section className="panel" aria-labelledby="decision-heading">
      <h2 id="decision-heading">Decision</h2>
      {claim.status === "waiting" && (
        <p className="muted">Waiting for the agent.</p>
      )}
      {claim.status === "in_progress" && (
        <p className="muted">The agent is working on this claim.</p>
      )}
      {claim.decision && <Verdict decision={claim.decision} />}
      <Settlement claim={claim} onChange={onChange} />
    </section>
  );
}
