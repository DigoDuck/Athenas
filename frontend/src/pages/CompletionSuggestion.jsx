import { useEffect, useState } from "react";

import { api } from "../api.js";
import { Button, Callout, Stack, StateMessage } from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import { NextUpActions, notifyCountsChanged } from "./SubtopicHeader.jsx";

// The app suggests, Diogo decides (spec 4.4.2, DECISIONS.md D-024). The server owns the criteria,
// so this asks it each time it mounts; remount it with a new key after anything that may count.
export default function CompletionSuggestion({ subtopicId, onCompleted, variant }) {
  const [detail, setDetail] = useState(null);
  const [busy, setBusy] = useState(false);
  const [completed, setCompleted] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    // Optional help: if the check fails, the screen simply goes without it.
    api.get(`/api/subtopics/${subtopicId}/`).then(
      (s) => active && setDetail(s),
      () => {},
    );
    return () => {
      active = false;
    };
  }, [subtopicId]);

  async function complete() {
    setBusy(true);
    setError(null);
    try {
      const saved = await api.post(`/api/subtopics/${subtopicId}/complete/`);
      setCompleted(saved);
      notifyCountsChanged();
      onCompleted?.(saved);
    } catch (e) {
      setError(`Não foi possível concluir. ${e.message}`);
    }
    setBusy(false);
  }

  if (completed) {
    return (
      <div role="status">
        <StateMessage
          kind="success"
          title="Subtema concluído."
          action={
            <NextUpActions
              nextUp={completed.next_up}
              pendingCards={completed.pending_cards_count ?? 0}
              subtopicId={subtopicId}
            />
          }
        >
          Os cartões aprovados continuam na revisão. Se mudar de ideia, reabra na Biblioteca.
        </StateMessage>
      </div>
    );
  }
  if (!detail?.completion_suggested) return null;
  return (
    <Callout variant="info" title="Este subtema pode ser concluído">
      <Stack gap={3}>
        <p>
          Você leu todas as seções e tem uma tentativa certa ou parcial. Concluir encerra este ciclo
          de estudo; a decisão é sua.
        </p>
        <ActionError>{error}</ActionError>
        <div>
          <Button
            variant={variant}
            icon="check-circle"
            loading={busy}
            loadingLabel="Concluindo…"
            onClick={complete}
          >
            Concluir subtema
          </Button>
        </div>
      </Stack>
    </Callout>
  );
}
