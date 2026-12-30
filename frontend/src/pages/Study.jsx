import { forwardRef, useCallback, useEffect, useRef, useState } from "react";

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
import "./study.css";

export { SubtopicParts };

const FOCUS_KEY = "athenas:modo-foco";
const SCALE_KEY = "athenas:escala-leitura";
const SCALES = [1, 1.1, 1.2];

const ASSESSMENT_BADGE = {
  right: { label: "Acertei", tone: "success", icon: "check-circle" },
  partial: { label: "Parcial", tone: "warning", icon: "circle" },
  wrong: { label: "Errei", tone: "neutral", icon: "close" },
};

function readBool(key) {
  try {
    return localStorage.getItem(key) === "1";
  } catch {
    return false;
  }
}

function readScale() {
  try {
    const idx = Number(localStorage.getItem(SCALE_KEY));
    return idx >= 0 && idx < SCALES.length ? idx : 0;
  } catch {
    return 0;
  }
}

function explanationDraftKey(subtopicId) {
  return `athenas:pratica:${subtopicId}:explicacao`;
}

function readExplanationDraft(subtopicId) {
  try {
    const parsed = JSON.parse(localStorage.getItem(explanationDraftKey(subtopicId)));
    return parsed?.text ?? "";
  } catch {
    return "";
  }
}

function writeExplanationDraft(subtopicId, text) {
  try {
    const key = explanationDraftKey(subtopicId);
    if (text.trim()) {
      const existing = JSON.parse(localStorage.getItem(key) || "null");
      localStorage.setItem(
        key,
        JSON.stringify({
          text,
          submitted: Boolean(existing?.submitted && existing?.text === text),
          savedAt: new Date().toISOString(),
        }),
      );
    } else {
      localStorage.removeItem(key);
    }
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
  const [focusMode, setFocusMode] = useState(() => readBool(FOCUS_KEY));
  const [scaleIndex, setScaleIndex] = useState(readScale);
  const [inspectedNote, setInspectedNote] = useState(null);
  const [returnAnchor, setReturnAnchor] = useState(null);

  const sections = useRef(new Map());
  const events = useRef(new Map());
  const done = useRef(new Set());
  const reached = useRef(new Set());
  const jumping = useRef(false);
  const jumpTimer = useRef(null);
  const jumpRelease = useRef(null);
  const recheckEnds = useRef(null);
  const focusToggle = useRef(null);
  const [toggleInView, setToggleInView] = useState(true);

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

  useEffect(() => {
    // The sheet changes size with the mode: the line at the top of the window stays there.
    const line =
      window.scrollY > 0 &&
      [...document.querySelectorAll(".study__sheet :is(h2, h3, p, li, tr, pre)")].find(
        (node) => node.getBoundingClientRect().top >= 0,
      );
    const before = line && line.getBoundingClientRect().top;
    document.documentElement.dataset.focusMode = focusMode ? "on" : "off";
    if (line) {
      window.scrollBy({ top: line.getBoundingClientRect().top - before, behavior: "instant" });
    }
    try {
      localStorage.setItem(FOCUS_KEY, focusMode ? "1" : "0");
    } catch {
      // Kept in memory only.
    }
  }, [focusMode]);

  useEffect(
    () => () => {
      document.documentElement.dataset.focusMode = "off";
    },
    [],
  );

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
        setReading(await fetchReading());
      } catch (e) {
        done.current.delete(order);
        setError(`Não foi possível registrar a leitura. ${e.message}`);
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
    const resume = placed.filter(([order]) => order <= reading.resume_block_order).at(-1);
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

    // A section's end on screen means it was read through, except while a programmatic jump flies past it.
    const readThrough = (end) => {
      const order = Number(end.dataset.order);
      const node = sections.current.get(order);
      const topVisible = node && node.getBoundingClientRect().top >= -40;
      if (reached.current.has(order) || topVisible) finish(order);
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
      recheckEnds.current = null;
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

  // Keyboard shortcuts: F toggles focus mode, Escape closes the source inspector or focus mode.
  useEffect(() => {
    function onKeyDown(e) {
      if (e.altKey || e.ctrlKey || e.metaKey || e.repeat) return;
      if (e.key === "Escape") {
        if (inspectedNote) {
          e.preventDefault();
          const anchor = inspectedNote.anchor;
          setInspectedNote(null);
          anchor?.focus();
          return;
        }
        if (focusMode) {
          e.preventDefault();
          setFocusMode(false);
        }
        return;
      }
      if (e.target.closest?.("input, textarea, select, [contenteditable]")) return;
      if (e.key.toLowerCase() === "f") {
        e.preventDefault();
        setFocusMode((v) => !v);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [inspectedNote, focusMode]);

  if (loadError || !reading) {
    const missing = loadError?.status === 404;
    return (
      <Stack gap={6}>
        <Breadcrumb items={[{ label: "Biblioteca", href: "#/biblioteca" }, { label: "Estudo" }]} />
        <h1>Estudo</h1>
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
              <Button
                ref={focusToggle}
                variant="secondary"
                icon={focusMode ? "minimize" : "maximize"}
                aria-pressed={focusMode}
                onClick={() => setFocusMode(!focusMode)}
              >
                {focusMode ? "Sair do foco" : "Modo foco"} <kbd>F</kbd>
              </Button>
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
              {unread.length > 0 ? (
                <p className="t-meta">
                  {unread.length === 1
                    ? "1 seção ainda não foi lida até o fim."
                    : `${unread.length} seções ainda não foram lidas até o fim.`}{" "}
                  <button type="button" className="study__link" onClick={() => jump(unread[0].order)}>
                    Ir para a primeira
                  </button>
                </p>
              ) : (
                <Stack gap={4} className="study__finish-done">
                  <p className="t-meta">
                    {reading.study_status === "completed"
                      ? "Subtema concluído. Você pode reler qualquer seção ou seguir adiante."
                      : "Você leu todo o subtema. Agora, veja o que ficou respondendo sem consultar."}
                  </p>
                  <CompletionSuggestion subtopicId={subtopicId} onCompleted={load} />
                </Stack>
              )}
              {reading.study_status === "completed" ? (
                <NextUpActions
                  nextUp={reading.next_up}
                  pendingCards={pendingCards}
                  subtopicId={subtopicId}
                />
              ) : (
                <Button href={`#/pratica/${subtopicId}`} iconEnd="arrow-right">
                  Praticar
                </Button>
              )}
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
                ? () => {
                    // This button leaves with focus mode; the header toggle keeps the keyboard place.
                    focusToggle.current?.focus({ preventScroll: true });
                    setFocusMode(false);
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
        <Inline gap={3}>
          <Button
            variant="tertiary"
            icon="pencil"
            href={`#/pratica/${subtopicId}?item=explicacao`}
          >
            Explicar com minhas palavras
          </Button>
        </Inline>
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

// Beside the text: where the reader is, what was read, a peek at the key idea, and a live scratchpad.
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

        <LiveScratchpad key={subtopicId} subtopicId={subtopicId} />

        <ul className="study__support">
          <li>
            <ReviewFlag subtopicId={subtopicId} />
          </li>
        </ul>
      </div>
    </aside>
  );
}

// Synced with Practice's "Explicar com minhas palavras" draft in localStorage.
function LiveScratchpad({ subtopicId }) {
  const [text, setText] = useState(() => readExplanationDraft(subtopicId));
  const [saved, setSaved] = useState(false);
  // Opens by itself only when a draft is waiting; afterwards it stays as the reader leaves it.
  const [open, setOpen] = useState(() => Boolean(text.trim()));

  function onChange(e) {
    const next = e.target.value;
    setText(next);
    setSaved(writeExplanationDraft(subtopicId, next));
  }

  return (
    <details
      className="study__tool-card"
      open={open}
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="study__tool-summary">
        <Icon name="pencil" size={20} />
        <span>Rascunhar minha explicação</span>
        <Icon name="chevron-down" size={18} className="study__chevron" />
      </summary>
      <div className="study__tool-body">
        <TextArea
          label="Notas com suas palavras"
          help="Fica salvo automaticamente na Prática para quando você for explicar sem consultar."
          rows={4}
          value={text}
          status={saved && text.trim() ? "Salvo para a Prática." : undefined}
          onChange={onChange}
        />
        <a className="study__scratch-link" href={`#/pratica/${subtopicId}?item=explicacao`}>
          Continuar na Prática <Icon name="arrow-right" size={16} />
        </a>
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
