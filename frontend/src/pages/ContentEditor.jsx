import { useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import {
  Badge,
  Button,
  Callout,
  calloutBody,
  GeneratedByBadge,
  Inline,
  List,
  ListRow,
  Markdown,
  Stack,
  StateMessage,
  TextArea,
} from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import { notifyCountsChanged } from "./SubtopicHeader.jsx";
import "./content.css";

// Paste the subtopic's Markdown, see what the import will make of it, then save (spec 4.2.1).
// Saving needs a preview of the exact text in the field, so nothing is saved unseen.
// It is a list item: the Library opens it right under the subtopic's row. The Library keeps the
// unsaved text (`draft`, `onDraft`), so closing the editor, opening another row or reloading never
// loses it. The draft keeps the saved text it started from (`base`): if the saved text changed
// since, in another tab or by theme.py, the save answers 409 instead of overwriting it (D-039).
export default function ContentEditor({ subtopic, draft, onDraft, onClose }) {
  const url = `/api/subtopics/${subtopic.id}/content/`;
  const [markdown, setMarkdown] = useState(draft?.text ?? "");
  // The saved text this editor started from: null when there was none, undefined until known.
  // A draft whose base was never known counts as having seen nothing, so it never adopts newer text.
  const [base, setBase] = useState(draft ? (draft.base ?? null) : undefined);
  const [loadError, setLoadError] = useState(null);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(null);
  // Origin of the saved text, which the pending cards come from.
  const [generatedBy, setGeneratedBy] = useState("");
  // Bumped after a save so the pending cards are fetched again.
  const [version, setVersion] = useState(0);

  const panel = useRef(null);
  useEffect(() => panel.current?.focus(), []);

  useEffect(() => {
    let active = true;
    api.get(url).then(
      // A draft, or text typed before the saved version arrives, wins over the saved version.
      (content) => {
        if (!active) return;
        setMarkdown((current) => current || content.raw_markdown);
        setBase((known) => (known === undefined ? content.raw_markdown : known));
        setGeneratedBy(content.generated_by);
      },
      (e) => {
        if (!active) return;
        if (e.status === 404) setBase((known) => (known === undefined ? null : known));
        else setLoadError(e.message);
      },
    );
    return () => {
      active = false;
    };
  }, [url]);

  function edit(value) {
    setMarkdown(value);
    setPreview(null);
    setSaved(null);
    onDraft({ text: value, base });
  }

  async function act(kind, request) {
    setBusy(kind);
    setError(null);
    try {
      await request();
    } catch (e) {
      if (e.status === 409 && e.data?.raw_markdown !== undefined) {
        // The text stays; saving again now is a deliberate overwrite of the newer version. The
        // stored draft keeps its old base, so closing and coming back later warns again.
        setBase(e.data.raw_markdown);
      }
      setError(e.message);
    }
    setBusy(null);
  }

  const showPreview = () =>
    act("preview", async () =>
      setPreview(await api.post(`${url}preview/`, { markdown })),
    );

  const save = () =>
    act("save", async () => {
      const content = await api.put(url, { markdown, base: base ?? null });
      setBase(content.raw_markdown);
      setSaved(content.state);
      setGeneratedBy(content.generated_by);
      onDraft(undefined);
      setVersion((v) => v + 1);
    });

  const canSave = preview && preview.errors.length === 0 && markdown.trim();

  return (
    <li
      className="library-drawer"
      ref={panel}
      tabIndex={-1}
      aria-labelledby="conteudo-subtema"
      onKeyDown={(e) => e.key === "Escape" && onClose()}
    >
      <Stack gap={6}>
        <h4 id="conteudo-subtema">Conteúdo de {subtopic.name}</h4>
        {loadError && (
          <StateMessage
            kind="error"
            title="Não foi possível carregar o conteúdo salvo."
          >
            {loadError}
          </StateMessage>
        )}
        <TextArea
          label="Markdown do subtema"
          help="Cole o arquivo inteiro, com o frontmatter. Depois pré-visualize para poder salvar."
          rows={14}
          status={draft !== undefined && !saved ? "Ainda não salvo." : undefined}
          value={markdown}
          // The save clears the draft, so text typed while it runs would be lost.
          readOnly={busy === "save"}
          onChange={(e) => edit(e.target.value)}
          spellCheck={false}
        />
        <Inline justify="between">
          <Inline>
            <Button
              variant="secondary"
              icon="file-text"
              loading={busy === "preview"}
              loadingLabel="Lendo…"
              // A preview during the save would unlock the field, and the save clears its draft.
              disabled={!markdown.trim() || busy === "save"}
              onClick={showPreview}
            >
              Pré-visualizar
            </Button>
            <Button
              icon="check"
              loading={busy === "save"}
              disabled={!canSave || busy === "preview"}
              onClick={save}
            >
              Salvar
            </Button>
          </Inline>
          <Button variant="tertiary" onClick={onClose}>
            Fechar
          </Button>
        </Inline>
        <ActionError>
          {error &&
            `Não foi possível concluir. Seu texto continua aqui. ${error}`}
        </ActionError>
        {saved && (
          <p className="ui-field__status" role="status">
            {saved === "ready"
              ? "Conteúdo salvo e pronto para estudo."
              : "Conteúdo salvo como rascunho."}
          </p>
        )}
        {preview && <Preview preview={preview} />}
        <CardApproval
          subtopicId={subtopic.id}
          version={version}
          generatedBy={generatedBy}
        />
      </Stack>
    </li>
  );
}

function Preview({ preview }) {
  const {
    state,
    generated_by,
    errors,
    warnings,
    blocks,
    questions,
    cards,
    callouts,
  } = preview;
  return (
    <Stack as="section" gap={5} aria-labelledby="previa">
      <Inline justify="between">
        <h5 id="previa">Prévia</h5>
        <Inline gap={2}>
          {generated_by && <GeneratedByBadge by={generated_by} />}
          {state === "ready" ? (
            <Badge tone="success" icon="check-circle">
              Pronto
            </Badge>
          ) : (
            <Badge icon="file-text">Rascunho</Badge>
          )}
        </Inline>
      </Inline>
      {state === "draft" && (
        <p className="t-meta">
          Fica pronto com uma Ideia central preenchida e ao menos uma pergunta
          com resposta de referência. Dá para salvar como rascunho assim mesmo.
        </p>
      )}
      {errors.length > 0 && (
        <StateMessage kind="error" title="Corrija antes de salvar.">
          {errors.join(" ")}
        </StateMessage>
      )}
      {warnings.length > 0 && (
        <Callout variant="info" title="Avisos">
          <ul>
            {warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </Callout>
      )}
      <PreviewList title="Blocos" empty="Nenhum bloco.">
        {blocks.map((b, i) => (
          <ListRow
            key={i}
            title={b.heading || "Texto antes do primeiro título"}
            meta={
              b.kind === "extra"
                ? "Bloco extra, mantido na posição original"
                : undefined
            }
          />
        ))}
      </PreviewList>
      <PreviewList title="Perguntas" empty="Nenhuma pergunta em Prática.">
        {questions.map((q, i) => (
          <ListRow
            key={i}
            title={`${q.label}: ${q.prompt}`}
            meta={[
              q.reference_answer
                ? "Com resposta de referência"
                : "Sem resposta de referência, não conta para pronto",
              q.hints?.length > 0 && `${q.hints.length} ${q.hints.length === 1 ? "dica" : "dicas"}`,
            ]
              .filter(Boolean)
              .join(" · ")}
          />
        ))}
      </PreviewList>
      <PreviewList
        title="Cartões"
        empty="Nenhum cartão em Flashcards."
        note="Cartões novos entram pendentes; os que já existem mantêm o estado."
      >
        {cards.map((c, i) => (
          <ListRow
            key={i}
            title={`${c.label}: ${c.front}`}
            meta={c.back}
          />
        ))}
      </PreviewList>
      {callouts.map((c, i) => (
        <Callout key={i} variant="ai" source={c.source}>
          <p>{calloutBody(c.text)}</p>
        </Callout>
      ))}
    </Stack>
  );
}

function PreviewList({ title, empty, note, children }) {
  return (
    <Stack gap={2}>
      <h6>
        {title} ({children.length})
      </h6>
      {note && <p className="t-meta">{note}</p>}
      {children.length ? (
        <List label={title}>{children}</List>
      ) : (
        <p className="t-meta">{empty}</p>
      )}
    </Stack>
  );
}

// One pending card at a time, approved or rejected with A or R; no "approve all" (spec 4.3).
export function CardApproval({ subtopicId, version, generatedBy, onDecide }) {
  const [cards, setCards] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null); // "approve" | "reject" | null
  const section = useRef(null);

  const url = `/api/flashcards/?subtopic=${subtopicId}&state=pending`;

  useEffect(() => {
    let active = true;
    api.get(url).then(
      (list) => active && setCards(list),
      (e) => active && setError(e.message),
    );
    return () => {
      active = false;
    };
  }, [url, version]);

  if (!cards)
    return error ? (
      <ActionError>{`Não foi possível carregar os cartões. ${error}`}</ActionError>
    ) : null;
  if (cards.length === 0)
    return <p className="t-meta">Nenhum cartão pendente de aprovação.</p>;

  const [card] = cards;

  async function decide(action) {
    if (busy) return;
    setBusy(action);
    try {
      await api.post(`/api/flashcards/${card.id}/${action}/`);
      setCards((list) => list.slice(1));
      setError(null);
      notifyCountsChanged();
      onDecide?.();
    } catch (e) {
      setError(e.message);
      // The card may have changed elsewhere; show the list as the server has it.
      setCards(await api.get(url).catch(() => cards));
    }
    setBusy(null);
    // Keeps the shortcuts working for the next card.
    section.current?.focus();
  }

  function onKeyDown(event) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const action = { a: "approve", r: "reject" }[event.key.toLowerCase()];
    if (!action) return;
    event.preventDefault();
    decide(action);
  }

  return (
    <Stack
      as="section"
      gap={4}
      ref={section}
      tabIndex={-1}
      onKeyDown={onKeyDown}
      aria-labelledby="aprovar-cartoes"
      aria-describedby="aprovar-atalhos"
      className="card-approval"
    >
      <Inline justify="between">
        <h5 id="aprovar-cartoes">Aprovar cartões</h5>
        <span className="t-meta" aria-live="polite">
          {cards.length === 1 ? "1 pendente" : `${cards.length} pendentes`}
        </span>
      </Inline>
      {generatedBy && (
        <Inline gap={2}>
          <GeneratedByBadge by={generatedBy} />
          <p className="t-meta">
            Confira o cartão na Explicação e nas Fontes antes de aprovar.
          </p>
        </Inline>
      )}
      <dl className="card-approval__card">
        <dt className="t-meta">{card.label} · Frente</dt>
        <dd>
          <Markdown text={card.front} />
        </dd>
        <dt className="t-meta">Verso</dt>
        <dd>
          <Markdown text={card.back} />
        </dd>
      </dl>
      <Inline>
        <Button
          icon="check"
          loading={busy === "approve"}
          loadingLabel="Aprovando…"
          disabled={busy === "reject"}
          onClick={() => decide("approve")}
        >
          Aprovar <kbd>A</kbd>
        </Button>
        <Button
          variant="secondary"
          icon="close"
          loading={busy === "reject"}
          loadingLabel="Rejeitando…"
          disabled={busy === "approve"}
          onClick={() => decide("reject")}
        >
          Rejeitar <kbd>R</kbd>
        </Button>
      </Inline>
      <p id="aprovar-atalhos" className="t-meta">
        Com o foco aqui, A aprova e R rejeita. O cartão aprovado entra na
        revisão como novo.
      </p>
      <ActionError>{error}</ActionError>
    </Stack>
  );
}
