import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

import { api } from "../api.js";
import {
  Button,
  GeneratedByBadge,
  Icon,
  Inline,
  Markdown,
  Panel,
  ProgressBar,
  Select,
  Stack,
  StateMessage,
  Tag,
  TextArea,
} from "../ui/index.js";
import { ActionError, toOptions } from "./forms.jsx";
import SessionNext from "./SessionNext.jsx";
import { notifyCountsChanged } from "./SubtopicHeader.jsx";
import { FocusToggle, useFocusMode } from "./useFocusMode.jsx";
import { WHY } from "./why.js";
import "./review.css";
import "./study.css";

// Review (spec 4.6, DECISIONS.md D-025, D-052): today's queue one card at a time. Showing a card
// starts a review event; the rating saves the review and completes that event in one request.
// After each rating the queue is asked again, so a failed card returns when Py-FSRS says it is due.

const RATINGS = [
  { value: "again", label: "Errei", icon: "close", key: "1" },
  { value: "hard", label: "Parcial", icon: "circle", key: "2" },
  { value: "good", label: "Acertei", icon: "check-circle", key: "3" },
];

export default function Review() {
  const [queue, setQueue] = useState(null);
  const [loadError, setLoadError] = useState(null);
  // Counts ratings, so a card shown again after a rating is a new showing with a new event.
  const [round, setRound] = useState(0);
  // Cards of today's count rated or reported in this visit, for a calm session progress (never an
  // overdue total). Not read off the count, which also moves for other reasons: it grows when a
  // return session runs out of reviews (D-082), and what a lower cap or another tab takes from it
  // was not done here. Added up when a reload arrives, in the same render as its queue, so the
  // line never pairs one count with the other's total.
  const [done, setDone] = useState(0);
  // The cards of the count rated or reported since the last reload that arrived.
  const rated = useRef(0);
  // Numbers the reloads. An answer that is not from the latest one is dropped: arriving late, it
  // would put back a queue whose first card was already rated.
  const loads = useRef(0);
  const [studiedPending, setStudiedPending] = useState(0);
  const [creating, setCreating] = useState(false);
  // Kept here so the typed card survives closing the form.
  const [newCard, setNewCard] = useState({ front: "", back: "" });
  const [focusMode, toggleFocusMode] = useFocusMode();

  const loadSummary = useCallback(() => {
    api.get("/api/nav-summary/").then(
      (summary) => setStudiedPending(summary.studied_pending_cards ?? 0),
      () => {},
    );
  }, []);

  const load = useCallback(() => {
    loadSummary();
    const request = ++loads.current;
    return api.get("/api/reviews/today/").then(
      (data) => {
        if (request !== loads.current) return;
        const more = rated.current;
        rated.current = 0;
        setQueue(data);
        setDone((n) => n + more);
        setLoadError(null);
      },
      (error) => {
        if (request === loads.current) setLoadError(error);
      },
    );
  }, [loadSummary]);

  useEffect(() => {
    load();
  }, [load]);

  async function onRated() {
    // The card shown is the first of the queue, and same-day repeats come first (D-022): it was
    // one of today's count only when no repeat was ahead of it.
    if (queue.cards.length === queue.count) rated.current += 1;
    notifyCountsChanged();
    await load();
    setRound((n) => n + 1);
  }

  const [card] = queue?.cards ?? [];

  return (
    <div className="reviews">
      <header className="reviews__head">
        <Stack gap={2} className="reviews__title-block">
          <h1>Revisões</h1>
          {queue && (
            <div className="reviews__progress">
              <p className="t-meta">Revisões de hoje: {queue.count}</p>
              {done + queue.count > 0 && (
                <ProgressBar
                  value={done}
                  max={done + queue.count}
                  unit="concluídos nesta sessão"
                  label="Progresso das revisões de hoje"
                />
              )}
            </div>
          )}
        </Stack>
        <Inline gap={2}>
          <Button
            variant="secondary"
            icon={creating ? "close" : "plus"}
            aria-expanded={creating}
            aria-controls={creating ? "novo-cartao-form" : undefined}
            onClick={() => setCreating(!creating)}
          >
            {creating ? "Fechar novo cartão" : "Novo cartão"}
          </Button>
          <FocusToggle focusMode={focusMode} onToggle={toggleFocusMode} />
        </Inline>
      </header>
      {/* Reloading under a card on screen could swap it for the new one and abandon its event. */}
      {creating && (
        <ManualCardForm
          text={newCard}
          onText={setNewCard}
          onCreated={() => {
            notifyCountsChanged();
            loadSummary();
            if (!card) load();
          }}
        />
      )}
      {loadError ? (
        <StateMessage
          kind="error"
          title="Não foi possível carregar as revisões."
          action={<Button onClick={load}>Tentar novamente</Button>}
        >
          {loadError.message}
        </StateMessage>
      ) : !queue ? (
        <p className="t-meta">Carregando…</p>
      ) : card ? (
        <ReviewCard
          key={`${card.id}:${round}`}
          card={card}
          firstOfVisit={round === 0}
          creating={creating}
          onRated={onRated}
        />
      ) : (
        <Panel raised as="div" className="reviews__empty">
          <Icon name="cards" size={56} />
          <p className="ui-state__title">Nenhum cartão para revisar agora.</p>
          <p className="ui-state__text">Os próximos aparecem aqui quando chegar a hora de revê-los.</p>
          <Inline gap={5} justify="center" className="reviews__empty-actions">
            <SessionNext
              skip={["reviews"]}
              fallback={
                <Button href="#/inicio" iconEnd="arrow-right">
                  Voltar ao estudo
                </Button>
              }
            />
            <Button variant="secondary" icon="refresh" onClick={load}>
              Procurar de novo
            </Button>
          </Inline>
        </Panel>
      )}
      <aside className="reviews__note" aria-label="Sobre os cartões">
        <Icon name="info" size={32} />
        <div>
          <p>Cartões importados só entram na revisão após aprovação.</p>
          <p className="t-meta">
            Cartões manuais e os de cursos prontos entram diretamente na revisão.
          </p>
          {studiedPending > 0 && (
            <p className="t-meta reviews__pending-hint">
              {studiedPending === 1
                ? "Há 1 cartão pendente em um subtema já iniciado."
                : `Há ${studiedPending} cartões pendentes em subtemas já iniciados.`}
            </p>
          )}
        </div>
        <a
          href={studiedPending > 0 ? "#/biblioteca?filtro=pendentes" : "#/biblioteca"}
          className="reviews__note-link"
        >
          {studiedPending > 0 ? "Aprovar pendentes na Biblioteca" : "Conferir na Biblioteca"}
          <Icon name="arrow-right" />
        </a>
      </aside>
    </div>
  );
}

function ReviewCard({ card, firstOfVisit, creating, onRated }) {
  const [currentCard, setCurrentCard] = useState(card);
  const [event, setEvent] = useState(null);
  const [revealed, setRevealed] = useState(false);
  const [busy, setBusy] = useState("open");
  const [error, setError] = useState(null);
  const [mode, setMode] = useState(null); // "report" | "edit" | null
  const [note, setNote] = useState("");
  const [editDraft, setEditDraft] = useState({ front: card.front, back: card.back });
  const [editErrors, setEditErrors] = useState({});
  // A card form is open on this screen, so nothing is rated, by click or by key (D-060).
  const writing = creating || mode !== null;
  const front = useRef(null);
  const back = useRef(null);
  const reportButton = useRef(null);
  const editButton = useRef(null);

  const start = useCallback(async () => {
    setBusy("open");
    setError(null);
    try {
      setEvent(await api.post("/api/events/", { kind: "review_session" }));
    } catch (e) {
      setError(`Não foi possível começar a revisão. ${e.message}`);
    }
    setBusy(null);
  }, []);

  // One event per showing; StrictMode's second run in dev must not start another.
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    start();
    if (!firstOfVisit) front.current?.focus();
  }, [start, firstOfVisit]);

  useEffect(() => {
    if (revealed) back.current?.focus();
  }, [revealed]);

  const rate = useCallback(
    async (rating) => {
      // Rating brings the next card, and the text in an open form would go with this one.
      if (!event || busy !== null || writing) return;
      setBusy(rating);
      setError(null);
      try {
        await api.post("/api/reviews/", { event: event.id, flashcard: currentCard.id, rating });
        await onRated();
        return;
      } catch (e) {
        // Already rated, or no longer active: the queue reloads past this card.
        if (e.status === 409) return onRated();
        setError(`Não foi possível salvar a avaliação. ${e.message}`);
      }
      setBusy(null);
    },
    [event, busy, writing, currentCard.id, onRated],
  );

  // "Reportar erro" (D-048): the card leaves this person's review until its text changes.
  async function report(e) {
    e.preventDefault();
    setBusy("report");
    setError(null);
    try {
      await api.post(`/api/flashcards/${currentCard.id}/report/`, { note: note.trim() });
      await onRated();
      return;
    } catch (e) {
      if (e.status === 409) return onRated();
      setError(`Não foi possível reportar o cartão. ${e.message}`);
    }
    setBusy(null);
  }

  // Inline manual card edit (D-052): updates text in place without erasing ReviewLog or abandoning the event.
  async function saveEdit(e) {
    e.preventDefault();
    const missing = {
      front: !editDraft.front.trim() && "Escreva a frente do cartão.",
      back: !editDraft.back.trim() && "Escreva o verso do cartão.",
    };
    setEditErrors(missing);
    if (Object.values(missing).some(Boolean)) return;
    setBusy("edit");
    setError(null);
    try {
      const updated = await api.patch(`/api/flashcards/${currentCard.id}/`, {
        front: editDraft.front.trim(),
        back: editDraft.back.trim(),
      });
      flushSync(() => {
        setCurrentCard(updated);
        setMode(null);
      });
      editButton.current?.focus();
    } catch (e) {
      setError(`Não foi possível atualizar o cartão. ${e.message}`);
    }
    setBusy(null);
  }

  // Shortcuts work anywhere on the screen except while typing in a field (D-025).
  useEffect(() => {
    function onKeyDown(e) {
      if (e.altKey || e.ctrlKey || e.metaKey || e.repeat) return;
      if (e.target.closest?.("input, textarea, select, [contenteditable]")) return;
      if (!revealed) {
        // A focused button or link keeps its own Space and Enter.
        if ((e.key === " " || e.key === "Enter") && !e.target.closest?.("button, a")) {
          e.preventDefault();
          setRevealed(true);
        }
        return;
      }
      const choice = RATINGS.find((r) => r.key === e.key);
      if (choice) {
        e.preventDefault();
        rate(choice.value);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [revealed, rate]);

  const contextParts = [
    currentCard.area_name,
    currentCard.concept_name,
    currentCard.subtopic_name,
  ].filter(Boolean);
  const showContext =
    contextParts.length > 0 || Boolean(currentCard.generated_by) || currentCard.origin === "manual";

  return (
    <Panel raised as="section" className="review" aria-label="Cartão">
      <Stack gap={5}>
        {showContext && (
          <header className="review__context">
            <p className="t-meta review__origin">{contextParts.join(" · ")}</p>
            <Inline gap={2}>
              {currentCard.origin === "manual" && <Tag>Cartão manual</Tag>}
              {currentCard.generated_by && <GeneratedByBadge by={currentCard.generated_by} />}
            </Inline>
          </header>
        )}
        <div>
          <p className="review__label">Pergunta</p>
          <div ref={front} tabIndex={-1} className="t-reading study__text review__body">
            <CardText card={currentCard} side="front" />
          </div>
        </div>
        {revealed ? (
          <>
            <div className="review__back">
              <p ref={back} tabIndex={-1} className="review__label">
                Resposta
              </p>
              <div className="t-reading study__text review__body">
                <CardText card={currentCard} side="back" />
              </div>
            </div>
            <fieldset className="review__assess">
              <legend>Como foi?</legend>
              {writing && (
                <p className="t-meta">
                  {mode !== null
                    ? "Salve ou cancele o que está aberto abaixo antes de avaliar."
                    : "Feche o novo cartão antes de avaliar. O que você escreveu fica guardado."}
                </p>
              )}
              <Inline gap={3}>
                {RATINGS.map((r) => (
                  <Button
                    key={r.value}
                    variant="secondary"
                    icon={r.icon}
                    loading={busy === r.value}
                    disabled={!event || writing || (busy !== null && busy !== r.value)}
                    onClick={() => rate(r.value)}
                  >
                    {r.label} <kbd>{r.key}</kbd>
                  </Button>
                ))}
              </Inline>
              <p className="t-meta">
                Parcial é para quando você lembrou com esforço. Se faltou o essencial, marque Errei.
              </p>
            </fieldset>
            {mode === "edit" ? (
              <Stack
                as="form"
                gap={3}
                onSubmit={saveEdit}
                className="review__report"
                aria-label="Editar cartão manual"
                noValidate
              >
                <TextArea
                  label="Frente"
                  required
                  rows={3}
                  autoFocus
                  value={editDraft.front}
                  error={editErrors.front || undefined}
                  onChange={(e) => setEditDraft((d) => ({ ...d, front: e.target.value }))}
                />
                <TextArea
                  label="Verso"
                  required
                  rows={4}
                  value={editDraft.back}
                  error={editErrors.back || undefined}
                  onChange={(e) => setEditDraft((d) => ({ ...d, back: e.target.value }))}
                />
                <Inline gap={3}>
                  <Button
                    type="submit"
                    variant="secondary"
                    icon="check"
                    loading={busy === "edit"}
                    loadingLabel="Salvando…"
                    disabled={busy !== null && busy !== "edit"}
                  >
                    Salvar alterações
                  </Button>
                  <Button
                    variant="tertiary"
                    disabled={busy === "edit"}
                    onClick={() => {
                      flushSync(() => setMode(null));
                      editButton.current?.focus();
                    }}
                  >
                    Cancelar
                  </Button>
                </Inline>
              </Stack>
            ) : mode === "report" ? (
              <Stack as="form" gap={3} onSubmit={report} className="review__report" aria-label="Reportar erro">
                <TextArea
                  label="O que está errado?"
                  help="Opcional. O cartão sai da sua revisão até o texto dele mudar."
                  rows={2}
                  maxLength={1000}
                  autoFocus
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
                <Inline gap={3}>
                  <Button
                    type="submit"
                    variant="secondary"
                    loading={busy === "report"}
                    loadingLabel="Tirando…"
                    disabled={busy !== null && busy !== "report"}
                  >
                    Tirar da revisão
                  </Button>
                  <Button
                    variant="tertiary"
                    disabled={busy === "report"}
                    onClick={() => {
                      // Back to the button that opened it, so keyboard users keep their place.
                      flushSync(() => setMode(null));
                      reportButton.current?.focus();
                    }}
                  >
                    Cancelar
                  </Button>
                </Inline>
              </Stack>
            ) : (
              <Inline gap={3} className="review__tools">
                {currentCard.subtopic && (
                  <Button
                    variant="tertiary"
                    icon="library"
                    href={`#/estudo/${currentCard.subtopic}`}
                  >
                    Abrir leitura do subtema
                  </Button>
                )}
                {currentCard.origin === "manual" && (
                  <Button
                    ref={editButton}
                    variant="tertiary"
                    icon="pencil"
                    onClick={() => {
                      setEditDraft({ front: currentCard.front, back: currentCard.back });
                      setEditErrors({});
                      setMode("edit");
                    }}
                  >
                    Editar cartão
                  </Button>
                )}
                {/* A manual card is Diogo's own text: he fixes it by editing, never by reporting. */}
                {currentCard.origin !== "manual" && (
                  <Button
                    ref={reportButton}
                    variant="tertiary"
                    icon="alert-circle"
                    onClick={() => setMode("report")}
                  >
                    Reportar erro
                  </Button>
                )}
              </Inline>
            )}
          </>
        ) : (
          <div className="review__assess">
            {firstOfVisit && <p className="t-meta">{WHY.review}</p>}
            <Button onClick={() => setRevealed(true)}>
              Mostrar resposta <kbd>Espaço</kbd>
            </Button>
          </div>
        )}
        <ActionError>{error}</ActionError>
        {!event && busy === null && (
          <Inline>
            <Button variant="tertiary" onClick={start}>
              Tentar começar de novo
            </Button>
          </Inline>
        )}
        <p className="t-meta">
          Espaço ou Enter mostra a resposta. Depois, 1 errei, 2 parcial e 3 acertei.
        </p>
      </Stack>
    </Panel>
  );
}

// A manual card goes on a subtopic, or on the concept when no subtopic is chosen (spec Q6).
function ManualCardForm({ text, onText, onCreated }) {
  const [lists, setLists] = useState(null);
  const [listError, setListError] = useState(null);
  const [concept, setConcept] = useState("");
  const [subtopic, setSubtopic] = useState("");
  const { front, back } = text;
  const setFront = (value) => onText((t) => ({ ...t, front: value }));
  const setBack = (value) => onText((t) => ({ ...t, back: value }));
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [created, setCreated] = useState(false);

  const loadLists = useCallback(
    () =>
      Promise.all(["/api/areas/", "/api/concepts/", "/api/subtopics/"].map((url) => api.get(url))).then(
        (data) => {
          setLists(data);
          setListError(null);
        },
        (e) => setListError(e.message),
      ),
    [],
  );

  useEffect(() => {
    loadLists();
  }, [loadLists]);

  if (!lists) {
    return listError ? (
      <StateMessage
        kind="error"
        title="Não foi possível carregar os conceitos."
        action={<Button onClick={loadLists}>Tentar novamente</Button>}
      >
        {listError}
      </StateMessage>
    ) : null;
  }

  const [areas, concepts, subtopics] = lists;
  const areaName = Object.fromEntries(areas.map((a) => [a.id, a.name]));
  const conceptOptions = toOptions(concepts.map((c) => [c.id, `${c.name} (${areaName[c.area]})`]));
  const subtopicOptions = toOptions(
    subtopics.filter((s) => String(s.concept) === concept).map((s) => [s.id, s.name]),
  );

  async function submit(e) {
    e.preventDefault();
    const missing = {
      concept: !concept && "Escolha um conceito.",
      front: !front.trim() && "Escreva a frente do cartão.",
      back: !back.trim() && "Escreva o verso do cartão.",
    };
    setErrors(missing);
    setCreated(false);
    if (Object.values(missing).some(Boolean)) return;
    setSaving(true);
    try {
      const where = subtopic ? { subtopic: Number(subtopic) } : { concept: Number(concept) };
      await api.post("/api/flashcards/", { ...where, front: front.trim(), back: back.trim() });
      setFront("");
      setBack("");
      setCreated(true);
      onCreated();
    } catch (error) {
      setErrors({ form: `Não foi possível criar o cartão. ${error.message}` });
    }
    setSaving(false);
  }

  return (
    <Panel as="section" className="review" id="novo-cartao-form" aria-labelledby="novo-cartao">
      <Stack as="form" gap={4} onSubmit={submit} noValidate>
        <Stack gap={2}>
          <h2 id="novo-cartao">Novo cartão</h2>
          <p className="t-meta">
            Cartões criados aqui entram direto na revisão, sem aprovação, e começam como novos.
          </p>
        </Stack>
        {concepts.length === 0 ? (
          <p className="t-meta">Cadastre um conceito na Biblioteca para criar cartões.</p>
        ) : (
          <>
            <Inline gap={4} align="start" className="review__where">
              <Select
                label="Conceito"
                required
                placeholder="Escolha um conceito"
                options={conceptOptions}
                value={concept}
                error={errors.concept || undefined}
                onChange={(e) => {
                  setConcept(e.target.value);
                  setSubtopic("");
                }}
              />
              <Select
                label="Subtema"
                help="Opcional. Sem subtema, o cartão fica no conceito."
                placeholder="Só o conceito"
                options={subtopicOptions}
                value={subtopic}
                disabled={!concept || subtopicOptions.length === 0}
                onChange={(e) => setSubtopic(e.target.value)}
              />
            </Inline>
            <TextArea
              label="Frente"
              required
              rows={3}
              value={front}
              error={errors.front || undefined}
              onChange={(e) => setFront(e.target.value)}
            />
            <TextArea
              label="Verso"
              required
              rows={4}
              value={back}
              error={errors.back || undefined}
              onChange={(e) => setBack(e.target.value)}
            />
            <ActionError>{errors.form}</ActionError>
            <Inline justify="between">
              <p className="t-meta review__created" role="status">
                {created ? "Cartão criado." : ""}
              </p>
              <Button type="submit" variant="secondary" loading={saving} loadingLabel="Criando…">
                Criar cartão
              </Button>
            </Inline>
          </>
        )}
      </Stack>
    </Panel>
  );
}

// A manual card is Diogo's own text, shown as typed: `__init__` stays itself and line breaks hold.
// Only a card that came from the Markdown carries formatting.
export function CardText({ card, side }) {
  if (card.origin === "manual") return <p className="study__text">{card[side]}</p>;
  return <Markdown text={card[side]} />;
}
