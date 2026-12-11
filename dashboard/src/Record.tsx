import { date, label, money } from "./format";
import type { Customer, Plan, Policy } from "./types";

function limits(plan: Plan): [string, string][] {
  const deductibleOn = plan.deductible_applies_to
    .map((benefit) => label(benefit).toLowerCase())
    .join(" and ");
  return [
    ["Trip cancellation and interruption", money(plan.trip_cancellation_max)],
    [
      "Trip delay",
      `${money(plan.trip_delay_max)} after ${String(plan.trip_delay_waiting_hours)} hours`,
    ],
    [
      "Baggage delay",
      `${money(plan.baggage_delay_max)} after ${String(plan.baggage_delay_waiting_hours)} hours`,
    ],
    ["Baggage and personal effects", money(plan.baggage_max)],
    ["Per-item limit", money(plan.per_item_limit)],
    ["Passport and travel documents", money(plan.passport_max)],
    ["Emergency medical", money(plan.emergency_medical_max)],
    ["Deductible", `${money(plan.deductible)} on ${deductibleOn}`],
  ];
}

export function PolicyPanel({ policy }: Readonly<{ policy: Policy }>) {
  const { trip } = policy;
  return (
    <section className="panel" aria-labelledby="policy-heading">
      <h2 id="policy-heading">
        Policy <span className="mono">{policy.policy_id}</span>
      </h2>
      <p className="lead">{policy.plan.name}</p>
      <dl className="facts">
        <dt>Trip</dt>
        <dd>{trip.destination}</dd>
        <dt>Dates</dt>
        <dd className="mono">
          {date(trip.departs_on)} to {date(trip.returns_on)}
        </dd>
        <dt>Trip cost</dt>
        <dd className="mono">{money(trip.trip_cost)}</dd>
        <dt>Travelers</dt>
        <dd>{policy.travelers.join(", ")}</dd>
        <dt>Bought</dt>
        <dd>
          <span className="mono">{date(policy.purchased_on)}</span>, through{" "}
          {policy.sold_through}
        </dd>
        <dt>Add-ons</dt>
        <dd>
          {policy.add_ons.length === 0
            ? "None"
            : policy.add_ons.map((addOn) => addOn.name).join(", ")}
        </dd>
      </dl>
      {policy.add_ons.map((addOn) => (
        <p key={addOn.add_on} className="note">
          {addOn.name}: {addOn.effect}
          {addOn.electronics_per_item_limit !== null &&
            ` ${money(addOn.electronics_per_item_limit)} per item.`}
        </p>
      ))}
      <h3>Plan limits</h3>
      <table className="limits">
        <tbody>
          {limits(policy.plan).map(([benefit, limit]) => (
            <tr key={benefit}>
              <th scope="row">{benefit}</th>
              <td className="mono number">{limit}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export function CustomerPanel({ customer }: Readonly<{ customer: Customer }>) {
  return (
    <section className="panel" aria-labelledby="customer-heading">
      <h2 id="customer-heading">Customer</h2>
      <p className="lead">{customer.name}</p>
      <p className="muted">
        Customer since{" "}
        <span className="mono">{date(customer.customer_since)}</span>
      </p>
      <h3>Earlier claims</h3>
      {customer.previous_claims.length === 0 ? (
        <p className="muted">No earlier claims.</p>
      ) : (
        <ul className="earlier">
          {customer.previous_claims.map((earlier) => (
            <li key={earlier.claim_id}>
              <span className="mono">{earlier.claim_id}</span>{" "}
              <span className="muted">
                filed <span className="mono">{date(earlier.filed_on)}</span>
              </span>
              <br />
              {label(earlier.claim_type)}: {earlier.summary}.{" "}
              {label(earlier.outcome)}, paid{" "}
              <span className="mono">{money(earlier.amount_paid)}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
