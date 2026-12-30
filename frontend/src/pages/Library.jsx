import { Fragment, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import {
  Badge,
  Button,
  CardsDueBadge,
  Icon,
  Inline,
  List,
  ListRow,
  Panel,
  Popover,
  ReviewFlagBadge,
  Select,
  Stack,
  StateMessage,
  StudyStatusBadge,
  Switch,
  TextField,
} from "../ui/index.js";
import { useCollections } from "../useCollections.js";
import ContentEditor from "./ContentEditor.jsx";
import { ActionError, AddForm, toOptions } from "./forms.jsx";
import { notifyCountsChanged } from "./SubtopicHeader.jsx";
import "./library.css";

// One key per subtopic, so a second tab never writes over another subtopic's draft.
const DRAFT = "athenas:conteudo:";

// Storage can be full or blocked; the editor still works, only the drafts live in memory.
function readDrafts() {
  try {
    const keys = Object.keys(localStorage).filter((key) => key.startsWith(DRAFT));
    return Object.fromEntries(keys.map((key) => [key.slice(DRAFT.length), JSON.parse(localStorage.getItem(key))]));
  } catch {
    return {};
  }
}

function writeDraft(id, draft) {
  try {
    if (draft) localStorage.setItem(DRAFT + id, JSON.stringify(draft));
    else localStorage.removeItem(DRAFT + id);
  } catch {
    // Kept in memory only.
  }
}

const LEVELS = [
  ["", "Não definido"],
  ["iniciante", "Iniciante"],
  ["intermediario", "Intermediário"],
  ["avancado", "Avançado"],
  ["especialista", "Especialista"],
];
const DIFFICULTIES = [
  ["unset", "Não definida"],
  ["easy", "Fácil"],
  ["hard", "Difícil"],
];
const labelOf = (options, value) => options.find(([v]) => v === value)?.[1];

const FILTERS = [
  { id: "todos", label: "Todos", match: () => true },
  { id: "andamento", label: "Em andamento", match: (s) => s.study_status === "in_progress" },
  { id: "revisar", label: "Marcados para revisar", match: (s) => Boolean(s.review_needed) },
  { id: "pendentes", label: "Cartões pendentes", match: (s) => (s.pending_cards_count ?? 0) > 0 },
  { id: "hoje", label: "Cartões para hoje", match: (s) => Boolean(s.has_cards_due) },
  { id: "dificeis", label: "Difíceis", match: (s) => s.perceived_difficulty === "hard" },
];

function readFilterFromHash() {
  const [, query = ""] = window.location.hash.split("?");
  const value = new URLSearchParams(query).get("filtro");
  return FILTERS.some((f) => f.id === value) ? value : "todos";
}

function normalize(text) {
  return (text || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

export default function Library() {
  const { data, error, reload } = useCollections([
    "/api/areas/",
    "/api/concepts/",
    "/api/subtopics/",
    "/api/tracks/",
  ]);
  // A failed removal shows next to the section it came from: { at: "area-1", message }.
  const [actionError, setActionError] = useState(null);
  const [editing, setEditing] = useState(null);
  const [contentOf, setContentOf] = useState(null);
  // Unsaved Markdown per subtopic id, kept while the editor is closed and across reloads.
  const [drafts, setDrafts] = useState(readDrafts);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState(readFilterFromHash);

  useEffect(() => {
    const onHash = () => setFilter(readFilterFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  function selectFilter(next) {
    setFilter(next);
    const target = next === "todos" ? "#/biblioteca" : `#/biblioteca?filtro=${next}`;
    if (window.location.hash !== target) {
      window.history.replaceState(null, "", target);
    }
  }

  function clearFilters() {
    setQuery("");
    selectFilter("todos");
  }

  // Runs a write and reloads. Returns the error message, or null when it worked.
  async function run(write) {
    try {
      await write();
      setActionError(null);
      await reload();
      return null;
    } catch (e) {
      return e.message;
    }
  }

  async function remove(url, question, at) {
    if (!window.confirm(question)) return;
    const message = await run(() => api.delete(url));
    setActionError(message && { at, message });
  }

  // The title stays in place while loading or failing, so the page does not jump.
  if (error || !data) {
    return (
      <Stack gap={6}>
        <h1>Biblioteca</h1>
        {error ? (
          <StateMessage
            kind="error"
            title="Não foi possível carregar a biblioteca."
            action={<Button onClick={reload}>Tentar novamente</Button>}
          >
            {error}
          </StateMessage>
        ) : (
          <p className="t-meta">Carregando…</p>
        )}
      </Stack>
    );
  }
  const [areas, concepts, subtopics, tracks] = data;

  // Closing hands focus back to the row's actions menu button, so keyboard users keep their place.
  function focusRowMenu(id) {
    document.querySelector(`#acoes-${id} .ui-popover__trigger`)?.focus();
  }

  function closeEditor() {
    const id = editing;
    setEditing(null);
    focusRowMenu(id);
  }

  // Saving can change the level (frontmatter `nivel`) or card counts, so the list reloads on close.
  function closeContent() {
    const id = contentOf;
    setContentOf(null);
    notifyCountsChanged();
    reload();
    focusRowMenu(id);
  }

  const normalizedQuery = normalize(query.trim());
  const activeChip = FILTERS.find((f) => f.id === filter) ?? FILTERS[0];
  const hasActiveFilter = normalizedQuery !== "" || filter !== "todos";

  function matchesSubtopic(subtopic, concept, area) {
    if (!activeChip.match(subtopic)) return false;
    if (!normalizedQuery) return true;
    return (
      normalize(subtopic.name).includes(normalizedQuery) ||
      normalize(concept.name).includes(normalizedQuery) ||
      normalize(area.name).includes(normalizedQuery)
    );
  }

  const visibleAreas = areas
    .map((area) => {
      const areaConcepts = concepts.filter((c) => c.area === area.id);
      const visibleConcepts = areaConcepts
        .map((concept) => {
          const allSubtopics = subtopics.filter((s) => s.concept === concept.id);
          const matchingSubtopics = hasActiveFilter
            ? allSubtopics.filter((s) => matchesSubtopic(s, concept, area))
            : allSubtopics;
          const keepEmptyConcept =
            !hasActiveFilter ||
            (filter === "todos" &&
              allSubtopics.length === 0 &&
              (normalize(concept.name).includes(normalizedQuery) ||
                normalize(area.name).includes(normalizedQuery)));
          return {
            concept,
            allSubtopics,
            visibleSubtopics: matchingSubtopics,
            visible: matchingSubtopics.length > 0 || keepEmptyConcept,
          };
        })
        .filter((entry) => entry.visible);

      const keepArea =
        !hasActiveFilter ||
        visibleConcepts.length > 0 ||
        (filter === "todos" && normalize(area.name).includes(normalizedQuery));

      return { area, areaConcepts, visibleConcepts, visible: keepArea };
    })
    .filter((entry) => entry.visible);

  return (
    <Stack gap={6}>
      <Inline justify="between">
        <h1>Biblioteca</h1>
        <AddForm
          variant="secondary"
          label="Nome da área"
          button="Adicionar área"
          onSubmit={(name) => run(() => api.post("/api/areas/", { name }))}
        />
      </Inline>
      {areas.length === 0 ? (
        <StateMessage title="Seu primeiro conceito começa aqui.">
          Crie uma área, como Programação ou Inglês, e depois os conceitos dela.
        </StateMessage>
      ) : (
        <section className="library-toolbar" aria-label="Busca e filtros da Biblioteca">
          <div className="library-toolbar__search">
            <TextField
              label="Buscar no acervo"
              placeholder="Área, conceito ou subtema…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            {hasActiveFilter && (
              <Button variant="tertiary" icon="close" onClick={clearFilters}>
                Limpar filtros
              </Button>
            )}
          </div>
          <div className="library-filters" role="group" aria-label="Filtrar subtemas">
            {FILTERS.map((f) => {
              const count = subtopics.filter(f.match).length;
              return (
                <button
                  key={f.id}
                  type="button"
                  className="library-filter"
                  aria-pressed={filter === f.id}
                  onClick={() => selectFilter(f.id)}
                >
                  <span>{f.label}</span>
                  <span className="library-filter__count">{count}</span>
                </button>
              );
            })}
          </div>
        </section>
      )}
      {areas.length > 0 && visibleAreas.length === 0 && (
        <StateMessage
          title="Nenhum subtema encontrado."
          action={
            <Button variant="secondary" onClick={clearFilters}>
              Limpar filtros
            </Button>
          }
        >
          Nenhum item do acervo corresponde à busca ou ao filtro selecionado.
        </StateMessage>
      )}
      {visibleAreas.map(({ area, areaConcepts, visibleConcepts }) => (
        <Panel key={area.id} aria-labelledby={`area-${area.id}`}>
          <Inline justify="between">
            <h2 id={`area-${area.id}`}>{area.name}</h2>
            {/* The API refuses to remove an area that still has concepts, so say why instead. */}
            {areaConcepts.length === 0 ? (
              <Button
                variant="tertiary"
                icon="close"
                aria-label={`Remover área ${area.name}`}
                onClick={() =>
                  remove(`/api/areas/${area.id}/`, `Remover a área "${area.name}"?`, `area-${area.id}`)
                }
              >
                Remover área
              </Button>
            ) : (
              <p className="t-meta">Para remover a área, remova antes os conceitos dela.</p>
            )}
          </Inline>
          <ActionError>{removeFailure(actionError, `area-${area.id}`)}</ActionError>
          {visibleConcepts.map(({ concept, allSubtopics, visibleSubtopics }) => (
            <Concept
              key={concept.id}
              concept={concept}
              allSubtopics={allSubtopics}
              subtopics={visibleSubtopics}
              hasActiveFilter={hasActiveFilter}
              trackCount={tracks.filter((t) => t.steps.some((s) => s.concept === concept.id)).length}
              editing={editing}
              onEdit={setEditing}
              onCloseEditor={closeEditor}
              contentOf={contentOf}
              onContent={setContentOf}
              onCloseContent={closeContent}
              drafts={drafts}
              onDraft={(id, draft) => {
                writeDraft(id, draft);
                setDrafts((all) => ({ ...all, [id]: draft }));
              }}
              run={run}
              remove={remove}
              actionError={actionError}
            />
          ))}
          {!hasActiveFilter && (
            <AddForm
              label="Nome do conceito"
              button="Adicionar conceito"
              onSubmit={(name) => run(() => api.post("/api/concepts/", { area: area.id, name }))}
            />
          )}
        </Panel>
      ))}
    </Stack>
  );
}

// Level and difficulty as row metadata, only the ones already set ("Não definido" is noise).
function classification(subtopic) {
  const parts = [];
  if (subtopic.level) parts.push(`Nível: ${labelOf(LEVELS, subtopic.level)}`);
  if (subtopic.perceived_difficulty !== "unset") {
    parts.push(`Dificuldade: ${labelOf(DIFFICULTIES, subtopic.perceived_difficulty)}`);
  }
  return parts.join(" · ") || undefined;
}

// The removal error message for one section, or false when it failed somewhere else.
const removeFailure = (error, at) => error?.at === at && `Não foi possível remover. ${error.message}`;

function Concept({
  concept,
  allSubtopics,
  subtopics,
  hasActiveFilter,
  trackCount,
  editing,
  onEdit,
  onCloseEditor,
  contentOf,
  onContent,
  onCloseContent,
  drafts,
  onDraft,
  run,
  remove,
  actionError,
}) {
  const [collapsed, setCollapsed] = useState(false);
  const at = `concept-${concept.id}`;
  // Removing a concept also removes it from every track (steps cascade), so the question says so.
  const question =
    `Remover o conceito "${concept.name}"?` +
    (trackCount ? ` Ele também sai de ${trackCount === 1 ? "1 trilha" : `${trackCount} trilhas`}.` : "");

  const completedCount = allSubtopics.filter((s) => s.study_status === "completed").length;
  const hasOpenDrawer = subtopics.some((s) => s.id === editing || s.id === contentOf);
  const isOpen = !collapsed || hasActiveFilter || hasOpenDrawer;

  return (
    <Stack as="section" gap={3} className="library-concept" aria-labelledby={`concept-${concept.id}`}>
      <Inline justify="between">
        <Inline gap={3}>
          <h3 id={`concept-${concept.id}`} className="t-subsection-title">
            {allSubtopics.length > 0 ? (
              <button
                type="button"
                className="library-concept__toggle"
                aria-expanded={isOpen}
                aria-controls={`concept-panel-${concept.id}`}
                onClick={() => setCollapsed((c) => !c)}
              >
                <Icon name={isOpen ? "chevron-down" : "chevron-right"} size={18} />
                <span>{concept.name}</span>
              </button>
            ) : (
              concept.name
            )}
          </h3>
          {/* Derived from the subtopics, never set by hand (spec 4.4.6). */}
          <StudyStatusBadge status={concept.study_status} />
          {allSubtopics.length > 0 && (
            <span className="t-meta">
              {completedCount}/{allSubtopics.length}{" "}
              {completedCount === 1 && allSubtopics.length === 1 ? "concluído" : "concluídos"}
            </span>
          )}
        </Inline>
        {/* The API refuses to remove a concept that still has subtopics, so say why instead. */}
        {allSubtopics.length === 0 ? (
          <Button
            variant="tertiary"
            icon="close"
            aria-label={`Remover conceito ${concept.name}`}
            onClick={() => remove(`/api/concepts/${concept.id}/`, question, at)}
          >
            Remover conceito
          </Button>
        ) : (
          <p className="t-meta">Para remover o conceito, remova antes os subtemas dele.</p>
        )}
      </Inline>
      {isOpen && (
        <Stack gap={3} id={`concept-panel-${concept.id}`}>
          {concept.objective && <p className="t-meta">{concept.objective}</p>}
          {subtopics.length > 0 && (
            <List label={`Subtemas de ${concept.name}`}>
              {subtopics.map((s) => (
                <Fragment key={s.id}>
                  <ListRow
                    title={s.name}
                    meta={classification(s)}
                    badges={
                      <>
                        <StudyStatusBadge status={s.study_status} />
                        {s.review_needed && <ReviewFlagBadge />}
                        {s.has_cards_due && <CardsDueBadge />}
                        {s.pending_cards_count > 0 && (
                          <Badge tone="warning" icon="cards">
                            {s.pending_cards_count} para aprovar
                          </Badge>
                        )}
                      </>
                    }
                    action={
                      <>
                        <Button
                          variant="tertiary"
                          iconEnd="arrow-right"
                          href={`#/estudo/${s.id}`}
                          aria-label={`Estudar ${s.name}`}
                        >
                          Estudar
                        </Button>
                        <Button
                          variant="tertiary"
                          iconEnd="arrow-right"
                          href={`#/pratica/${s.id}`}
                          aria-label={`Praticar ${s.name}`}
                        >
                          Praticar
                        </Button>
                        {s.pending_cards_count > 0 && (
                          <Button
                            variant="tertiary"
                            icon="cards"
                            href={`#/cartoes/${s.id}`}
                            aria-label={`Aprovar cartões de ${s.name}`}
                          >
                            Cartões
                          </Button>
                        )}
                        <span id={`acoes-${s.id}`}>
                          <Popover
                            align="end"
                            label={`Mais ações de ${s.name}`}
                            trigger={
                              <>
                                <Icon name="more" size={20} />
                                <span>Mais</span>
                              </>
                            }
                          >
                            {(close) => (
                              <>
                                {s.pending_cards_count === 0 && (
                                  <a
                                    href={`#/cartoes/${s.id}`}
                                    className="ui-popover__item"
                                    onClick={close}
                                  >
                                    <Icon name="cards" size={18} />
                                    <span>Cartões</span>
                                  </a>
                                )}
                                <a
                                  href={`#/caderno/${s.id}`}
                                  className="ui-popover__item"
                                  onClick={close}
                                >
                                  <Icon name="bookmark" size={18} />
                                  <span>Modo caderno</span>
                                </a>
                                <button
                                  type="button"
                                  className="ui-popover__item"
                                  aria-pressed={contentOf === s.id}
                                  onClick={() => {
                                    close();
                                    if (contentOf === s.id) onCloseContent();
                                    else onContent(s.id);
                                  }}
                                >
                                  <Icon name="file-text" size={18} />
                                  <span>{contentOf === s.id ? "Fechar conteúdo" : "Conteúdo"}</span>
                                </button>
                                <button
                                  type="button"
                                  className="ui-popover__item"
                                  aria-pressed={editing === s.id}
                                  onClick={() => {
                                    close();
                                    onEdit(editing === s.id ? null : s.id);
                                  }}
                                >
                                  <Icon name="pencil" size={18} />
                                  <span>
                                    {editing === s.id ? "Fechar classificação" : "Classificar"}
                                  </span>
                                </button>
                                <button
                                  type="button"
                                  className="ui-popover__item ui-popover__item--danger"
                                  onClick={() => {
                                    close();
                                    remove(
                                      `/api/subtopics/${s.id}/`,
                                      `Remover o subtema "${s.name}"?`,
                                      at,
                                    );
                                  }}
                                >
                                  <Icon name="close" size={18} />
                                  <span>Remover subtema</span>
                                </button>
                              </>
                            )}
                          </Popover>
                        </span>
                      </>
                    }
                  />
                  {/* Editors open right under their row, not at the end of the page. */}
                  {editing === s.id && <SubtopicEditor subtopic={s} run={run} onClose={onCloseEditor} />}
                  {contentOf === s.id && (
                    <ContentEditor
                      subtopic={s}
                      draft={drafts[s.id]}
                      onDraft={(text) => onDraft(s.id, text)}
                      onClose={onCloseContent}
                    />
                  )}
                </Fragment>
              ))}
            </List>
          )}
          <ActionError>{removeFailure(actionError, at)}</ActionError>
          {!hasActiveFilter && (
            <AddForm
              label="Nome do subtema"
              button="Adicionar subtema"
              onSubmit={(name) => run(() => api.post("/api/subtopics/", { concept: concept.id, name }))}
            />
          )}
        </Stack>
      )}
    </Stack>
  );
}

// Each classification field is saved on its own; none is derived from another (spec 3.2).
function SubtopicEditor({ subtopic, run, onClose }) {
  const [error, setError] = useState(null);
  const url = `/api/subtopics/${subtopic.id}/`;
  const save = async (field, value) => setError(await run(() => api.patch(url, { [field]: value })));
  const reopen = async () => setError(await run(() => api.post(`${url}reopen/`)));

  // Focus moves into the editor, so keyboard and screen reader users land on it.
  const panel = useRef(null);
  useEffect(() => panel.current?.focus(), []);

  return (
    <li
      className="library-drawer"
      ref={panel}
      tabIndex={-1}
      aria-labelledby="classificar-subtema"
      onKeyDown={(e) => e.key === "Escape" && onClose()}
    >
      <h4 id="classificar-subtema">Classificar {subtopic.name}</h4>
      {error && (
        <StateMessage kind="error" title="Não foi possível salvar.">
          {error}
        </StateMessage>
      )}
      <Inline gap={4} align="start" className="field-row">
        <Select
          label="Nível"
          value={subtopic.level}
          options={toOptions(LEVELS)}
          onChange={(e) => save("level", e.target.value)}
        />
        <Select
          label="Dificuldade percebida"
          value={subtopic.perceived_difficulty}
          options={toOptions(DIFFICULTIES)}
          onChange={(e) => save("perceived_difficulty", e.target.value)}
        />
      </Inline>
      {/* Study status follows the rules of spec 4.4; only a completion can be undone (D-024). */}
      <div className="ui-field">
        <p className="ui-field__label">Status de estudo</p>
        <Inline gap={3}>
          <StudyStatusBadge status={subtopic.study_status} />
          {subtopic.study_status === "completed" && (
            <Button variant="secondary" onClick={reopen}>
              Reabrir subtema
            </Button>
          )}
        </Inline>
        <p className="ui-field__help">
          Muda sozinho ao abrir o primeiro bloco e quando você confirma a conclusão sugerida.
        </p>
      </div>
      <Switch
        label="Marcado para revisar"
        checked={subtopic.review_needed}
        onChange={(v) => save("review_needed", v)}
      />
      <Inline justify="between">
        <p className="t-meta">Cada campo é salvo assim que muda.</p>
        <Button variant="secondary" onClick={onClose}>
          Fechar
        </Button>
      </Inline>
    </li>
  );
}
