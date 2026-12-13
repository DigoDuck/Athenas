import { forwardRef, useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import CompletionSuggestion from "./CompletionSuggestion.jsx";
import {
  Breadcrumb,
  Button,
  Callout,
  calloutBody,
  GeneratedByBadge,
  Icon,
  Markdown,
  markdownLinks,
  safeUrl,
  Panel,
  ProgressBar,
  Stack,
  StateMessage,
} from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import "./study.css";

// Reading: the whole subtopic on one sheet, in document order (spec 4.8.1, DECISIONS.md D-051).
// Each section still has its own reading event (D-020): it starts when the section reaches the
// reader and is completed once its end is on screen, so scrolling replaces "Li este bloco".
// Reopening the subtopic scrolls back to the last section reached, so closing the browser loses
// nothing. The cards are a part of their own (#/cartoes), not a section to read through.
export default function Study({ subtopicId }) {
  const [reading, setReading] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [error, setError] = useState(null);
  const [current, setCurrent] = useState(null);
  const [cardCount, setCardCount] = useState(null);
  const sections = useRef(new Map());
  const events = useRef(new Map());
  const done = useRef(new Set());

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
    api.get(`/api/flashcards/?subtopic=${subtopicId}`).then(
      (cards) => setCardCount(cards.filter((c) => ["pending", "active"].includes(c.state)).length),
      () => {},
    );
  }, [fetchReading, subtopicId]);

  // One event per section and visit; a failed start is retried the next time it is needed.
  const start = useCallback(
    (order) => {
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
        // The server decides whether the block was marked read (D-023).
        // shortcut: the text was fetched before the event started, so a re-import in between
        // can mark a section read whose new text this visit never showed; reload if it matters.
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
    if (resume && resume[0] > 0) resume[1].scrollIntoView({ block: "start" });

    // The section whose top passed the upper third of the window is the one being read.
    let frame = 0;
    const spy = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const line = window.innerHeight / 3;
        const above = placed.filter(([, node]) => node.getBoundingClientRect().top < line);
        const [order] = above.at(-1) ?? placed[0];
        setCurrent(order);
        start(order);
      });
    };
    spy();
    document.addEventListener("scroll", spy, { capture: true, passive: true });
    // A section's end on screen means it was read through.
    const ends = new IntersectionObserver((entries) =>
      entries.forEach((entry) => entry.isIntersecting && finish(Number(entry.target.dataset.order))),
    );
    document.querySelectorAll(".study__end").forEach((node) => ends.observe(node));
    return () => {
      cancelAnimationFrame(frame);
      document.removeEventListener("scroll", spy, { capture: true });
      ends.disconnect();
    };
    // Only once per visit: later fetches refresh the read marks, never the position.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);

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
  const jump = (order) => sections.current.get(order)?.scrollIntoView({ behavior: "smooth" });

  return (
    <div className="study">
      <Stack gap={4} className="study__head">
        <Breadcrumb
          items={[
            { label: "Biblioteca", href: "#/biblioteca" },
            { label: reading.concept, href: "#/biblioteca" },
            { label: reading.subtopic },
          ]}
        />
        <h1>{reading.subtopic}</h1>
        {reading.generated_by && (
          <div className="study__provenance">
            <GeneratedByBadge by={reading.generated_by} />
            <p className="t-meta">Confira o conteúdo nas fontes numeradas.</p>
          </div>
        )}
        <SubtopicParts subtopicId={subtopicId} current="estudo" cards={cardCount} />
      </Stack>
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
                subtopicId={subtopicId}
                cards={cardCount}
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
                <Stack gap={4}>
                  <p className="t-meta">
                    Você leu todo o subtema. Agora, veja o que ficou respondendo sem consultar.
                  </p>
                  <CompletionSuggestion subtopicId={subtopicId} />
                </Stack>
              )}
              <Button href={`#/pratica/${subtopicId}`} iconEnd="arrow-right">
                Praticar
              </Button>
            </footer>
          </Panel>
          <Aside
            blocks={blocks}
            current={current}
            onJump={jump}
            subtopicId={subtopicId}
          />
        </>
      )}
    </div>
  );
}

// The parts of a subtopic, as tabs that are links: reading, practice and the cards to review.
export function SubtopicParts({ subtopicId, current, cards }) {
  const parts = [
    ["estudo", "Leitura", "library"],
    ["pratica", "Prática", "pencil"],
    ["cartoes", cards ? `Cartões (${cards})` : "Cartões", "cards"],
  ];
  return (
    <nav className="study__parts" aria-label="Partes do subtema">
      {parts.map(([key, label, icon]) => (
        <a
          key={key}
          href={`#/${key}/${subtopicId}`}
          className="study__part"
          aria-current={key === current ? "page" : undefined}
        >
          <Icon name={icon} size={22} />
          {label}
        </a>
      ))}
    </nav>
  );
}

const Section = forwardRef(function Section({ block, sources, subtopicId, cards }, ref) {
  const title = block.heading || "Introdução";
  const end = <span className="study__end" data-order={block.order} aria-hidden="true" />;
  if (block.kind === "Flashcards") {
    // The cards are a part of their own; reading reaches only this pointer to them.
    return (
      <section ref={ref} className="study__section study__cards-teaser" aria-label="Cartões">
        <Icon name="cards" size={30} />
        <div>
          <p className="study__teaser-title">Revisão deste subtema</p>
          <p className="t-meta">
            {cards
              ? `${cards === 1 ? "1 cartão" : `${cards} cartões`} para lembrar o essencial sem consultar.`
              : "Os cartões guardam o essencial para lembrar sem consultar."}
          </p>
        </div>
        <Button variant="secondary" href={`#/cartoes/${subtopicId}`} iconEnd="arrow-right">
          Abrir cartões
        </Button>
        {end}
      </section>
    );
  }
  if (block.kind === "Fontes") {
    return (
      <section ref={ref} className="study__section" data-kind="Fontes" aria-labelledby={`secao-${block.order}`}>
        <h2 id={`secao-${block.order}`}>{title}</h2>
        {sources.length ? (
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
        ) : (
          <Segments segments={block.segments} />
        )}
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
      {/* Text before the first heading is an extra block with no heading (D-014). */}
      <h2 id={`secao-${block.order}`} className={block.heading ? undefined : "visually-hidden"}>
        {title}
      </h2>
      <Segments segments={block.segments} sources={sources.map((s) => s.url)} />
      {block.kind === "Prática" && (
        <Button variant="secondary" href={`#/pratica/${subtopicId}`} iconEnd="arrow-right">
          Responder na Prática
        </Button>
      )}
      {end}
    </section>
  );
});

// Beside the text: where the reader is, what was read, and the aids that are not a part.
function Aside({ blocks, current, onJump, subtopicId }) {
  const listed = blocks.filter((b) => b.kind !== "Flashcards");
  const read = listed.filter((b) => b.read_at).length;
  return (
    <aside className="study__aside" aria-label="Apoio ao estudo">
      <nav aria-label="Seções do subtema">
        <p className="study__aside-title">Neste subtema</p>
        <ProgressBar value={read} max={listed.length} unit="lidas" label="Seções lidas" />
        <ol className="study__outline">
          {listed.map((b) => (
            <li key={b.order}>
              <button
                type="button"
                className="study__outline-item"
                aria-current={b.order === current ? "location" : undefined}
                data-read={b.read_at ? "" : undefined}
                onClick={() => onJump(b.order)}
              >
                <Icon name={b.read_at ? "check-circle" : "circle"} size={20} />
                <span>{b.heading || "Introdução"}</span>
                {b.read_at && <span className="visually-hidden"> (lida)</span>}
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <ul className="study__support">
        <li>
          <a className="study__support-row" href={`#/caderno/${subtopicId}`}>
            <Icon name="bookmark" size={26} />
            <span className="study__support-text">
              <span className="study__support-title">Modo caderno</span>
              <span className="t-meta">O essencial para copiar no papel</span>
            </span>
            <Icon name="chevron-right" size={22} />
          </a>
        </li>
        <li>
          <ReviewFlag subtopicId={subtopicId} />
        </li>
      </ul>
    </aside>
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
    // Ignored while saving rather than disabled, so focus stays on the box.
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

function siteName(url) {
  try {
    return new URL(url, window.location.href).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

// A stored image with its credit, which lives with the image so it is never left out: a diagram
// an AI drew carries the D-032 badge, a real picture its author, license and page (D-033).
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

// The body as the API cut it: Markdown text, fenced code, `[!ia]` callouts, which carry
// "complemento sem fonte" when they have no source (spec 4.2.8), and images. Notebook mode
// shows its blocks with it too.
export function Segments({ segments, sources }) {
  if (segments.length === 0) return <p className="t-meta">Este bloco não tem texto.</p>;
  return (
    <div className="t-reading">
      {segments.map((segment, index) =>
        segment.kind === "code" ? (
          <pre key={index}>
            <code>{segment.text}</code>
          </pre>
        ) : segment.kind === "ia" ? (
          <Callout key={index} variant="ai" source={segment.source}>
            <Markdown text={calloutBody(segment.text)} sources={sources} />
          </Callout>
        ) : segment.kind === "image" ? (
          <Figure key={index} image={segment.image} />
        ) : (
          <Markdown key={index} text={segment.text} sources={sources} />
        ),
      )}
    </div>
  );
}
