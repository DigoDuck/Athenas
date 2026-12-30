import { forwardRef, useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

import { api } from "../api.js";
import CompletionSuggestion from "./CompletionSuggestion.jsx";
import {
  Badge,
  Breadcrumb,
  Button,
  Callout,
  calloutBody,
  GeneratedByBadge,
  Icon,
  Inline,
  Markdown,
  markdownLinks,
  safeUrl,
  Panel,
  ProgressBar,
  Stack,
  StateMessage,
  TextArea,
} from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import SubtopicHeader, { NextUpActions, SubtopicParts } from "./SubtopicHeader.jsx";
import { FocusToggle, useFocusMode } from "./useFocusMode.jsx";
import { WHY } from "./why.js";
import "./study.css";

export { SubtopicParts };

const SCALE_KEY = "athenas:escala-leitura";
const SCALES = [1, 1.1, 1.2];

const ASSESSMENT_BADGE = {
  right: { label: "Acertei", tone: "success", icon: "check-circle" },
  partial: { label: "Parcial", tone: "warning", icon: "circle" },
  wrong: { label: "Errei", tone: "neutral", icon: "close" },
};

function readScale() {
  try {
    const idx = Number(localStorage.getItem(SCALE_KEY));
    return idx >= 0 && idx < SCALES.length ? idx : 0;
  } catch {
    return 0;
  }
}

// Whether Prática holds an explanation still being written, or notes typed here before D-068, when
// both shared this key.
function hasExplanationDraft(subtopicId) {
  try {
    const draft = JSON.parse(localStorage.getItem(`athenas:pratica:${subtopicId}:explicacao`));
    return Boolean(draft?.text?.trim());
  } catch {
    return false;
  }
}

// Notes typed with the text in view, apart from the explanation's draft so they never show up as a
// ready recall (D-068). Prática shows them again once the recall is sent.
const notesKey = (subtopicId) => `athenas:notas:${subtopicId}`;

export function readNotes(subtopicId) {
  try {
    return localStorage.getItem(notesKey(subtopicId)) ?? "";
  } catch {
    return "";
  }
}

function writeNotes(subtopicId, text) {
  try {
    if (text.trim()) localStorage.setItem(notesKey(subtopicId), text);
    else localStorage.removeItem(notesKey(subtopicId));
    return true;
  } catch {
    return false;
  }
}

// Extracts `###` subheadings from a block's text segments so long explanations show in the outline.
function extractSubheadings(block) {
  const headings = [];
  for (const seg of block.segments ?? []) {
    if (seg.kind !== "text") continue;
    for (const line of seg.text.split("\n")) {
      const m = line.trim().match(/^###\s+(.+)$/);
      if (m) headings.push(m[1].replace(/[*_`]/g, "").trim());
    }
  }
  return headings;
}

// Reading: the whole subtopic on one sheet, in document order (spec 4.8.1, DECISIONS.md D-051).
// Each section still has its own reading event (D-020): it starts when the section reaches the
// reader and completes once its end is read through, while programmatic jumps guard against
// marking skipped sections read by accident.
export default function Study({ subtopicId }) {
  const [reading, setReading] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [error, setError] = useState(null);
  const [current, setCurrent] = useState(null);
  const [focusMode, toggleFocusMode] = useFocusMode();
  const [scaleIndex, setScaleIndex] = useState(readScale);
  const [inspectedNote, setInspectedNote] = useState(null);
  const [returnAnchor, setReturnAnchor] = useState(null);

  const sections = useRef(new Map());
  const events = useRef(new Map());
  const done = useRef(new Set());
  const reached = useRef(new Set());
  const refreshes = useRef(0);
  const jumping = useRef(false);
  const jumpTimer = useRef(null);
  const jumpRelease = useRef(null);
  const recheckEnds = useRef(null);
  const focusToggle = useRef(null);
  const [toggleInView, setToggleInView] = useState(true);
  const offer = useRef(null);
  // The check opened from the offer, also in another tab, where this page's address stays.
  const tookCheck = useRef(false);

  const fetchReading = useCallback(
    () => api.get(`/api/subtopics/${subtopicId}/reading/`),
    [subtopicId],
  );

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      setReading(await fetchReading());
    } catch (e) {
      setLoadError(e);
    }
  }, [fetchReading]);

  useEffect(() => {
    fetchReading().then(setReading, setLoadError);
  }, [fetchReading, subtopicId]);

  function changeScale(next) {
    const clamped = Math.max(0, Math.min(SCALES.length - 1, next));
    setScaleIndex(clamped);
    try {
      localStorage.setItem(SCALE_KEY, String(clamped));
    } catch {
      // Kept in memory only.
    }
  }

  // `lookup` is a trip to a source and back: it reads nothing, so it never marks where it lands.
  // The guard holds until the scroll ends, since a long smooth scroll outlasts any fixed delay.
  const guardJump = useCallback((fn, lookup = false) => {
    jumping.current = true;
    clearTimeout(jumpTimer.current);
    window.removeEventListener("scrollend", jumpRelease.current);
    const release = () => {
      clearTimeout(jumpTimer.current);
      window.removeEventListener("scrollend", release);
      jumping.current = false;
      // The observer stays silent for ends that were already on screen when the jump landed.
      if (!lookup) recheckEnds.current?.();
    };
    jumpRelease.current = release;
    window.addEventListener("scrollend", release);
    fn();
    // A jump that does not move fires no scrollend; Chromium caps a smooth scroll near 1.5 s.
    jumpTimer.current = setTimeout(release, 2000);
  }, []);

  useEffect(
    () => () => {
      clearTimeout(jumpTimer.current);
      window.removeEventListener("scrollend", jumpRelease.current);
    },
    [],
  );

  // One event per section and visit; a failed start is retried the next time it is needed.
  const start = useCallback(
    (order) => {
      reached.current.add(order);
      if (!events.current.has(order)) {
        const event = api.post("/api/events/", {
          kind: "reading",
          subtopic: subtopicId,
          block_order: order,
        });
        event.catch(() => events.current.delete(order));
        events.current.set(order, event);
      }
      return events.current.get(order);
    },
    [subtopicId],
  );

  const finish = useCallback(
    async (order) => {
      if (done.current.has(order)) return;
      done.current.add(order);
      try {
        const event = await start(order);
        await api.post(`/api/events/${event.id}/complete/`);
      } catch (e) {
        // 409: it was already completed and only the answer got lost, so asking again never ends.
        if (e.status !== 409) {
          done.current.delete(order);
          setError(`Não foi possível registrar a leitura. ${e.message}`);
          return;
        }
      }
      // Two sections finished together ask twice: an older answer never replaces a newer one.
      const asked = (refreshes.current += 1);
      const fresh = await fetchReading().catch(() => null);
      if (!fresh || asked !== refreshes.current) return;
      // The offer of the check goes with the first mark; the text stays where the reader has it.
      const node = offer.current && sections.current.get(order);
      const before = node?.getBoundingClientRect().top;
      flushSync(() => setReading(fresh));
      if (node && !offer.current) {
        window.scrollBy({ top: node.getBoundingClientRect().top - before, behavior: "instant" });
      }
    },
    [start, fetchReading],
  );

  const ready = reading !== null;
  // After the first load: back to where reading stopped, then follow the reader.
  useEffect(() => {
    if (!ready) return;
    const placed = [...sections.current.entries()];
    if (placed.length === 0) return;
    // While the check is offered, and after one that stopped with nothing read yet, the reading
    // opens at its start (D-087): a section merely reached must not scroll the offer away.
    const fromStart =
      offer.current !== null ||
      (reading.check?.state === "failed" && reading.progress.blocks_read === 0);
    const resume = fromStart
      ? undefined
      : placed.filter(([order]) => order <= reading.resume_block_order).at(-1);
    if (resume && resume[0] > 0) {
      guardJump(() => resume[1].scrollIntoView({ block: "start" }));
    }

    // The section whose top passed the upper third of the window is the one being read.
    let frame = 0;
    const spy = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const line = window.innerHeight / 3;
        const above = placed.filter(([, node]) => node.getBoundingClientRect().top < line);
        const [order] = above.at(-1) ?? placed[0];
        setCurrent(order);
        if (!jumping.current) start(order);
      });
    };
    spy();
    document.addEventListener("scroll", spy, { capture: true, passive: true });

    // The first section often fits the window, and marking it read on arrival would take the offer
    // of the check away unseen (D-087). So marks wait until the offer leaves the screen and the
    // scroll that did it stops, or until the person leaves the reading by another way than the
    // check, so that ignoring the offer marks what it always did.
    let holding = offer.current !== null;
    const held = new Set();
    let releaseTimer;
    const release = () => {
      clearTimeout(releaseTimer);
      window.removeEventListener("scrollend", release);
      holding = false;
      held.forEach(finish);
      held.clear();
    };
    // Also on a reload or a closed tab, where no cleanup runs: the browser finishes the requests.
    const leave = (event) => {
      const toCheck = window.location.hash.startsWith(`#/pratica/${subtopicId}?conferir=1`);
      if (tookCheck.current || toCheck) return [];
      // A page the browser keeps and shows again would still have its offer: it loads anew.
      if (event?.persisted && held.size) {
        window.addEventListener("pageshow", () => window.location.reload(), { once: true });
      }
      const sent = [...held].map((order) =>
        start(order)
          .then((started) => api.post(`/api/events/${started.id}/complete/`, undefined, true))
          .catch(() => {}),
      );
      held.clear();
      return sent;
    };
    window.addEventListener("pagehide", leave);
    // Signing out waits for these marks, which the session it ends would refuse (App.jsx).
    const signingOut = (event) => event.detail.push(...leave());
    window.addEventListener("athenas:signing-out", signingOut);
    const letGo = () => {
      window.addEventListener("scrollend", release);
      releaseTimer ??= setTimeout(release, 2000);
    };
    const offerLeaves = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) letGo();
    });
    if (holding) offerLeaves.observe(offer.current);

    // A section's end on screen means it was read through, except while a programmatic jump flies past it.
    const readThrough = (end) => {
      const order = Number(end.dataset.order);
      const node = sections.current.get(order);
      const topVisible = node && node.getBoundingClientRect().top >= -40;
      if (!reached.current.has(order) && !topVisible) return;
      if (!holding) return void finish(order);
      // Only the mark waits: the event starts now, so "where I stopped" keeps the order of the visit.
      held.add(order);
      start(order);
    };
    const ends = new IntersectionObserver((entries) =>
      entries.forEach((entry) => {
        if (entry.isIntersecting && !jumping.current) readThrough(entry.target);
      }),
    );
    const endNodes = document.querySelectorAll(".study__end");
    endNodes.forEach((node) => ends.observe(node));
    recheckEnds.current = () => {
      spy();
      endNodes.forEach((end) => {
        const { top, bottom } = end.getBoundingClientRect();
        if (bottom >= 0 && top <= window.innerHeight) readThrough(end);
      });
    };
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("scroll", spy, { capture: true });
      ends.disconnect();
      offerLeaves.disconnect();
      clearTimeout(releaseTimer);
      window.removeEventListener("scrollend", release);
      recheckEnds.current = null;
      window.removeEventListener("pagehide", leave);
      window.removeEventListener("athenas:signing-out", signingOut);
      leave();
    };
    // Only once per visit: later fetches refresh the read marks, never the position.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);

  useEffect(() => {
    if (!focusMode || !focusToggle.current) return;
    const seen = new IntersectionObserver(([entry]) => setToggleInView(entry.isIntersecting));
    seen.observe(focusToggle.current);
    return () => seen.disconnect();
  }, [focusMode, ready]);

  // Escape closes the source inspector first; in the capture phase, so focus mode sees it handled.
  useEffect(() => {
    if (!inspectedNote) return undefined;
    function onKeyDown(e) {
      if (e.altKey || e.ctrlKey || e.metaKey || e.repeat || e.key !== "Escape") return;
      e.preventDefault();
      setInspectedNote(null);
      inspectedNote.anchor?.focus();
    }
    window.addEventListener("keydown", onKeyDown, { capture: true });
    return () => window.removeEventListener("keydown", onKeyDown, { capture: true });
  }, [inspectedNote]);

  if (loadError || !reading) {
    const missing = loadError?.status === 404;
    return (
      <Stack gap={6}>
        <Breadcrumb items={[{ label: "Biblioteca", href: "#/biblioteca" }, { label: "Estudo" }]} />
        <Inline justify="between">
          <h1>Estudo</h1>
          <FocusToggle focusMode={focusMode} onToggle={toggleFocusMode} />
        </Inline>
        {missing ? (
          <StateMessage
            kind="error"
            title="Este subtema não existe mais."
            action={<Button href="#/biblioteca">Voltar à Biblioteca</Button>}
          >
            Escolha outro subtema na Biblioteca.
          </StateMessage>
        ) : loadError ? (
          <StateMessage
            kind="error"
            title="Não foi possível carregar a leitura."
            action={<Button onClick={load}>Tentar novamente</Button>}
          >
            {loadError.message}
          </StateMessage>
        ) : (
          <p className="t-meta">Carregando…</p>
        )}
      </Stack>
    );
  }

  const { blocks } = reading;
  const sources = markdownLinks(
    blocks
      .filter((b) => b.kind === "Fontes")
      .flatMap((b) => b.segments.map((s) => s.text))
      .join("\n"),
  );
  const unread = blocks.filter((b) => !b.read_at);
  const pendingCards = reading.progress?.cards_pending ?? 0;
  const activeCards = reading.progress?.cards_active ?? 0;
  const totalCards = pendingCards + activeCards;
  const ideaBlock = blocks.find((b) => b.kind === "Ideia central");
  const offersCheck =
    reading.check?.state === "open" &&
    unread.length === blocks.length &&
    reading.study_status !== "completed";

  function jump(order, subheadingIndex = null) {
    const sectionNode = sections.current.get(order);
    if (!sectionNode) return;
    setReturnAnchor(null);
    guardJump(() => {
      if (subheadingIndex !== null) {
        const subNodes = sectionNode.querySelectorAll("h3");
        if (subNodes[subheadingIndex]) {
          subNodes[subheadingIndex].scrollIntoView({ behavior: "smooth", block: "start" });
          reached.current.add(order);
          start(order);
          return;
        }
      }
      sectionNode.scrollIntoView({ behavior: "smooth", block: "start" });
      reached.current.add(order);
      start(order);
    });
  }

  function onCiteClick(number, anchor) {
    const source = sources[number - 1];
    if (!source) return;
    setInspectedNote({ number, source, anchor });
  }

  function jumpToBibliography() {
    if (!inspectedNote) return;
    const target = document.getElementById(`fonte-${inspectedNote.number}`);
    const origin = inspectedNote.anchor;
    setInspectedNote(null);
    if (!target) return;
    setReturnAnchor(origin);
    guardJump(() => {
      target.scrollIntoView({ behavior: "smooth", block: "center" });
      target.focus({ preventScroll: true });
    }, true);
  }

  function backToQuote() {
    if (!returnAnchor) return;
    const anchor = returnAnchor;
    setReturnAnchor(null);
    guardJump(() => {
      anchor.scrollIntoView({ behavior: "smooth", block: "center" });
      anchor.focus({ preventScroll: true });
    }, true);
  }

  return (
    <div
      className="study"
      style={scaleIndex > 0 ? { "--study-scale": SCALES[scaleIndex] } : undefined}
    >
      <SubtopicHeader
        subtopicId={subtopicId}
        current="estudo"
        data={reading}
        provenanceNote="Confira o conteúdo nas fontes numeradas: clique no número para inspecionar sem perder o parágrafo."
        actions={
          blocks.length > 0 && (
            <Inline gap={2} className="study__controls">
              <div className="study__scale" role="group" aria-label="Tamanho do texto de leitura">
                <button
                  type="button"
                  className="study__scale-btn"
                  disabled={scaleIndex === 0}
                  aria-label="Diminuir tamanho do texto"
                  onClick={() => changeScale(scaleIndex - 1)}
                >
                  A-
                </button>
                <button
                  type="button"
                  className="study__scale-btn"
                  disabled={scaleIndex === SCALES.length - 1}
                  aria-label="Aumentar tamanho do texto"
                  onClick={() => changeScale(scaleIndex + 1)}
                >
                  A+
                </button>
              </div>
              <FocusToggle ref={focusToggle} focusMode={focusMode} onToggle={toggleFocusMode} />
            </Inline>
          )
        }
      />
      {blocks.length === 0 ? (
        <div className="study__column">
          <StateMessage
            title="Este subtema ainda não tem conteúdo."
            action={<Button href="#/biblioteca">Voltar à Biblioteca</Button>}
          >
            Cole o Markdown dele em Conteúdo, na Biblioteca, e volte aqui para estudar.
          </StateMessage>
        </div>
      ) : (
        <>
          <Panel as="article" raised className="study__column study__sheet" aria-label="Texto do subtema">
            {offersCheck && (
              <div ref={offer} className="study__offer">
                <div>
                  <p>
                    Já sabe este assunto? Responda a {reading.check.questions.length} perguntas de
                    memória.
                  </p>
                  <p className="t-meta">{WHY.check}</p>
                </div>
                <Button
                  variant="secondary"
                  href={`#/pratica/${subtopicId}?conferir=1`}
                  iconEnd="arrow-right"
                  onClick={() => (tookCheck.current = true)}
                  onAuxClick={() => (tookCheck.current = true)}
                >
                  Já conheço isto
                </Button>
              </div>
            )}
            {blocks.map((block) => (
              <Section
                key={block.order}
                block={block}
                sources={sources}
                questions={reading.questions ?? []}
                subtopicId={subtopicId}
                cards={totalCards}
                pendingCards={pendingCards}
                onCiteClick={onCiteClick}
                ref={(node) =>
                  node ? sections.current.set(block.order, node) : sections.current.delete(block.order)
                }
              />
            ))}
            <ActionError>{error}</ActionError>
            <footer className="study__finish">
              {unread.length > 0 && (
                <p className="t-meta">
                  {unread.length === 1
                    ? "1 seção ainda não foi lida até o fim."
                    : `${unread.length} seções ainda não foram lidas até o fim.`}{" "}
                  <button type="button" className="study__link" onClick={() => jump(unread[0].order)}>
                    Ir para a primeira
                  </button>
                </p>
              )}
              {(unread.length === 0 || reading.completion_suggested) && (
                <CompletionSuggestion
                  // Remounts once completed, so the panel below is the only one with next steps.
                  key={`${reading.study_status}:${reading.completion_reason}`}
                  subtopicId={subtopicId}
                  onCompleted={load}
                  variant="secondary"
                />
              )}
              <RecallPanel reading={reading} subtopicId={subtopicId} pendingCards={pendingCards} />
            </footer>
          </Panel>
          <Aside
            blocks={blocks}
            current={current}
            onJump={jump}
            subtopicId={subtopicId}
            ideaBlock={ideaBlock}
            exitHidden={toggleInView}
            onExitFocus={
              focusMode
                ? (e) => {
                    // This button leaves with focus mode. From the keyboard (detail 0) the header
                    // toggle keeps the place; after a pointer click Space goes back to the text.
                    if (e.detail === 0) focusToggle.current?.focus({ preventScroll: true });
                    toggleFocusMode();
                  }
                : null
            }
          />
        </>
      )}

      {inspectedNote && (
        <div
          className="study__cite-inspector"
          role="region"
          aria-label={`Fonte ${inspectedNote.number}`}
        >
          <div className="study__cite-head">
            <span className="study__cite-num">[{inspectedNote.number}]</span>
            <div className="study__cite-info">
              <p className="study__cite-title">
                {inspectedNote.source.label ?? siteName(inspectedNote.source.url)}
              </p>
              <p className="t-meta study__cite-url">{inspectedNote.source.url}</p>
            </div>
            <button
              type="button"
              className="study__cite-close"
              aria-label="Fechar fonte"
              onClick={() => {
                const anchor = inspectedNote.anchor;
                setInspectedNote(null);
                anchor?.focus();
              }}
            >
              <Icon name="close" size={18} />
            </button>
          </div>
          <Inline gap={3}>
            <a
              className="ui-button ui-button--secondary study__cite-btn"
              href={inspectedNote.source.url}
              target="_blank"
              rel="noreferrer"
            >
              Abrir fonte <Icon name="external-link" size={18} />
            </a>
            <Button variant="tertiary" onClick={jumpToBibliography}>
              Ver na lista de Fontes
            </Button>
          </Inline>
        </div>
      )}

      {returnAnchor && !inspectedNote && (
        <div className="study__return-pill">
          <Button variant="secondary" icon="arrow-left" onClick={backToQuote}>
            Voltar ao trecho citado
          </Button>
        </div>
      )}
    </div>
  );
}

const Section = forwardRef(function Section(
  { block, sources, questions, subtopicId, cards, pendingCards, onCiteClick },
  ref,
) {
  const title = block.heading || "Introdução";
  const end = <span className="study__end" data-order={block.order} aria-hidden="true" />;
  const sourceUrls = sources.map((s) => s.url);

  if (block.kind === "Flashcards") {
    const subtitle =
      pendingCards > 0
        ? `${pendingCards} ${pendingCards === 1 ? "cartão aguarda" : "cartões aguardam"} sua conferência antes de entrar na revisão.`
        : cards > 0
          ? `${cards === 1 ? "1 cartão ativo" : `${cards} cartões ativos`} para lembrar o essencial sem consultar.`
          : "Os cartões guardam o essencial para lembrar sem consultar.";
    return (
      <section ref={ref} className="study__section study__cards-teaser" aria-label="Cartões">
        <Icon name="cards" size={30} />
        <div>
          <p className="study__teaser-title">Revisão deste subtema</p>
          <p className="t-meta">{subtitle}</p>
        </div>
        <Button variant="secondary" href={`#/cartoes/${subtopicId}`} iconEnd="arrow-right">
          {pendingCards > 0 ? "Conferir cartões" : "Abrir cartões"}
        </Button>
        {end}
      </section>
    );
  }

  if (block.kind === "Fontes") {
    // A source with no link, like the person's own text (D-064), has no number to be cited by.
    const unlinked = block.segments
      .filter((s) => s.kind === "text")
      .flatMap((s) => s.text.split("\n"))
      .filter((line) => /^[^#]/.test(line.trim()) && !markdownLinks(line).length)
      .map((line) => line.replace(/^\s*([-*+]|\d+[.)])\s+/, ""));
    return (
      <section
        ref={ref}
        className="study__section"
        data-kind="Fontes"
        aria-labelledby={`secao-${block.order}`}
      >
        <h2 id={`secao-${block.order}`}>{title}</h2>
        {sources.length ? (
          <>
            <ol className="study__bibliography">
              {sources.map(({ url, label }, index) => (
                <li key={url} id={`fonte-${index + 1}`} tabIndex={-1}>
                  <a href={url} target="_blank" rel="noreferrer">
                    {label ?? siteName(url)}
                  </a>
                  <span className="t-meta">{url}</span>
                </li>
              ))}
            </ol>
            {unlinked.length > 0 && (
              <ul className="study__bibliography">
                {unlinked.map((line) => (
                  <li key={line}>
                    <Markdown text={line} />
                  </li>
                ))}
              </ul>
            )}
          </>
        ) : (
          <Segments segments={block.segments} />
        )}
        {end}
      </section>
    );
  }

  if (block.kind === "Prática" && questions.length > 0) {
    return (
      <section
        ref={ref}
        className="study__section"
        data-kind="Prática"
        aria-labelledby={`secao-${block.order}`}
      >
        <Inline justify="between" align="baseline" className="study__practice-head">
          <h2 id={`secao-${block.order}`}>{title}</h2>
          <span className="t-meta">Responda sem consultar para testar o que ficou</span>
        </Inline>
        {/* The block as written: its intro and every prompt, including those with no reference. */}
        <Segments segments={block.segments} sources={sourceUrls} onCiteClick={onCiteClick} />
        <ol className="study__practice-preview" aria-label="Responder na Prática">
          {questions.map((q) => {
            const badge = q.last_assessment && ASSESSMENT_BADGE[q.last_assessment];
            return (
              <li key={q.id} className="study__practice-card">
                <span className="study__practice-prompt study__practice-label">{q.label}</span>
                <Inline gap={3}>
                  {badge ? (
                    <Badge tone={badge.tone} icon={badge.icon}>
                      {badge.label}
                    </Badge>
                  ) : (
                    <span className="t-meta">Sem tentativa</span>
                  )}
                  <Button
                    variant="secondary"
                    href={`#/pratica/${subtopicId}?item=p${q.id}`}
                    iconEnd="arrow-right"
                  >
                    {q.attempts_count > 0 ? "Nova tentativa" : `Responder ${q.label}`}
                  </Button>
                </Inline>
              </li>
            );
          })}
        </ol>
        {end}
      </section>
    );
  }

  return (
    <section
      ref={ref}
      className="study__section"
      data-kind={block.kind}
      aria-labelledby={`secao-${block.order}`}
    >
      <Inline justify="between" align="baseline">
        {/* Text before the first heading is an extra block with no heading (D-014). */}
        <h2 id={`secao-${block.order}`} className={block.heading ? undefined : "visually-hidden"}>
          {title}
        </h2>
        {block.kind === "Resumo para o caderno" && (
          <a className="t-meta study__section-action" href={`#/caderno/${subtopicId}`}>
            Abrir Modo caderno
          </a>
        )}
      </Inline>
      <Segments segments={block.segments} sources={sourceUrls} onCiteClick={onCiteClick} />
      {block.kind === "Prática" && (
        <Button variant="secondary" href={`#/pratica/${subtopicId}`} iconEnd="arrow-right">
          Responder na Prática
        </Button>
      )}
      {end}
    </section>
  );
});

// The reading ends in recall (DECISIONS.md D-068): Prática's own explanation form, which leaves the
// text behind. It never holds anyone back, and once an explanation exists it is only offered again.
function RecallPanel({ reading, subtopicId, pendingCards }) {
  const recall = `#/pratica/${subtopicId}?item=explicacao&de=leitura`;
  if (reading.study_status === "completed") {
    return (
      <>
        <p className="t-meta">
          Subtema concluído. Você pode reler qualquer seção, escrever o que lembra ou seguir adiante.
        </p>
        <Inline gap={3}>
          <NextUpActions
            nextUp={reading.next_up}
            pendingCards={pendingCards}
            subtopicId={subtopicId}
            closing={reading.studied_today}
          />
          <Button variant="tertiary" icon="pencil" href={recall}>
            Escrever o que lembro
          </Button>
        </Inline>
      </>
    );
  }
  const { explained } = reading;
  // With no question to answer, Prática would only hold the step being skipped.
  const [onwardHref, onwardName] =
    reading.questions.length > 0
      ? [`#/pratica/${subtopicId}`, "as perguntas"]
      : [`#/cartoes/${subtopicId}`, "os cartões"];
  return (
    <section className="study__recall" aria-labelledby="recordar">
      <h2 id="recordar">O que ficou da leitura?</h2>
      <p>
        {explained
          ? `Você já escreveu o que lembra deste subtema. Siga para ${onwardName} ou escreva de novo, sem olhar o texto.`
          : "O texto sai da tela e você escreve o que lembra: dois ou três minutos bastam. Depois ele volta, para você conferir e completar."}
      </p>
      {!explained && <p className="t-meta">{WHY.recall}</p>}
      <Inline gap={3}>
        {!explained && (
          <Button href={recall} iconEnd="arrow-right">
            Escrever o que lembro
          </Button>
        )}
        <Button
          variant={explained ? "primary" : "tertiary"}
          href={onwardHref}
          iconEnd={explained ? "arrow-right" : undefined}
        >
          {explained ? "Seguir" : "Pular"} para {onwardName}
        </Button>
        {explained && (
          <Button variant="tertiary" icon="pencil" href={recall}>
            Escrever de novo
          </Button>
        )}
      </Inline>
    </section>
  );
}

// Beside the text: where the reader is, what was read, a peek at the key idea, and the notes.
function Aside({ blocks, current, onJump, subtopicId, ideaBlock, onExitFocus, exitHidden }) {
  const listed = blocks.filter((b) => b.kind !== "Flashcards");
  const read = listed.filter((b) => b.read_at).length;

  return (
    <aside className="study__aside" aria-label="Apoio ao estudo">
      <nav className="study__outline-nav" aria-label="Seções do subtema">
        <div className="study__aside-head">
          <p className="study__aside-title">Neste subtema</p>
          {onExitFocus && (
            // Focus mode hides the navigation and the header scrolls away; the sticky outline then
            // repeats the way out.
            <Button
              variant="secondary"
              icon="minimize"
              className="study__focus-exit"
              data-print="hide"
              data-hidden={exitHidden ? "" : undefined}
              aria-label="Sair do foco (F)"
              title="Sair do foco"
              onClick={onExitFocus}
            >
              <kbd>F</kbd>
            </Button>
          )}
        </div>
        <ProgressBar value={read} max={listed.length} unit="lidas" label="Seções lidas" />
        <ol className="study__outline">
          {listed.map((b) => {
            const subs = b.kind === "Explicação" ? extractSubheadings(b) : [];
            const isActive = b.order === current;
            return (
              <li key={b.order}>
                <button
                  type="button"
                  className="study__outline-item"
                  aria-current={isActive ? "location" : undefined}
                  data-read={b.read_at ? "" : undefined}
                  onClick={() => onJump(b.order)}
                >
                  <Icon name={b.read_at ? "check-circle" : "circle"} size={20} />
                  <span>{b.heading || "Introdução"}</span>
                  {b.read_at && <span className="visually-hidden"> (lida)</span>}
                </button>
                {subs.length > 0 && (
                  <ol className="study__suboutline">
                    {subs.map((sub, idx) => (
                      <li key={idx}>
                        <button
                          type="button"
                          className="study__suboutline-item"
                          onClick={() => onJump(b.order, idx)}
                        >
                          {sub}
                        </button>
                      </li>
                    ))}
                  </ol>
                )}
              </li>
            );
          })}
        </ol>
      </nav>

      <div className="study__tools">
        {ideaBlock && (
          <details className="study__tool-card">
            <summary className="study__tool-summary">
              <Icon name="info" size={20} />
              <span>Relembrar Ideia central</span>
              <Icon name="chevron-down" size={18} className="study__chevron" />
            </summary>
            <div className="study__tool-body study__idea-preview">
              <Segments segments={ideaBlock.segments} />
            </div>
          </details>
        )}

        <ReadingNotes key={subtopicId} subtopicId={subtopicId} />

        <ul className="study__support">
          <li>
            <ReviewFlag subtopicId={subtopicId} />
          </li>
        </ul>
      </div>
    </aside>
  );
}

function ReadingNotes({ subtopicId }) {
  const [text, setText] = useState(() => readNotes(subtopicId));
  // null until something is typed, then whether the browser kept it.
  const [saved, setSaved] = useState(null);
  const [draftWaiting] = useState(() => hasExplanationDraft(subtopicId));
  // Opens by itself only when something is waiting; afterwards it stays as the reader leaves it.
  const [open, setOpen] = useState(() => Boolean(text.trim()) || draftWaiting);

  function onChange(e) {
    const next = e.target.value;
    setText(next);
    setSaved(writeNotes(subtopicId, next));
  }

  return (
    <details
      className="study__tool-card"
      open={open}
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="study__tool-summary">
        <Icon name="pencil" size={20} />
        <span>Notas da leitura</span>
        <Icon name="chevron-down" size={18} className="study__chevron" />
      </summary>
      <div className="study__tool-body">
        <TextArea
          label="Suas notas"
          help="Ficam guardadas neste navegador e aparecem na Prática depois que você enviar o que lembra."
          rows={4}
          value={text}
          status={
            saved === false
              ? "Não foi possível guardar as notas neste navegador."
              : saved && text.trim()
                ? "Notas salvas."
                : undefined
          }
          onChange={onChange}
        />
        {draftWaiting && (
          <p className="t-meta">
            O rascunho da sua explicação está guardado na Prática.{" "}
            <a href={`#/pratica/${subtopicId}?item=explicacao`}>Continuar o rascunho</a>
          </p>
        )}
      </div>
    </details>
  );
}

// "Marcado para revisar" is Diogo's own flag on the subtopic (spec 3.2); it never touches the
// cards' schedule. The box follows the server: it changes only after the save is confirmed.
function ReviewFlag({ subtopicId }) {
  const [flag, setFlag] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.get(`/api/subtopics/${subtopicId}/`).then(
      (s) => setFlag(s.review_needed),
      (e) => setError(`Não foi possível ler a marcação. ${e.message}`),
    );
  }, [subtopicId]);

  async function toggle(e) {
    if (saving) return;
    const next = e.target.checked;
    setSaving(true);
    setError(null);
    try {
      const saved = await api.patch(`/api/subtopics/${subtopicId}/`, { review_needed: next });
      setFlag(saved.review_needed);
    } catch (failure) {
      setError(`Não foi possível salvar a marcação. ${failure.message}`);
    }
    setSaving(false);
  }

  return (
    <div>
      <label className="study__support-row">
        <input
          type="checkbox"
          className="study__check"
          checked={flag === true}
          disabled={flag === null}
          aria-busy={saving || undefined}
          onChange={toggle}
        />
        <span className="study__support-text">
          <span className="study__support-title">Marcar este subtema para revisar</span>
          <span className="t-meta">Marcação pessoal. Não altera a agenda dos cartões.</span>
        </span>
      </label>
      <ActionError>{error}</ActionError>
    </div>
  );
}

export function siteName(url) {
  try {
    return new URL(url, window.location.href).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

// A stored image with its credit, which lives with the image so it is never left out (D-033).
function Figure({ image }) {
  const credit = image.generated_by ? (
    <GeneratedByBadge by={image.generated_by} />
  ) : (
    <>
      {image.author}, {image.license}
      {safeUrl(image.source_url) && (
        <>
          {" · "}
          <a href={image.source_url} target="_blank" rel="noreferrer">
            {siteName(image.source_url)}
          </a>
        </>
      )}
    </>
  );
  return (
    <div className="ui-markdown">
      <figure>
        {image.url ? (
          <img src={image.url} alt={image.caption} loading="lazy" />
        ) : (
          <p className="t-meta">Imagem não encontrada.</p>
        )}
        <figcaption>
          {image.caption}
          {image.url && <span className="study__credit">{credit}</span>}
        </figcaption>
      </figure>
    </div>
  );
}

function CodeSegment({ text, language }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="study__code">
      <div className="study__code-bar" data-print="hide">
        <span className="study__code-lang">{language || "código"}</span>
        <button type="button" className="study__code-copy" onClick={copy}>
          <Icon name={copied ? "check" : "copy"} size={16} />
          <span>{copied ? "Copiado" : "Copiar"}</span>
        </button>
      </div>
      <pre>
        <code>{text}</code>
      </pre>
    </div>
  );
}

// The body as the API cut it: Markdown text, fenced code with language and copy, `[!ia]`
// callouts, and images. Notebook mode and Practice render their formatted content with it too.
export function Segments({ segments, sources, onCiteClick }) {
  if (!segments || segments.length === 0) return <p className="t-meta">Este bloco não tem texto.</p>;
  return (
    <div className="t-reading">
      {segments.map((segment, index) =>
        segment.kind === "code" ? (
          <CodeSegment key={index} text={segment.text} language={segment.language} />
        ) : segment.kind === "ia" ? (
          <Callout key={index} variant="ai" source={segment.source}>
            <Markdown
              text={calloutBody(segment.text)}
              sources={sources}
              onCiteClick={onCiteClick}
            />
          </Callout>
        ) : segment.kind === "image" ? (
          <Figure key={index} image={segment.image} />
        ) : (
          <Markdown
            key={index}
            text={segment.text}
            sources={sources}
            onCiteClick={onCiteClick}
          />
        ),
      )}
    </div>
  );
}
