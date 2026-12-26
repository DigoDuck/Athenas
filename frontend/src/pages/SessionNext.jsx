import { useEffect, useState } from "react";

import { api } from "../api.js";
import { Button } from "../ui/index.js";
import { nextStep } from "./sessionStep.js";

// The one way forward at the end of a step (DECISIONS.md D-066). `fallback` shows when nothing is
// left or the request fails, and `skip` lists the kinds of step or the addresses to pass over.
// `variant` is for a screen that may already have its primary action.
export default function SessionNext({ fallback = null, skip, variant }) {
  // undefined while loading, null when there is no next step.
  const [state, setState] = useState();

  useEffect(() => {
    api.get("/api/session/").then(setState, () => setState(null));
  }, []);

  if (state === undefined) {
    return (
      <>
        <p>Vendo o próximo passo…</p>
        <Button variant={variant} loading loadingLabel="Carregando…">
          Continuar leitura
        </Button>
      </>
    );
  }
  const step = state && nextStep(state, skip);
  if (!step) return fallback;
  return (
    <>
      <p>Seguir: {step.note}</p>
      <Button variant={variant} href={step.href} iconEnd="arrow-right">
        {step.cta}
      </Button>
    </>
  );
}
