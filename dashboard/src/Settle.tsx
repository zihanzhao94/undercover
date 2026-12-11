import { useEffect, useState } from "react";
import { api } from "./api";
import { money } from "./format";
import type { Claim, Handler } from "./types";

type OnChange = (claim: Claim) => void;

export function SignOffForm({
  claim,
  onChange,
}: Readonly<{ claim: Claim; onChange: OnChange }>) {
  const [handlers, setHandlers] = useState<Handler[]>([]);
  const [handlerId, setHandlerId] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void api.handlers().then(setHandlers);
  }, []);

  return (
    <form
      className="settle"
      onSubmit={(event) => {
        event.preventDefault();
        api
          .signOff(claim.claim_id, handlerId)
          .then(onChange, (failure: unknown) => {
            setError((failure as Error).message);
          });
      }}
    >
      <label htmlFor="handler">Handler</label>
      <select
        id="handler"
        value={handlerId}
        onChange={(event) => {
          setHandlerId(event.target.value);
        }}
      >
        <option value="" disabled>
          Choose a handler
        </option>
        {handlers.map((handler) => (
          <option key={handler.handler_id} value={handler.handler_id}>
            {handler.name}
          </option>
        ))}
      </select>
      <button type="submit" className="action" disabled={handlerId === ""}>
        Sign off
      </button>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}

export function PayButton({
  claim,
  amount,
  onChange,
}: Readonly<{ claim: Claim; amount: number; onChange: OnChange }>) {
  const [error, setError] = useState<string | null>(null);
  return (
    <div className="settle">
      <button
        type="button"
        className="action"
        onClick={() => {
          api.pay(claim.claim_id, amount).then(onChange, (failure: unknown) => {
            setError((failure as Error).message);
          });
        }}
      >
        Pay {money(amount)}
      </button>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
