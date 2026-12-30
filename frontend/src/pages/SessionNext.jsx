import { useEffect, useState } from "react";

import { api } from "../api.js";
import { Button } from "../ui/index.js";
import { nextStep } from "./sessionStep.js";

// The one way forward at the end of a step (DECISIONS.md D-066). `fallback` shows when the session
// has no step for this screen or the request fails, and `skip` lists the kinds of step or the
// addresses to pass over. `variant` is for a screen that may already have its primary action. Once
// something was done today, closing the session is offered beside the focus step or beside what was
// only passed over, never beside a step of the warm-up, and it becomes the step itself only when
// nothing is left (D-069).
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
  if (!step) {
    if (!state?.studied_today) return fallback;
    // What was only passed over is still left, so nothing here says the day is done.
    if (nextStep(state)) {
      return (
        <>
          {fallback}
          <Button variant="tertiary" href="#/fechar">
            Fechar a sessão
          </Button>
        </>
      );
    }
    return (
      <>
        <p>Por hoje está bom.</p>
        <Button variant={variant} href="#/fechar" iconEnd="arrow-right">
          Fechar a sessão
        </Button>
      </>
    );
  }
  return (
    <>
      <p>Seguir: {step.note}</p>
      <Button variant={variant} href={step.href} iconEnd="arrow-right">
        {step.cta}
      </Button>
      {step.kind === "focus" && state.studied_today && (
        <Button variant="tertiary" href="#/fechar">
          Fechar a sessão
        </Button>
      )}
    </>
  );
}
