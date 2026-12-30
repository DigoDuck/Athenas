import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import {
  Button,
  Callout,
  GeneratedByBadge,
  Icon,
  Inline,
  Markdown,
  Panel,
  Select,
  Stack,
  StateMessage,
  Switch,
  Tag,
  TextArea,
  TextField,
} from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import QuestionsNav from "./QuestionsNav.jsx";
import SessionNext from "./SessionNext.jsx";
import { REDO_HREF } from "./sessionStep.js";
import { FocusToggle, useFocusMode } from "./useFocusMode.jsx";
import { WHY } from "./why.js";
import "./questions.css";

// Questões (DECISIONS.md D-050): the person's objective question bank, one question at a time.
// Key, explanation, basis and the line on a wrong choice come only with the answer, and "Gabarito
// errado" takes a question out of the bank. The filters live in the URL, so a filtered bank is a
// link. "Gerar questões" asks Claude for a batch that a second call checks blind before it reaches
// the bank.

const FILTERS = {
  caderno: "collection",
  disciplina: "discipline",
  assunto: "subject",
  banca: "board",
  dificuldade: "difficulty",
  formato: "question_format",
  busca: "q",
  situacao: "state",
};
export const DIFFICULTIES = { facil: "Fácil", media: "Média", dificil: "Difícil" };
const STATES = {
  "nao-respondidas": "Não respondidas",
  refazer: "Para refazer",
  erradas: "Erradas",
  acertadas: "Acertadas",
  todas: "Todas",
};
const FORMATS = { choices: "A a E", true_false: "Certo ou Errado" };
export const TRUE_FALSE = [
  { letter: "C", text: "Certo" },
  { letter: "E", text: "Errado" },
];
// The letters and texts a question offers: A to E, or Certo and Errado.
export const optionsOf = (question) =>
  question.format === "true_false"
    ? TRUE_FALSE
    : question.options.map((text, i) => ({ letter: "ABCDE"[i], text }));
const POLL_MS = 5000;
// One remembered request per account: people share browsers (D-060).
const requestKey = (account) => `athenas:questoes:pedido:${account}`;

const asOptions = (labels) => Object.entries(labels).map(([value, label]) => ({ value, label }));

function readQuery() {
  const query = new URLSearchParams(window.location.hash.split("?")[1] ?? "");
  const read = Object.fromEntries(Object.keys(FILTERS).map((name) => [name, query.get(name) ?? ""]));
  return { ...read, situacao: read.situacao || "nao-respondidas", subtema: query.get("subtema") ?? "" };
}

function writeQuery(query) {
  const kept = Object.entries(query).filter(([, value]) => value);
  window.history.replaceState(null, "", `#/questoes?${new URLSearchParams(kept)}`);
}

const bankParams = (query) =>
  Object.entries(FILTERS)
    .filter(([name]) => query[name])
    .map(([name, api]) => [api, query[name]]);

const bankUrl = (query) => `/api/objective-questions/?${new URLSearchParams(bankParams(query))}`;

export default function Questions({ account }) {
  const [query, setQuery] = useState(readQuery);
  const [bank, setBank] = useState(null);
  const [error, setError] = useState(null);
  const [index, setIndex] = useState(0);
  const [collections, setCollections] = useState([]);
  const [focusMode, toggleFocusMode] = useFocusMode();
  const current = bank?.ids[index];

  // Without the list the bank still works; only the Caderno choice is missing.
  const loadCollections = useCallback(
    () => api.get("/api/question-collections/").then(setCollections, () => {}),
    [],
  );
  useEffect(() => {
    loadCollections();
  }, [loadCollections]);

  // The filters on screen: an answer to earlier ones, arriving late, is dropped.
  const latest = useRef(query);
  useEffect(() => {
    latest.current = query;
  }, [query]);

  const load = useCallback(
    (keep) =>
      api.get(bankUrl(query)).then(
        (data) => {
          if (latest.current !== query) return;
          // The question on screen stays, answered or not: its explanation may still be open.
          const ids = keep === undefined || data.ids.includes(keep) ? data.ids : [keep, ...data.ids];
          // The reason line follows the list on screen, not a filter whose list is still loading.
          setBank({ ...data, ids, situacao: query.situacao });
          setError(null);
          setIndex(Math.max(0, ids.indexOf(keep)));
        },
        (e) => latest.current === query && setError(e.message),
      ),
    [query],
  );

  useEffect(() => {
    load();
  }, [load]);

  // The screen stays mounted when only the filters in the address change, as on a click on Questões
  // in the navigation. `writeQuery` replaces the state, which fires no hashchange.
  useEffect(() => {
    function syncQuery() {
      if (/^#\/questoes(\?|$)/.test(window.location.hash)) setQuery(readQuery());
    }
    window.addEventListener("hashchange", syncQuery);
    return () => window.removeEventListener("hashchange", syncQuery);
  }, []);

  function change(name, value) {
    // A caderno is its own set of questions, so choosing one starts from it alone.
    const cleared =
      name === "caderno" && Object.fromEntries(Object.keys(FILTERS).map((key) => [key, ""]));
    const next = {
      ...query,
      ...cleared,
      [name]: value,
      ...(name === "disciplina" && { assunto: "" }),
      ...(name === "caderno" && { situacao: query.situacao }),
    };
    setQuery(next);
    writeQuery(next);
  }

  return (
    <Stack gap={6}>
      <Stack gap={4}>
        <Inline justify="between">
          <h1>Questões</h1>
          <FocusToggle focusMode={focusMode} onToggle={toggleFocusMode} />
        </Inline>
        <QuestionsNav current="questoes" />
        <p className="t-meta questions__intro">
          Questões objetivas inéditas de qualquer assunto, escritas pelo Claude a partir das fontes que ele
          abriu. Uma segunda chamada resolve cada uma sem ver o gabarito, e só as que batem entram no seu
          banco.
        </p>
      </Stack>
      {error ? (
        <StateMessage
          kind="error"
          title="Não foi possível carregar o banco de questões."
          action={<Button onClick={() => load()}>Tentar novamente</Button>}
        >
          {error}
        </StateMessage>
      ) : !bank ? (
        <p className="t-meta">Carregando…</p>
      ) : (
        <Stack gap={5}>
          {bank.disciplines.length > 0 && (
            <Stack gap={3}>
              <Filters bank={bank} query={query} collections={collections} onChange={change} />
              <CollectionActions
                query={query}
                collection={collections.find((c) => String(c.id) === query.caderno)}
                onSaved={(saved) => {
                  loadCollections();
                  change("caderno", String(saved.id));
                }}
                onDeleted={() => {
                  loadCollections();
                  change("caderno", "");
                }}
              />
            </Stack>
          )}
          {bank.situacao === "refazer" && current !== undefined && <p className="t-meta">{WHY.redo}</p>}
          <div className="questions">
            {current !== undefined ? (
              <QuestionCard
                key={current}
                id={current}
                position={index + 1}
                total={bank.ids.length}
                onNext={() => setIndex(index + 1)}
              />
            ) : (
              <BankEnd bank={bank} query={query} onAgain={() => load()} onAll={() => change("situacao", "todas")} />
            )}
            <Generate
              account={account}
              generation={bank.generation}
              empty={bank.disciplines.length === 0}
              subtopicId={query.subtema}
              onLeaveSubtopic={() => change("subtema", "")}
              onDone={() => load(current)}
            />
          </div>
        </Stack>
      )}
    </Stack>
  );
}

function Filters({ bank, query, collections, onChange }) {
  const subjects = bank.subjects
    .filter((s) => !query.disciplina || String(s.discipline) === query.disciplina)
    .map((s) => ({ value: String(s.id), label: s.name }));
  // Prática opens the bank on its subject, which the bank does not list until it has a question.
  if (query.assunto && !subjects.some((s) => s.value === query.assunto)) {
    subjects.push({ value: query.assunto, label: "Ainda sem questões" });
  }
  // No board in the bank, no filter for it (D-063). One the link names stays, so it can be cleared.
  const boards = [...new Set([...bank.boards, query.banca])].filter(Boolean);
  const select = (name, label, options, placeholder) => (
    <Select
      label={label}
      value={query[name]}
      placeholder={placeholder}
      options={options}
      onChange={(e) => onChange(name, e.target.value)}
    />
  );
  return (
    <div className="questions__filters" role="group" aria-label="Filtros">
      {/* Applied on submit, not per key: every change reloads the bank and goes back to its start. */}
      <form
        key={query.busca}
        role="search"
        className="questions__search"
        onSubmit={(e) => {
          e.preventDefault();
          onChange("busca", e.currentTarget.elements.busca.value.trim());
        }}
      >
        <TextField
          label="Buscar no enunciado"
          name="busca"
          type="search"
          defaultValue={query.busca}
          maxLength={100}
        />
        <Button type="submit" variant="secondary" icon="search">
          Buscar
        </Button>
      </form>
      {collections.length > 0 &&
        select(
          "caderno",
          "Caderno",
          collections.map((c) => ({ value: String(c.id), label: `${c.name} (${c.size})` })),
          "Nenhum",
        )}
      {select(
        "disciplina",
        "Disciplina",
        bank.disciplines.map((d) => ({ value: String(d.id), label: d.name })),
        "Todas",
      )}
      {select("assunto", "Assunto", subjects, "Todos")}
      {boards.length > 0 &&
        select(
          "banca",
          "Banca",
          boards.map((b) => ({ value: b, label: b })),
          "Todas",
        )}
      {select("dificuldade", "Dificuldade", asOptions(DIFFICULTIES), "Todas")}
      {select("formato", "Formato", asOptions(FORMATS), "Todos")}
      {select("situacao", "Situação", asOptions(STATES))}
    </div>
  );
}

// Cadernos (D-056): the questions the filters show now, frozen under a name.
function CollectionActions({ query, collection, onSaved, onDeleted }) {
  const [mode, setMode] = useState(null);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(null);

  function open(next) {
    setMode(next);
    setError(null);
    setSaved(null);
  }

  async function save(e) {
    e.preventDefault();
    if (!name.trim()) {
      setError("Dê um nome ao caderno.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const created = await api.post("/api/question-collections/", {
        name,
        ...Object.fromEntries(bankParams(query)),
      });
      setMode(null);
      setName("");
      setSaved(`Caderno "${created.name}" salvo com ${created.size} ${created.size === 1 ? "questão" : "questões"}.`);
      onSaved(created);
    } catch (err) {
      setError(err.data?.name?.[0] ?? err.message);
    }
    setBusy(false);
  }

  async function remove() {
    setBusy(true);
    setError(null);
    try {
      await api.delete(`/api/question-collections/${collection.id}/`);
      setMode(null);
      onDeleted();
    } catch (err) {
      setError(`Não foi possível excluir. ${err.message}`);
    }
    setBusy(false);
  }

  if (mode === "save") {
    return (
      <form className="questions__collection" onSubmit={save} noValidate>
        <TextField
          label="Nome do caderno"
          help="Guarda as questões que estes filtros mostram agora; as que chegarem depois ficam fora."
          value={name}
          maxLength={80}
          autoFocus
          error={error}
          onChange={(e) => setName(e.target.value)}
        />
        <Inline>
          <Button type="submit" variant="secondary" loading={busy} loadingLabel="Salvando…">
            Salvar caderno
          </Button>
          <Button variant="tertiary" onClick={() => setMode(null)} disabled={busy}>
            Cancelar
          </Button>
        </Inline>
      </form>
    );
  }
  // Of the caderno it was opened on: choosing another one meanwhile must not aim it there.
  if (collection && mode === collection.id) {
    return (
      <Stack gap={3} className="questions__collection">
        <p>
          Excluir o caderno &ldquo;{collection.name}&rdquo;? As questões e as suas respostas continuam no banco.
        </p>
        <ActionError>{error}</ActionError>
        <Inline>
          <Button variant="secondary" loading={busy} loadingLabel="Excluindo…" onClick={remove}>
            Excluir caderno
          </Button>
          <Button variant="tertiary" onClick={() => setMode(null)} disabled={busy}>
            Cancelar
          </Button>
        </Inline>
      </Stack>
    );
  }
  return (
    <Stack gap={2}>
      {saved && (
        <p className="t-meta" role="status">
          {saved}
        </p>
      )}
      <Inline gap={3}>
        {collection ? (
          <>
            <Button variant="tertiary" icon="hourglass" href={`#/simulados?caderno=${collection.id}`}>
              Simulado deste caderno
            </Button>
            <Button variant="tertiary" icon="close" onClick={() => open(collection.id)}>
              Excluir caderno
            </Button>
          </>
        ) : (
          <Button variant="tertiary" icon="bookmark" onClick={() => open("save")}>
            Salvar como caderno
          </Button>
        )}
      </Inline>
    </Stack>
  );
}

function BankEnd({ bank, query, onAgain, onAll }) {
  if (bank.disciplines.length === 0) {
    return (
      <StateMessage title="Seu banco de questões está vazio.">
        Diga a disciplina e o assunto em Gerar questões. Em alguns minutos as primeiras chegam aqui.
      </StateMessage>
    );
  }
  const redoing = query.situacao === "refazer";
  const all = (
    <Button variant="secondary" onClick={onAll}>
      Ver todas, respondidas ou não
    </Button>
  );
  // Only the state filter is on, so an empty list is the day's, not the filters'. An open question
  // to redo is in Prática, so the session's next step stays here (D-067).
  if (redoing && bank.ids.length === 0 && bankParams(query).length === 1) {
    return (
      <StateMessage
        title="Nenhuma questão objetiva para refazer agora."
        action={
          <Inline gap={4} justify="center">
            <SessionNext skip={["reviews", REDO_HREF]} fallback={all} />
          </Inline>
        }
      >
        O que você erra ou chuta volta aqui em outro dia. O que você acerta volta mais tarde, até
        ficar firme.
      </StateMessage>
    );
  }
  if (bank.ids.length === 0) {
    return (
      <StateMessage
        title="Nenhuma questão com estes filtros."
        action={query.situacao !== "todas" && all}
      >
        Mude os filtros ou gere mais questões deste assunto.
      </StateMessage>
    );
  }
  if (redoing) {
    return (
      <StateMessage
        title="Você passou por estas questões."
        action={
          <Inline gap={4} justify="center">
            <SessionNext skip={["reviews", REDO_HREF]} fallback={all} />
            <Button variant="tertiary" icon="refresh" onClick={onAgain}>
              Recomeçar
            </Button>
          </Inline>
        }
      >
        Recomeçar mostra só as que você pulou.
      </StateMessage>
    );
  }
  return (
    <StateMessage
      title="Você passou por todas as questões deste filtro."
      action={<Button onClick={onAgain}>Recomeçar</Button>}
    >
      Recomeçar busca o banco de novo: em Não respondidas, Erradas e Acertadas, a lista segue a sua última
      resposta.
    </StateMessage>
  );
}

function QuestionCard({ id, position, total, onNext }) {
  const [question, setQuestion] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [event, setEvent] = useState(null);
  const [choice, setChoice] = useState("");
  const [guessed, setGuessed] = useState(false);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [sendError, setSendError] = useState(null);
  const heading = useRef(null);

  // One event per showing, as in Revisões; StrictMode's second run in dev must not start another.
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    api.get(`/api/objective-questions/${id}/`).then(setQuestion, setLoadError);
    api.post("/api/events/", { kind: "objective" }).then(setEvent, () => {});
  }, [id]);

  // A new question takes the focus, so the keyboard and the screen reader start from its top.
  useEffect(() => {
    if (question && position > 1) heading.current?.focus();
  }, [question, position]);

  async function answer(e) {
    e.preventDefault();
    if (!choice) {
      setSendError("Escolha uma resposta antes de responder.");
      return;
    }
    setBusy(true);
    setSendError(null);
    try {
      const opened = event ?? (await api.post("/api/events/", { kind: "objective" }));
      setEvent(opened);
      setResult(
        await api.post("/api/objective-answers/", { event: opened.id, question: id, choice, guessed }),
      );
    } catch (err) {
      setSendError(`Não foi possível enviar a resposta. ${err.message}`);
    }
    setBusy(false);
  }

  if (loadError) {
    return (
      <StateMessage
        kind={loadError.status === 404 ? "empty" : "error"}
        title={loadError.status === 404 ? "Esta questão saiu do banco." : "Não foi possível abrir a questão."}
        action={<Button onClick={onNext}>Próxima questão</Button>}
      >
        {loadError.status === 404 ? "Ela foi contestada ou removida." : loadError.message}
      </StateMessage>
    );
  }
  if (!question) return <p className="t-meta">Carregando a questão…</p>;

  const options = optionsOf(question);
  const keyText = options.find((o) => o.letter === result?.key);

  return (
    <Panel raised className="question">
      <Stack gap={5}>
        <Stack gap={3}>
          <h2 className="question__position" ref={heading} tabIndex={-1}>
            Questão {position} de {total}
          </h2>
          <Inline gap={2} className="question__badges">
            <Tag>{question.discipline}</Tag>
            <Tag>{question.subject}</Tag>
            {question.board && <Tag>Estilo {question.board}</Tag>}
            <Tag>{DIFFICULTIES[question.difficulty]}</Tag>
            {question.generated_by && <GeneratedByBadge by={question.generated_by} />}
          </Inline>
        </Stack>
        <div className="question__statement">
          <Markdown text={question.statement} />
        </div>
        <form onSubmit={answer}>
          <Stack gap={5}>
            <fieldset
              className="question__options"
              data-format={question.format}
              disabled={busy || result !== null}
            >
              <legend className="visually-hidden">
                {question.format === "true_false" ? "Julgue o item" : "Alternativas"}
              </legend>
              {options.map(({ letter, text }) => (
                <Option
                  key={letter}
                  name={`questao-${id}`}
                  letter={question.format === "true_false" ? null : letter}
                  text={text}
                  checked={choice === letter}
                  state={result && (letter === result.key ? "key" : letter === choice ? "wrong" : null)}
                  chosen={result && letter === choice}
                  onChange={() => {
                    setChoice(letter);
                    setSendError(null);
                  }}
                />
              ))}
            </fieldset>
            <ActionError>{sendError}</ActionError>
            {!result && (
              <>
                <Switch
                  label="Chutei"
                  description="Marque se respondeu sem ter certeza. A questão volta em outro dia."
                  checked={guessed}
                  onChange={(on) => !busy && setGuessed(on)}
                />
                <Inline justify="between">
                  <Button type="submit" loading={busy} loadingLabel="Enviando…">
                    Responder
                  </Button>
                  <Button variant="tertiary" onClick={onNext} disabled={busy}>
                    Pular
                  </Button>
                </Inline>
              </>
            )}
          </Stack>
        </form>
        {result && (
          <Answered result={result} keyText={keyText} id={id} format={question.format} onNext={onNext} />
        )}
      </Stack>
    </Panel>
  );
}

export function Option({ name, letter, text, checked, state, chosen, onChange }) {
  return (
    <label className="question__option" data-state={state || undefined}>
      <input type="radio" name={name} checked={checked} onChange={onChange} />
      {letter && (
        <span className="question__letter" aria-hidden="true">
          {letter}
        </span>
      )}
      <span className="question__text">
        {letter && <span className="visually-hidden">{letter}) </span>}
        {text}
      </span>
      {state && (
        <span className="question__mark">
          <Icon name={state === "key" ? "check-circle" : "close"} size={20} />
          {state === "key" ? (chosen ? "Sua resposta, certa" : "Gabarito") : "Sua resposta"}
        </span>
      )}
    </label>
  );
}

function Answered({ result, keyText, id, format, onNext }) {
  const verdict = useRef(null);
  // The key's option is marked above, so the verdict names only its letter or word.
  const key = format === "true_false" ? keyText?.text : result.key;

  useEffect(() => verdict.current?.focus(), []);

  return (
    <Stack gap={5} className="question__answered">
      {/* Focused when it appears, so the result is read out and the keyboard goes on from it. */}
      <p className="question__verdict" data-correct={result.correct} ref={verdict} tabIndex={-1}>
        <Icon name={result.correct ? "check-circle" : "close"} size={24} />
        {result.correct ? "Você acertou." : `Você errou. Gabarito: ${key}.`}
      </p>
      {result.guessed && (
        <Callout variant="info">Você marcou que chutou. Vale ler a explicação com calma.</Callout>
      )}
      {result.choice_note && (
        <Stack gap={2}>
          <h3 className="question__subtitle">Por que não é a {result.choice}</h3>
          <Markdown text={result.choice_note} />
        </Stack>
      )}
      <Stack gap={2}>
        <h3 className="question__subtitle">Explicação</h3>
        <Markdown text={result.explanation} />
      </Stack>
      <Stack gap={2}>
        <h3 className="question__subtitle">Base</h3>
        <Markdown text={result.basis} />
      </Stack>
      <ReportKey id={id}>
        <Button iconEnd="arrow-right" onClick={onNext}>
          Próxima questão
        </Button>
      </ReportKey>
    </Stack>
  );
}

// "Gabarito errado" (D-050): takes the question out of the bank and keeps it for review.
// `children` are the actions shown beside it while the form is closed.
export function ReportKey({ id, children }) {
  const [reporting, setReporting] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [reported, setReported] = useState(false);

  async function report(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/objective-questions/${id}/report/`, { note });
      setReported(true);
      setReporting(false);
    } catch (err) {
      setError(`Não foi possível enviar. ${err.message}`);
    }
    setBusy(false);
  }

  return (
    <>
      {reported && (
        <p className="t-meta" role="status">
          Questão retirada do seu banco. Ela fica guardada para revisão.
        </p>
      )}
      {reporting ? (
        <form onSubmit={report}>
          <Stack gap={3}>
            <TextArea
              label="O que está errado no gabarito? (opcional)"
              rows={3}
              maxLength={1000}
              value={note}
              autoFocus
              onChange={(e) => setNote(e.target.value)}
            />
            <ActionError>{error}</ActionError>
            <Inline>
              <Button type="submit" variant="secondary" loading={busy} loadingLabel="Enviando…">
                Tirar do banco
              </Button>
              <Button variant="tertiary" onClick={() => setReporting(false)} disabled={busy}>
                Cancelar
              </Button>
            </Inline>
          </Stack>
        </form>
      ) : (
        <Inline justify="between">
          {children}
          {!reported && (
            <Button variant="tertiary" icon="alert-circle" onClick={() => setReporting(true)}>
              Gabarito errado
            </Button>
          )}
        </Inline>
      )}
    </>
  );
}

// Storage can be full or blocked; the form still works, it only forgets the last request.
function readRequest(account) {
  try {
    const saved = JSON.parse(localStorage.getItem(requestKey(account)));
    return { discipline: "", subject: "", board: "", format: "choices", ...saved };
  } catch {
    return { discipline: "", subject: "", board: "", format: "choices" };
  }
}

function Generate({ account, generation, empty, subtopicId, onLeaveSubtopic, onDone }) {
  const [form, setForm] = useState(() => readRequest(account));
  const [errors, setErrors] = useState({});
  const [job, setJob] = useState(generation.running ? { id: generation.running, status: "running" } : null);
  const [starting, setStarting] = useState(false);
  const [subtopic, setSubtopic] = useState(null);
  // Until the subtopic is known, the request would go out for the last subject typed here.
  const waiting = Boolean(subtopicId) && subtopic?.id !== Number(subtopicId);
  const fromSubtopic = subtopicId && !waiting && !subtopic.missing ? subtopic : null;
  const running = job?.status === "running";
  // The latest callback, so a re-render of the bank never restarts the polling.
  const done = useRef(onDone);
  useEffect(() => {
    done.current = onDone;
  }, [onDone]);

  useEffect(() => {
    if (!subtopicId) return;
    const id = Number(subtopicId);
    api.get(`/api/subtopics/${id}/`).then(setSubtopic, () => setSubtopic({ id, missing: true }));
  }, [subtopicId]);

  const jobId = running ? job.id : null;
  useEffect(() => {
    if (!jobId) return undefined;
    let active = true;
    let timer;
    async function poll() {
      try {
        const latest = await api.get(`/api/generations/${jobId}/`);
        if (!active) return;
        if (latest.status === "running") {
          timer = setTimeout(poll, POLL_MS);
          return;
        }
        setJob(latest);
        done.current();
      } catch (e) {
        if (!active) return;
        if (e.status === 404) setJob(null);
        // Offline or a deploy in progress: the run goes on on the server, so ask again later.
        else timer = setTimeout(poll, POLL_MS * 3);
      }
    }
    timer = setTimeout(poll, POLL_MS);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [jobId]);

  const set = (name) => (e) => {
    setForm({ ...form, [name]: e.target.value });
    setErrors({ ...errors, [name]: null, form: null });
  };

  async function generate(e) {
    e.preventDefault();
    const required = fromSubtopic ? [] : ["discipline", "subject"];
    const missing = Object.fromEntries(
      required.filter((name) => !form[name].trim()).map((name) => [name, "Preencha este campo."]),
    );
    setErrors(missing);
    if (Object.keys(missing).length) return;
    setStarting(true);
    try {
      localStorage.setItem(requestKey(account), JSON.stringify(form));
    } catch {
      // Storage full or blocked: only the last request is not remembered.
    }
    try {
      const body = { ...form, subtopic: fromSubtopic?.id ?? null };
      setJob(await api.post("/api/objective-questions/generate/", body));
    } catch (err) {
      setErrors({ ...err.data, form: err.message });
    }
    setStarting(false);
  }

  if (!generation.enabled) {
    return (
      <Panel className="questions__generate">
        <Stack gap={3}>
          <h2 className="questions__generate-title">Gerar questões</h2>
          <p className="t-meta">A geração com IA está desligada neste servidor.</p>
        </Stack>
      </Panel>
    );
  }

  const left = generation.left;
  const quota =
    left === 0
      ? "Os lotes de hoje acabaram. Amanhã tem mais."
      : `${left === 1 ? "Resta 1 lote" : `Restam ${left} lotes`} de ${generation.limit} hoje, com ${generation.per_run} questões cada.`;

  return (
    <Panel className="questions__generate">
      <form onSubmit={generate} noValidate aria-labelledby="gerar-questoes">
        <Stack gap={4}>
          <h2 className="questions__generate-title" id="gerar-questoes">
            Gerar questões
          </h2>
          {fromSubtopic ? (
            <Stack gap={2}>
              <p>
                Do subtema <strong>{fromSubtopic.name}</strong>: as questões cobrem o texto dele.
              </p>
              <Inline>
                <Button variant="tertiary" onClick={onLeaveSubtopic}>
                  Escolher outro assunto
                </Button>
              </Inline>
            </Stack>
          ) : (
            <>
              <TextField
                label="Disciplina"
                value={form.discipline}
                maxLength={120}
                error={errors.discipline}
                onChange={set("discipline")}
              />
              <TextField
                label="Assunto"
                value={form.subject}
                maxLength={160}
                error={errors.subject}
                onChange={set("subject")}
              />
            </>
          )}
          <TextField
            label="Banca (opcional)"
            help="Para concurso ou vestibular, como FGV ou Enem. Só o estilo: nunca uma questão de prova real."
            value={form.board}
            maxLength={80}
            error={errors.board}
            onChange={set("board")}
          />
          <Select label="Formato" value={form.format} options={asOptions(FORMATS)} onChange={set("format")} />
          <ActionError>{errors.form}</ActionError>
          <Inline>
            <Button
              type="submit"
              variant={empty ? "primary" : "secondary"}
              loading={starting || running}
              loadingLabel="Gerando…"
              disabled={waiting || (left === 0 && !running)}
            >
              Gerar {generation.per_run} questões
            </Button>
          </Inline>
          <GenerationStatus job={job} running={running} quota={quota} />
        </Stack>
      </form>
    </Panel>
  );
}

function GenerationStatus({ job, running, quota }) {
  if (running) {
    return (
      <p className="t-meta" role="status">
        O Claude está pesquisando as fontes, escrevendo e conferindo as questões. Leva alguns minutos;
        pode fechar a página ou responder outras enquanto isso.
      </p>
    );
  }
  if (job?.status === "failed") {
    return (
      <Stack gap={2}>
        <ActionError>A geração não deu certo. {job.error}</ActionError>
        <p className="t-meta">{quota}</p>
      </Stack>
    );
  }
  return (
    <p className="t-meta" role="status">
      {job?.status === "done" && `${job.answer} `}
      {quota}
    </p>
  );
}
