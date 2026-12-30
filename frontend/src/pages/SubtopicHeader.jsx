import {
  Breadcrumb,
  Button,
  GeneratedByBadge,
  Icon,
  Inline,
  Popover,
  Stack,
  StudyStatusBadge,
} from "../ui/index.js";

// Notify the shell when card approvals, ratings or manual cards change today's counts.
export function notifyCountsChanged() {
  window.dispatchEvent(new CustomEvent("athenas:counts-changed"));
}

// Shared station header across Leitura, Prática, Cartões and Caderno.
// Keeps the subtopic's place in its concept, a sibling switcher, its status, provenance and tabs.
export default function SubtopicHeader({
  subtopicId,
  current,
  data,
  cardsOverride,
  provenanceNote = "Confira o conteúdo nas fontes.",
  actions,
  hideOnPrint = false,
}) {
  const siblings = data.siblings ?? [];
  const position = siblings.findIndex((s) => s.id === subtopicId);
  const progress = data.progress ?? {};
  const pendingCards = cardsOverride?.pending ?? progress.cards_pending ?? 0;
  const activeCards = cardsOverride?.active ?? progress.cards_active ?? 0;

  const crumbs = [
    { label: "Biblioteca", href: "#/biblioteca" },
    ...(data.area ? [{ label: data.area, href: "#/biblioteca" }] : []),
    { label: data.concept, href: "#/biblioteca" },
    { label: data.subtopic },
  ];

  return (
    <Stack gap={4} className="study__head" data-print={hideOnPrint ? "hide" : undefined}>
      <Inline justify="between" gap={3} className="study__crumb-bar">
        <Breadcrumb items={crumbs} />
        {siblings.length > 1 && (
          <Popover
            align="end"
            className="study__sibling-picker"
            trigger={
              <>
                <Icon name="list" size={18} />
                <span>
                  Subtema {position >= 0 ? position + 1 : 1} de {siblings.length}
                </span>
                <Icon name="chevron-down" size={18} />
              </>
            }
          >
            {(close) => (
              <ol className="study__siblings" aria-label={`Subtemas de ${data.concept}`}>
                {siblings.map((sibling, index) => (
                  <li key={sibling.id}>
                    <a
                      href={`#/${current}/${sibling.id}`}
                      className="ui-popover__item study__sibling-item"
                      aria-current={sibling.id === subtopicId ? "page" : undefined}
                      onClick={close}
                    >
                      <Icon
                        name={
                          sibling.study_status === "completed"
                            ? "check-circle"
                            : sibling.study_status === "in_progress"
                              ? "clock"
                              : "circle"
                        }
                        size={18}
                      />
                      <span className="study__sibling-name">
                        {index + 1}. {sibling.name}
                      </span>
                    </a>
                  </li>
                ))}
              </ol>
            )}
          </Popover>
        )}
      </Inline>

      <Inline justify="between" align="start" gap={4} className="study__title-row">
        <Inline gap={3} className="study__title-group">
          <h1>{data.subtopic}</h1>
          {data.study_status && <StudyStatusBadge status={data.study_status} />}
        </Inline>
        {actions && <div className="study__head-actions">{actions}</div>}
      </Inline>

      {data.generated_by && (
        <div className="study__provenance">
          <GeneratedByBadge by={data.generated_by} />
          <p className="t-meta">{provenanceNote}</p>
        </div>
      )}

      <SubtopicParts
        subtopicId={subtopicId}
        current={current}
        progress={progress}
        pendingCards={pendingCards}
        activeCards={activeCards}
      />
    </Stack>
  );
}

// The four parts of a subtopic, with live progress and pending card curation indicators.
export function SubtopicParts({
  subtopicId,
  current,
  progress = {},
  pendingCards = 0,
  activeCards = 0,
  cards,
}) {
  const totalCards = cards ?? pendingCards + activeCards;
  const sectionsTotal = progress.sections_total ?? 0;
  const sectionsRead = progress.sections_read ?? 0;
  const questionsTotal = progress.questions_total ?? 0;
  const questionsAnswered = progress.questions_answered ?? 0;

  const readingMeta =
    sectionsTotal > 0 ? `${sectionsRead}/${sectionsTotal}` : null;
  const practiceMeta =
    questionsTotal > 0 ? `${questionsAnswered}/${questionsTotal}` : null;
  const cardsMeta =
    pendingCards > 0
      ? `${pendingCards} ${pendingCards === 1 ? "pendente" : "pendentes"}`
      : totalCards > 0
        ? String(totalCards)
        : null;

  const parts = [
    { key: "estudo", label: "Leitura", icon: "library", meta: readingMeta },
    { key: "pratica", label: "Prática", icon: "pencil", meta: practiceMeta },
    {
      key: "cartoes",
      label: "Cartões",
      icon: "cards",
      meta: cardsMeta,
      highlight: pendingCards > 0,
    },
    { key: "caderno", label: "Caderno", icon: "bookmark", meta: null },
  ];

  return (
    <nav className="study__parts" aria-label="Partes do subtema" data-print="hide">
      {parts.map(({ key, label, icon, meta, highlight }) => (
        <a
          key={key}
          href={`#/${key}/${subtopicId}`}
          className="study__part"
          aria-current={key === current ? "page" : undefined}
        >
          <Icon name={icon} size={22} />
          <span>{label}</span>
          {meta && (
            <span
              className={`study__part-count${highlight ? " study__part-count--pending" : ""}`}
            >
              {meta}
            </span>
          )}
        </a>
      ))}
    </nav>
  );
}

// Where the learner goes next once a subtopic is completed. With `closing`, a day with study,
// closing the session leads and the next subtopic stays one touch away (D-069). Without it, the end
// of a part or a day with no study yet, the next subtopic leads.
export function NextUpActions({ nextUp, pendingCards = 0, subtopicId, closing }) {
  const nextVariant = closing ? "tertiary" : "primary";
  // A next subtopic whose check stands in for its reading opens where it is confirmed (D-087).
  const nextHref = `#/${nextUp?.completion_reason === "check" ? "pratica" : "estudo"}/${nextUp?.subtopic}`;
  return (
    <Inline gap={3} justify="center" className="study__next-actions">
      {closing && (
        <Button href="#/fechar" iconEnd="arrow-right">
          Fechar a sessão
        </Button>
      )}
      {pendingCards > 0 && (
        <Button variant="secondary" icon="cards" href={`#/cartoes/${subtopicId}`}>
          {pendingCards === 1
            ? "Aprovar 1 cartão pendente"
            : `Aprovar ${pendingCards} cartões pendentes`}
        </Button>
      )}
      {nextUp?.kind === "subtopic" && (
        <Button variant={nextVariant} href={nextHref} iconEnd="arrow-right">
          Próximo subtema: {nextUp.subtopic_name}
        </Button>
      )}
      {nextUp?.kind === "track_subtopic" && (
        <Button variant={nextVariant} href={nextHref} iconEnd="arrow-right">
          Próxima etapa: {nextUp.subtopic_name}
        </Button>
      )}
      {nextUp?.kind === "track_concept" && (
        <Button variant={nextVariant} href={`#/roadmap/${nextUp.track}`} iconEnd="arrow-right">
          Ver próxima etapa: {nextUp.concept_name}
        </Button>
      )}
      {!nextUp && (
        <Button variant={closing ? "tertiary" : "secondary"} href="#/roadmap" iconEnd="arrow-right">
          Abrir Roadmap
        </Button>
      )}
    </Inline>
  );
}
