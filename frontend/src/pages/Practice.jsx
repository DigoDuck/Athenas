import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";

import { api } from "../api.js";
import {
  Badge,
  Breadcrumb,
  Button,
  GeneratedByBadge,
  Inline,
  Markdown,
  markdownLinks,
  Panel,
  Stack,
  StateMessage,
  TextArea,
} from "../ui/index.js";
import CompletionSuggestion from "./CompletionSuggestion.jsx";
import { ActionError } from "./forms.jsx";
import SessionNext from "./SessionNext.jsx";
import { REDO_HREF } from "./sessionStep.js";
import { readNotes, Segments, siteName } from "./Study.jsx";
import SubtopicHeader, { NextUpActions, notifyCountsChanged } from "./SubtopicHeader.jsx";
import { FocusToggle, useFocusMode } from "./useFocusMode.jsx";
import "./practice.css";
import "./study.css";

// Practice (spec 4.8.3, DECISIONS.md D-021, D-052, D-068): active recall with Markdown rendering,
// side-by-side comparison after submit, a structured Rubber Duck mirror for free explanations
// (zero AI in the loop), keyboard shortcuts (Ctrl+Enter, 1/2/3), and 1-click card creation.
// A question can give hints one at a time before the answer is sent (D-080), and a reference made
// of key ideas becomes a checklist that suggests a rating, never gives it (D-081).
// `?conferir=1` is "Já conheço isto": the first questions one at a time, before reading (D-087).

const ASSESSMENTS = [
  { value: "wrong", label: "Errei", icon: "close", tone: "neutral", key: "1" },
  { value: "partial", label: "Parcial", icon: "circle", tone: "warning", key: "2" },
  { value: "right", label: "Acertei", icon: "check-circle", tone: "success", key: "3" },
];
const assessmentOf = (value) => ASSESSMENTS.find((a) => a.value === value);

function suggestedBy(marks) {
  const found = marks.filter(Boolean).length;
  return assessmentOf(found === 0 ? "wrong" : found === marks.length ? "right" : "partial");
}

const draftKey = (subtopicId, item) => `athenas:pratica:${subtopicId}:${item.key}`;

// `?item=` opens one item, `de=leitura` says the person came from the end of the reading, and
// `conferir=1` asks for the check.
function readRequest() {
  const [, query = ""] = window.location.hash.split("?");
  const params = new URLSearchParams(query);
  return {
    item: params.get("item"),
    fromReading: params.get("de") === "leitura",
    checking: params.get("conferir") === "1",
  };
}

function readDraft(key) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? null;
  } catch {
    return null;
  }
}

function writeDraft(key, draft) {
  try {
    if (draft) localStorage.setItem(key, JSON.stringify(draft));
    else localStorage.removeItem(key);
    return true;
  } catch {
    return false;
  }
}

const time = (iso) =>
  new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
const dateTime = (iso) =>
  new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });

export default function Practice({ subtopicId }) {
  const [practice, setPractice] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [openKey, setOpenKey] = useState(() => readRequest().item);
  const [fromReading, setFromReading] = useState(() => readRequest().fromReading);
  const [checking, setChecking] = useState(() => readRequest().checking);
  const [saved, setSaved] = useState(null);
  const [focusMode, toggleFocusMode] = useFocusMode();

  const load = useCallback(
    () =>
      api.get(`/api/subtopics/${subtopicId}/practice/`).then((data) => {
        setPractice(data);
        setLoadError(null);
      }, setLoadError),
    [subtopicId],
  );

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    function syncRequested() {
      // Leaving for another screen: the address is no longer this one's to change.
      if (window.location.hash.split("?")[0] !== `#/pratica/${subtopicId}`) return;
      const request = readRequest();
      setChecking(request.checking);
      if (checking !== request.checking) setSaved(null);
      if (!request.item) return;
      setSaved(null);
      setOpenKey(request.item);
      setFromReading(request.fromReading);
    }
    window.addEventListener("hashchange", syncRequested);
    return () => window.removeEventListener("hashchange", syncRequested);
  }, [checking, subtopicId]);

  // Once the item is saved or skipped, a reload or the way back must not open it again.
  useEffect(() => {
    if (openKey === null && !checking) {
      window.history.replaceState(null, "", `#/pratica/${subtopicId}`);
    }
  }, [openKey, checking, subtopicId]);

  const sources = useMemo(() => {
    if (!practice?.sources_blocks) return [];
    return markdownLinks(
      practice.sources_blocks
        .flatMap((b) => b.segments.map((s) => s.text))
        .join("\n"),
    );
  }, [practice]);

  if (loadError || !practice) {
    return (
      <Stack gap={6}>
        <Breadcrumb items={[{ label: "Biblioteca", href: "#/biblioteca" }, { label: "Prática" }]} />
        <Inline justify="between">
          <h1>Prática</h1>
          <FocusToggle focusMode={focusMode} onToggle={toggleFocusMode} />
        </Inline>
        {loadError?.status === 404 ? (
          <StateMessage
            title="Este subtema não foi encontrado."
            action={<Button href="#/biblioteca">Voltar à Biblioteca</Button>}
          >
            Ele pode ter sido removido. Escolha outro na Biblioteca.
          </StateMessage>
        ) : loadError ? (
          <StateMessage
            kind="error"
            title="Não foi possível carregar a prática."
            action={
              <Button
                onClick={() => {
                  setLoadError(null);
                  load();
                }}
              >
                Tentar novamente
              </Button>
            }
          >
            {loadError.message}
          </StateMessage>
        ) : (
          <p className="t-meta">Carregando…</p>
        )}
      </Stack>
    );
  }

  const items = [
    {
      key: "explicacao",
      kind: "explanation",
      title: "Explicar com minhas palavras",
      prompt: `Explique ${practice.subtopic} como se estivesse ensinando alguém, sem olhar o texto.`,
      field: "Sua explicação",
      noun: "explicação",
      // The same attempt, worded as the end of the reading while it is open (D-068).
      ...(fromReading &&
        openKey === "explicacao" && {
          title: "O que ficou da leitura?",
          prompt: `Escreva o que você lembra de ${practice.subtopic}, sem olhar o texto. Dois ou três minutos bastam.`,
          field: "O que você lembra",
          noun: "resposta",
          close: "Pular",
          rows: 5,
        }),
    },
    ...practice.questions.map((q) => ({
      key: `p${q.id}`,
      kind: "question",
      question: q,
      generatedBy: practice.generated_by,
      title: q.label,
      prompt: q.prompt,
      promptSegments: q.prompt_segments,
      referenceSegments: q.reference_segments,
      field: "Sua resposta",
      noun: "resposta",
    })),
  ];

  function attemptsOf(item) {
    return practice.attempts.filter((a) =>
      item.kind === "question" ? a.question === item.question.id : a.kind === "explanation",
    );
  }

  function nextUnansweredAfter(itemKey) {
    const idx = items.findIndex((i) => i.key === itemKey);
    const ordered = idx >= 0 ? [...items.slice(idx + 1), ...items.slice(0, idx)] : items;
    return ordered.find((candidate) => candidate.kind === "question" && attemptsOf(candidate).length === 0);
  }

  function onSaved(item) {
    load();
    setOpenKey(null);
    setSaved(item.key);
  }

  const check = practice.check;
  // A check that stopped leads to the reading; with it all read, this address is plain Prática.
  const stopped =
    check?.state === "failed" && practice.progress.blocks_read === practice.progress.blocks_total;
  if (
    checking &&
    check &&
    check.state !== "none" &&
    !stopped &&
    practice.study_status !== "completed"
  ) {
    const position = check.questions.findIndex(
      (id) => !practice.attempts.some((a) => a.question === id),
    );
    return (
      <div className="study study--practice">
        <SubtopicHeader
          subtopicId={subtopicId}
          current="pratica"
          data={practice}
          provenanceNote="Responda sem consultar. A resposta de referência aparece depois do envio."
          actions={<FocusToggle focusMode={focusMode} onToggle={toggleFocusMode} />}
        />
        <Panel raised className="study__column practice" aria-labelledby="conferir">
          <Stack gap={5}>
            <Inline justify="between" align="baseline">
              <h2 id="conferir">Já conheço isto</h2>
              <p className="t-meta" role="status">
                {saved && "Resposta salva. "}
                {check.state === "open" && `Pergunta ${position + 1} de ${check.questions.length}`}
              </p>
            </Inline>
            {check.state === "open" ? (
              <CheckQuestion
                key={check.questions[position]}
                item={items.find((i) => i.question?.id === check.questions[position])}
                subtopicId={subtopicId}
                subtopicName={practice.subtopic}
                referenceBlocks={practice.reference_blocks ?? []}
                sources={sources}
                onSaved={onSaved}
                onCardCreated={load}
              />
            ) : (
              <CheckOutcome
                passed={check.state === "passed"}
                reading={practice.progress.blocks_read > 0}
                subtopicId={subtopicId}
                onCompleted={() => {
                  setSaved(null);
                  setChecking(false);
                  load();
                }}
              />
            )}
          </Stack>
        </Panel>
      </div>
    );
  }

  const nextQuestion = saved ? nextUnansweredAfter(saved) : null;
  const savedItem = items.find((item) => item.key === saved);
  // The session's next step shows under a question answered again (D-067) and under the last item
  // left to answer, where this screen has no step of its own to offer.
  const sessionStep =
    Boolean(savedItem) &&
    ((savedItem.kind === "question" && attemptsOf(savedItem).length > 1) || !nextQuestion);
  const completed = practice.study_status === "completed";
  // A completed subtopic's own next steps: in its bar, and under a saved item when the session
  // gives no step. There closing stays the session row's to offer, as on the other screens.
  const nextUp = (closing) => (
    <NextUpActions
      nextUp={practice.next_up}
      pendingCards={practice.progress?.cards_pending ?? 0}
      subtopicId={subtopicId}
      closing={closing}
    />
  );

  return (
    <div className="study study--practice">
      <SubtopicHeader
        subtopicId={subtopicId}
        current="pratica"
        data={practice}
        provenanceNote="Responda sem consultar. A resposta de referência aparece depois do envio."
        actions={
          <Inline gap={2}>
            <Button variant="secondary" icon="list" href={`#/questoes?subtema=${subtopicId}&assunto=${practice.concept_id}`}>
              Gerar questões objetivas deste subtema
            </Button>
            <FocusToggle focusMode={focusMode} onToggle={toggleFocusMode} />
          </Inline>
        }
      />
      <Stack gap={6} className="study__column">
        <p className="t-meta practice__intro">
          Responda sem consultar o conteúdo. A resposta de referência e o essencial do texto
          aparecem depois que você enviar.
        </p>
        <Panel raised as="div" className="practice">
          <ol className="practice__list">
            {items.map((item) => (
              <PracticeItem
                key={item.key}
                item={item}
                subtopicId={subtopicId}
                subtopicName={practice.subtopic}
                attempts={attemptsOf(item)}
                mirrorBlocks={practice.mirror_blocks ?? []}
                referenceBlocks={practice.reference_blocks ?? []}
                sources={sources}
                open={openKey === item.key}
                justSaved={saved === item.key}
                nextItem={saved === item.key ? nextQuestion : null}
                sessionStep={saved === item.key && sessionStep}
                sessionFallback={completed ? nextUp(false) : null}
                onOpen={(targetKey = item.key) => {
                  setSaved(null);
                  setFromReading(false);
                  setOpenKey(targetKey);
                }}
                onClose={() => setOpenKey(null)}
                onSaved={() => onSaved(item)}
                onCardCreated={load}
              />
            ))}
          </ol>
          {practice.questions.length === 0 && (
            <p className="t-meta practice__note">
              Este subtema ainda não tem perguntas com resposta de referência. Elas vêm da seção
              Prática do Markdown, em Conteúdo, na Biblioteca.
            </p>
          )}
        </Panel>
        <CompletionSuggestion
          key={`${practice.attempts.length}:${practice.study_status}`}
          subtopicId={subtopicId}
          // An open answer form holds the screen's primary action.
          variant={openKey ? "secondary" : undefined}
          onCompleted={() => {
            setSaved(null);
            load();
          }}
        />
        {/* An open answer form holds the screen's primary action, and under a saved item the
            session's row is the one group of next steps. */}
        {completed && !openKey && !sessionStep && (
          <Panel className="practice__completed-bar">
            <Inline justify="between" gap={4}>
              <p className="t-meta">
                {practice.studied_today
                  ? "Subtema concluído. Feche a sessão quando quiser."
                  : "Subtema concluído. Escolha o próximo passo:"}
              </p>
              {nextUp(practice.studied_today)}
            </Inline>
          </Panel>
        )}
      </Stack>
    </div>
  );
}

// One question of the check, answered from memory: the usual form without its hints (D-087).
function CheckQuestion({ item, subtopicId, onSaved, ...form }) {
  return (
    <Stack gap={4} role="group" aria-labelledby="conferir-pergunta">
      <div id="conferir-pergunta">
        <QuestionHead item={item} />
      </div>
      <AnswerForm
        {...form}
        item={{ ...item, question: { ...item.question, hints: [] }, close: "Ir para a leitura" }}
        subtopicId={subtopicId}
        draftStorage={draftKey(subtopicId, item)}
        attempts={[]}
        mirrorBlocks={[]}
        onDraft={() => {}}
        onClose={() => {
          window.location.hash = `#/estudo/${subtopicId}`;
        }}
        onSaved={() => onSaved(item)}
      />
    </Stack>
  );
}

function CheckOutcome({ passed, reading, subtopicId, onCompleted }) {
  const sentence = useRef(null);
  // The answer form left with the focus.
  useEffect(() => sentence.current?.focus(), []);
  return (
    <>
      <p ref={sentence} tabIndex={-1} className="t-reading practice__outcome">
        {passed
          ? "Você já conhece este assunto e pode seguir sem a leitura."
          : "Vale a pena ler este texto: ele passa por estes pontos com calma."}
      </p>
      {passed && <CompletionSuggestion subtopicId={subtopicId} onCompleted={onCompleted} />}
      <Inline gap={3}>
        <Button
          variant={passed ? "tertiary" : "primary"}
          href={`#/estudo/${subtopicId}`}
          iconEnd={passed ? undefined : "arrow-right"}
        >
          {passed ? "Ler mesmo assim" : reading ? "Continuar a leitura" : "Começar a leitura"}
        </Button>
        {passed && (
          <Button variant="tertiary" href={`#/pratica/${subtopicId}`}>
            Continuar na Prática
          </Button>
        )}
      </Inline>
    </>
  );
}

function QuestionHead({ item }) {
  return (
    <div className="practice__question-head">
      <span className="practice__label">{item.title}</span>
      <div className="practice__prompt">
        {item.promptSegments?.length ? (
          <Segments segments={item.promptSegments} />
        ) : (
          <Markdown text={item.prompt} />
        )}
      </div>
    </div>
  );
}

function PracticeItem({
  item,
  subtopicId,
  subtopicName,
  attempts,
  mirrorBlocks,
  referenceBlocks,
  sources,
  open,
  justSaved,
  nextItem,
  sessionStep,
  sessionFallback,
  onOpen,
  onClose,
  onSaved,
  onCardCreated,
}) {
  const key = draftKey(subtopicId, item);
  const [hasDraft, setHasDraft] = useState(() => readDraft(key) !== null);
  const last = attempts[0] && assessmentOf(attempts[0].self_assessment);
  const headingId = `pratica-${item.key}`;
  const openButton = useRef(null);

  // The focused button leaves with the form, so the keyboard goes back to the one that opens it.
  function closeWith(done) {
    flushSync(done);
    openButton.current?.focus();
  }

  return (
    <li className="practice__item" aria-labelledby={headingId}>
      <Stack gap={3}>
        <div id={headingId} className="practice__title">
          {item.kind === "question" ? (
            <QuestionHead item={item} />
          ) : (
            <>
              <h2 className="practice__explanation-title">{item.title}</h2>
              <p className="t-reading practice__explanation-sub">{item.prompt}</p>
            </>
          )}
        </div>
        {open ? (
          <AnswerForm
            item={item}
            subtopicId={subtopicId}
            subtopicName={subtopicName}
            draftStorage={key}
            attempts={attempts}
            mirrorBlocks={mirrorBlocks}
            referenceBlocks={referenceBlocks}
            sources={sources}
            onDraft={setHasDraft}
            onClose={() => closeWith(onClose)}
            onSaved={() => closeWith(onSaved)}
            onCardCreated={onCardCreated}
          />
        ) : (
          <Inline justify="between">
            <Inline gap={2}>
              <p className="t-meta">
                {attempts.length === 0
                  ? "Nenhuma tentativa ainda"
                  : `${attempts.length} ${attempts.length === 1 ? "tentativa" : "tentativas"}, a última:`}
              </p>
              {last && (
                <Badge tone={last.tone} icon={last.icon}>
                  {last.label}
                </Badge>
              )}
              {hasDraft && (
                <Badge tone="info" icon="pencil">
                  Rascunho salvo
                </Badge>
              )}
            </Inline>
            <Button
              ref={openButton}
              variant="secondary"
              iconEnd="arrow-right"
              onClick={() => onOpen(item.key)}
              aria-describedby={headingId}
            >
              {hasDraft ? "Continuar" : "Responder"}
            </Button>
          </Inline>
        )}
        {justSaved && !open && (
          <Inline justify="between" gap={3} className="practice__saved-row">
            <p className="t-meta practice__saved" role="status">
              Tentativa salva.
            </p>
            {nextItem && (
              <Button
                variant="secondary"
                iconEnd="arrow-right"
                onClick={() => onOpen(nextItem.key)}
              >
                Responder próxima ({nextItem.title})
              </Button>
            )}
          </Inline>
        )}
        {/* From here the objective list is not offered again: an open question to redo comes first,
            then the focus step (D-067). */}
        {sessionStep && !open && (
          <Inline justify="end" gap={3} className="practice__session">
            <SessionNext
              variant="secondary"
              skip={["reviews", REDO_HREF, `#/pratica/${subtopicId}`, window.location.hash]}
              fallback={sessionFallback}
            />
          </Inline>
        )}
      </Stack>
    </li>
  );
}

function AnswerForm({
  item,
  subtopicId,
  subtopicName,
  draftStorage,
  attempts,
  mirrorBlocks,
  referenceBlocks,
  sources,
  onDraft,
  onClose,
  onSaved,
  onCardCreated,
}) {
  const [draft, setDraft] = useState(
    () => readDraft(draftStorage) ?? { text: "", submitted: false },
  );
  const [event, setEvent] = useState(null);
  const [busy, setBusy] = useState("open");
  const [error, setError] = useState(null);
  const [storageFailed, setStorageFailed] = useState(false);
  const [creatingCard, setCreatingCard] = useState(false);
  const [cardSaved, setCardSaved] = useState(false);
  const [hintsOpen, setHintsOpen] = useState(0);
  // One mark per key idea, null until the first one is touched.
  const [marks, setMarks] = useState(null);
  const hints = item.question?.hints ?? [];
  const ideas = item.question?.reference_ideas ?? [];
  const suggested = marks && suggestedBy(marks);
  const field = useRef(null);
  const newestHint = useRef(null);
  const revealed = useRef(null);

  const start = useCallback(async () => {
    setBusy("open");
    setError(null);
    try {
      const body =
        item.kind === "question"
          ? { kind: "question", question: item.question.id }
          : { kind: "explanation", subtopic: subtopicId };
      setEvent(await api.post("/api/events/", body));
    } catch (e) {
      setError(`Não foi possível começar. ${e.message}`);
    }
    setBusy(null);
  }, [item, subtopicId]);

  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    start();
  }, [start]);

  useEffect(() => {
    (draft.submitted ? revealed : field).current?.focus();
  }, [draft.submitted]);

  // A hint opens above the field, which may be off the screen on a phone or under a long prompt.
  useEffect(() => {
    newestHint.current?.scrollIntoView({ block: "nearest" });
  }, [hintsOpen]);

  function save(next) {
    const stored =
      next.text || next.submitted ? { ...next, savedAt: new Date().toISOString() } : null;
    setDraft(stored ?? next);
    setStorageFailed(!writeDraft(draftStorage, stored));
    onDraft(stored !== null);
  }

  const assess = useCallback(
    async (value) => {
      // Rating closes the item, and the card being written would go with it.
      if (!event || busy !== null || creatingCard) return;
      setBusy(value);
      setError(null);
      try {
        const attempt = await api.post("/api/attempts/", {
          event: event.id,
          text: draft.text.trim(),
          self_assessment: value,
        });
        writeDraft(draftStorage, null);
        onDraft(false);
        onSaved(attempt);
        return;
      } catch (e) {
        if (e.status === 409) {
          writeDraft(draftStorage, null);
          onDraft(false);
          onSaved(null);
          return;
        }
        setError(`Não foi possível salvar a tentativa. ${e.message}`);
      }
      setBusy(null);
    },
    [event, busy, creatingCard, draft.text, draftStorage, onDraft, onSaved],
  );

  // Number shortcuts 1 (Errei), 2 (Parcial) and 3 (Acertei) once the answer is submitted.
  useEffect(() => {
    if (!draft.submitted) return undefined;
    function onKeyDown(e) {
      if (e.altKey || e.ctrlKey || e.metaKey || e.repeat) return;
      // A checkbox takes no digits, so the shortcuts go on working from the list of ideas.
      if (e.target.closest?.("input:not([type=checkbox]), textarea, select, [contenteditable]")) return;
      const choice = ASSESSMENTS.find((a) => a.key === e.key);
      if (choice) {
        e.preventDefault();
        assess(choice.value);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [draft.submitted, assess]);

  const status = storageFailed
    ? "Não foi possível guardar o rascunho neste navegador."
    : draft.savedAt
      ? `Rascunho salvo às ${time(draft.savedAt)}`
      : undefined;

  if (!draft.submitted) {
    const submitDraft = () => {
      if (draft.text.trim()) save({ ...draft, submitted: true });
    };
    const showHint = () => {
      setHintsOpen(hintsOpen + 1);
      // The button leaves with the last hint, so the keyboard goes back to the answer. The page
      // then scrolls to the hint, not to the field under it.
      if (hintsOpen + 1 === hints.length) field.current?.focus({ preventScroll: true });
    };
    return (
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitDraft();
        }}
      >
        <Stack gap={4}>
          {hints.length > 0 && (
            <div className="practice__hints" aria-live="polite">
              {hints.slice(0, hintsOpen).map((hint, i) => (
                <div
                  key={i}
                  ref={i === hintsOpen - 1 ? newestHint : undefined}
                  className="practice__hint"
                >
                  <p className="practice__subtitle">Dica</p>
                  <Markdown text={hint} />
                </div>
              ))}
            </div>
          )}
          <TextArea
            ref={field}
            label={item.field}
            help="Atalho: Ctrl+Enter envia para comparar com a referência."
            rows={item.rows ?? 8}
            value={draft.text}
            status={status}
            onChange={(e) => save({ ...draft, text: e.target.value })}
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
                e.preventDefault();
                submitDraft();
              }
            }}
          />
          <ActionError>{error}</ActionError>
          <Inline justify="between" className="study__actions">
            <Button variant="tertiary" onClick={onClose}>
              {item.close ?? "Fechar"}
            </Button>
            <Inline gap={2}>
              {hintsOpen < hints.length && (
                <Button variant="tertiary" onClick={showHint}>
                  Pedir uma dica
                </Button>
              )}
              <Button type="submit" disabled={!draft.text.trim()}>
                Enviar {item.noun}
              </Button>
            </Inline>
          </Inline>
        </Stack>
      </form>
    );
  }

  const sourceUrls = sources.map((s) => s.url);
  // A `[n]` note scrolls to `#fonte-n`, so both kinds of answer carry the numbered list.
  const sourceList = sources.length > 0 && (
    <ul className="practice__ref-sources" aria-label="Fontes citadas">
      {sources.map((src, idx) => (
        <li key={src.url} id={`fonte-${idx + 1}`} tabIndex={-1}>
          <a href={src.url} target="_blank" rel="noreferrer">
            [{idx + 1}] {src.label ?? siteName(src.url)}
          </a>
        </li>
      ))}
    </ul>
  );
  const notes = item.kind === "explanation" ? readNotes(subtopicId) : "";
  const ideaMirror = mirrorBlocks.find((b) => b.kind === "Ideia central");
  const summaryMirror = mirrorBlocks.find((b) => b.kind === "Resumo para o caderno");
  const defaultCardFront =
    item.kind === "question"
      ? item.prompt
      : `Qual é a ideia central de ${subtopicName}?`;

  return (
    <Stack gap={5}>
      <div className="practice__compare">
        <Stack gap={4}>
          <section className="practice__user-box" aria-label={item.field}>
            <p className="practice__subtitle">{item.field}</p>
            {/* Diogo's own words, as typed: no Markdown, line breaks kept. */}
            <p className="t-reading study__text">{draft.text}</p>
          </section>
          {notes && (
            <Stack as="section" gap={2} className="practice__user-box" aria-label="Notas da leitura">
              <p className="practice__subtitle">Notas da leitura</p>
              <p className="study__text">{notes}</p>
              <p className="t-meta">Você escreveu estas notas com o texto à vista.</p>
            </Stack>
          )}
        </Stack>

        {item.kind === "question" ? (
          <section className="practice__reference" aria-labelledby={`${item.key}-ref`}>
            <Inline justify="between" gap={2} className="practice__ref-head">
              <p id={`${item.key}-ref`} ref={revealed} tabIndex={-1} className="practice__subtitle">
                Resposta de referência
              </p>
              {item.generatedBy && <GeneratedByBadge by={item.generatedBy} />}
            </Inline>
            {ideas.length > 0 ? (
              <div role="group" aria-labelledby={`${item.key}-ref`} aria-describedby={`${item.key}-ideas`}>
                <p id={`${item.key}-ideas`} className="t-meta">
                  Marque as ideias que aparecem na sua resposta.
                </p>
                {ideas.map((idea, i) => (
                  <label key={i} className="practice__idea">
                    <input
                      type="checkbox"
                      className="study__check"
                      checked={marks?.[i] ?? false}
                      onChange={(e) =>
                        setMarks(ideas.map((_, n) => (n === i ? e.target.checked : (marks?.[n] ?? false))))
                      }
                    />
                    <Markdown text={idea} sources={sourceUrls} item />
                  </label>
                ))}
              </div>
            ) : item.referenceSegments?.length ? (
              <Segments segments={item.referenceSegments} sources={sourceUrls} />
            ) : (
              <div className="t-reading study__body">
                <Markdown text={item.question.reference_answer} sources={sourceUrls} />
              </div>
            )}
            {sourceList}
          </section>
        ) : (
          <section className="practice__reference practice__rubber-duck" aria-labelledby="espelho-subtema">
            <p id="espelho-subtema" ref={revealed} tabIndex={-1} className="practice__subtitle">
              Confira e complete
            </p>
            {ideaMirror || summaryMirror ? (
              <Stack gap={4}>
                <p className="practice__intro">
                  Aqui está o essencial do texto. Veja o que faltou ou ficou diferente e só então
                  avalie. Para completar, escreva outra tentativa quando quiser.
                </p>
                {ideaMirror && (
                  <div>
                    <p className="t-meta practice__mirror-label">Ideia central</p>
                    <Segments segments={ideaMirror.segments} sources={sourceUrls} />
                  </div>
                )}
                {summaryMirror && (
                  <div>
                    <p className="t-meta practice__mirror-label">Resumo para o caderno</p>
                    <Segments segments={summaryMirror.segments} sources={sourceUrls} />
                  </div>
                )}
              </Stack>
            ) : (
              <p className="t-meta">
                Compare com a <a href={`#/estudo/${subtopicId}`}>leitura deste subtema</a> e volte
                para avaliar. {storageFailed ? status : "O que você escreveu fica guardado."}
              </p>
            )}
            <ul className="practice__duck-checks">
              <li>Expliquei a ideia central sem depender de decorar frases prontas?</li>
              <li>Mostrei como funciona na prática ou dei um exemplo concreto?</li>
              <li>Evitei os enganos mais comuns deste tópico?</li>
            </ul>
            {sourceList}
          </section>
        )}
      </div>

      {referenceBlocks.length > 0 && (
        <details className="practice__lookup">
          <summary>Conferir Explicação e Exemplos do subtema</summary>
          <div className="practice__lookup-body">
            {referenceBlocks.map((blk) => (
              <section key={blk.order} className="practice__lookup-section">
                <h3>{blk.heading}</h3>
                <Segments segments={blk.segments} sources={sourceUrls} />
              </section>
            ))}
          </div>
        </details>
      )}

      {attempts.length > 0 && (
        <details className="practice__history">
          <summary>Tentativas anteriores ({attempts.length})</summary>
          <ol className="practice__attempts">
            {attempts.map((a) => {
              const { label, icon, tone } = assessmentOf(a.self_assessment);
              return (
                <li key={a.id}>
                  <Inline gap={2}>
                    <p className="t-meta">{dateTime(a.created_at)}</p>
                    <Badge tone={tone} icon={icon}>
                      {label}
                    </Badge>
                  </Inline>
                  <p className="study__text">{a.text}</p>
                </li>
              );
            })}
          </ol>
        </details>
      )}

      {creatingCard ? (
        <QuickCardFromPractice
          subtopicId={subtopicId}
          initialFront={defaultCardFront}
          onCancel={() => setCreatingCard(false)}
          onCreated={() => {
            setCreatingCard(false);
            setCardSaved(true);
            onCardCreated?.();
          }}
        />
      ) : (
        <Inline justify="between" gap={3} className="practice__card-bridge">
          {cardSaved ? (
            <p className="t-meta practice__saved" role="status">
              Cartão criado na revisão deste subtema.
            </p>
          ) : (
            <span className="t-meta">Errou ou ficou em dúvida em um detalhe?</span>
          )}
          <Button
            variant="tertiary"
            icon="cards"
            onClick={() => {
              setCardSaved(false);
              setCreatingCard(true);
            }}
          >
            Criar cartão deste ponto
          </Button>
        </Inline>
      )}

      <fieldset className="practice__assess">
        <legend>Como foi a sua {item.noun}?</legend>
        {creatingCard && <p className="t-meta">Salve ou cancele o cartão antes de avaliar.</p>}
        <ActionError>{error}</ActionError>
        <Inline gap={3}>
          {ASSESSMENTS.map((a) => (
            <Button
              key={a.value}
              variant="secondary"
              icon={a.icon}
              loading={busy === a.value}
              disabled={!event || creatingCard || (busy !== null && busy !== a.value)}
              className={a === suggested ? "practice__suggested" : undefined}
              aria-describedby={a === suggested ? `${item.key}-sugestao` : undefined}
              onClick={() => assess(a.value)}
            >
              {a.label} <kbd>{a.key}</kbd>
            </Button>
          ))}
        </Inline>
        {/* Under the buttons, so they stay where they are when the line appears. */}
        {ideas.length > 0 && (
          <p id={`${item.key}-sugestao`} className="practice__suggestion" role="status">
            {suggested && (
              <>
                Pelas ideias marcadas: <strong>{suggested.label}</strong>. A avaliação é sua.
              </>
            )}
          </p>
        )}
        <p className="t-meta">Atalhos: 1 errei, 2 parcial e 3 acertei.</p>
        {!event && busy === null && (
          <Button variant="tertiary" onClick={start}>
            Tentar começar de novo
          </Button>
        )}
      </fieldset>
    </Stack>
  );
}

function QuickCardFromPractice({ subtopicId, initialFront, onCancel, onCreated }) {
  const [front, setFront] = useState(initialFront);
  // A manual card enters review at once, so Diogo writes its answer: nothing is copied from a
  // reference he has not checked (D-052).
  const [back, setBack] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  async function submit(e) {
    e.preventDefault();
    if (!front.trim() || !back.trim()) {
      setError("Preencha a frente e o verso do cartão.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await api.post("/api/flashcards/", {
        subtopic: subtopicId,
        front: front.trim(),
        back: back.trim(),
      });
      notifyCountsChanged();
      onCreated();
    } catch (failure) {
      setError(`Não foi possível criar o cartão. ${failure.message}`);
    }
    setSaving(false);
  }

  return (
    <Stack as="form" gap={3} onSubmit={submit} className="practice__quick-card">
      <p className="practice__subtitle">Novo cartão para fixar este ponto</p>
      <TextArea
        label="Frente"
        rows={2}
        value={front}
        onChange={(e) => setFront(e.target.value)}
      />
      <TextArea
        label="Verso"
        rows={3}
        value={back}
        onChange={(e) => setBack(e.target.value)}
      />
      <ActionError>{error}</ActionError>
      <Inline gap={3}>
        <Button type="submit" variant="secondary" icon="check" loading={saving} loadingLabel="Criando…">
          Salvar cartão
        </Button>
        <Button variant="tertiary" onClick={onCancel}>
          Cancelar
        </Button>
      </Inline>
    </Stack>
  );
}
