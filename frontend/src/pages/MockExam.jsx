import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import {
  Button,
  GeneratedByBadge,
  Icon,
  Inline,
  Markdown,
  Panel,
  Stack,
  StateMessage,
  Tag,
} from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import { clock, dateTime } from "./MockExams.jsx";
import QuestionsNav from "./QuestionsNav.jsx";
import { DIFFICULTIES, Option, ReportKey, TRUE_FALSE, optionsOf } from "./Questions.jsx";
import "./mockExam.css";
import "./performance.css";
import "./questions.css";

// One simulado (DECISIONS.md D-056). While it runs, every question is on one page and each
// choice is saved as a draft, with no key anywhere; the server ends it when the time runs out.
// Handed in, the same page shows the result per discipline and each question with its key.

const TICK_MS = 15000;

// The server keeps the last pick to arrive, so the picks of one question go one at a time, in the
// order they were made. Kept outside the screen, so leaving and coming back does not break it.
const sending = {};
const pending = (id) =>
  Promise.all(Object.keys(sending).map((key) => key.startsWith(`${id}/`) && sending[key]));

export default function MockExam({ id }) {
  const [exam, setExam] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(
    () =>
      // Back here with a pick still on its way, the simulado is read after it.
      pending(id).then(() => api.get(`/api/mock-exams/${id}/`)).then(
        (data) => {
          setExam(data);
          setError(null);
        },
        setError,
      ),
    [id],
  );

  useEffect(() => {
    load();
  }, [load]);

  return (
    <Stack gap={6}>
      <Stack gap={4}>
        <h1>Questões</h1>
        <QuestionsNav current="simulados" />
      </Stack>
      {error ? (
        <StateMessage
          kind={error.status === 404 ? "empty" : "error"}
          title={error.status === 404 ? "Simulado não encontrado." : "Não foi possível abrir o simulado."}
          action={
            error.status === 404 ? (
              <Button variant="secondary" href="#/simulados">
                Ver os simulados
              </Button>
            ) : (
              <Button onClick={load}>Tentar novamente</Button>
            )
          }
        >
          {error.status === 404 ? "Ele não existe ou é de outra conta." : error.message}
        </StateMessage>
      ) : !exam ? (
        <p className="t-meta">Carregando…</p>
      ) : exam.finished_at ? (
        <Result exam={exam} />
      ) : (
        <Sitting exam={exam} onOver={setExam} onEnded={load} />
      )}
    </Stack>
  );
}

function QuestionHead({ position, total, question }) {
  return (
    <Stack gap={3}>
      <h2 className="question__position" id={`q-${position}`}>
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
  );
}

function Sitting({ exam, onOver, onEnded }) {
  const [choices, setChoices] = useState(() =>
    Object.fromEntries(exam.items.map((item) => [item.position, item.choice])),
  );
  const [failed, setFailed] = useState({});
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [now, setNow] = useState(() => Date.now());
  const total = exam.items.length;
  const answered = Object.values(choices).filter(Boolean).length;
  const left = exam.ends_at ? new Date(exam.ends_at).getTime() - now : null;
  const picked = useRef(choices);
  const saved = useRef(choices);

  const finish = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const handedIn = picked.current;
      await pending(exam.id);
      if (picked.current !== handedIn) {
        throw new Error("Uma resposta não foi guardada: marque de novo e entregue.");
      }
      onOver(await api.post(`/api/mock-exams/${exam.id}/finish/`));
    } catch (err) {
      setError(`Não foi possível entregar. ${err.message}`);
      setBusy(false);
    }
  }, [exam.id, onOver]);

  // A clock, not a countdown to watch: it moves every 15 seconds and hands in at the end.
  useEffect(() => {
    if (!exam.ends_at) return undefined;
    const timer = setInterval(() => setNow(Date.now()), TICK_MS);
    return () => clearInterval(timer);
  }, [exam.ends_at]);
  const expired = left !== null && left <= 0;
  useEffect(() => {
    if (expired) finish();
  }, [expired, finish]);

  function show(position, choice) {
    picked.current = { ...picked.current, [position]: choice };
    setChoices(picked.current);
  }

  async function send(position, choice) {
    try {
      await api.post(`/api/mock-exams/${exam.id}/choose/`, { position, choice });
      saved.current = { ...saved.current, [position]: choice };
    } catch (err) {
      // The time ran out on the server: reading the simulado again shows its result.
      if (err.status === 409) onEnded();
      // Unless a newer pick is already waiting, back to what the server has.
      else if (picked.current[position] === choice) {
        show(position, saved.current[position]);
        setFailed((current) => ({ ...current, [position]: `Não foi possível guardar. ${err.message}` }));
      }
    }
  }

  function choose(position, choice) {
    show(position, choice);
    setFailed((current) => ({ ...current, [position]: null }));
    const key = `${exam.id}/${position}`;
    sending[key] = (sending[key] ?? Promise.resolve()).then(() => send(position, choice));
  }

  return (
    <Stack gap={5}>
      <Stack gap={2}>
        <h2 className="questions__generate-title">Simulado: {exam.source}</h2>
        <p className="t-meta">
          {total} questões, começou em {dateTime(exam.started_at)}.{" "}
          {exam.ends_at
            ? `Termina às ${clock(exam.ends_at)}; ao fim do tempo, ele é entregue com o que estiver marcado.`
            : "Sem limite de tempo."}{" "}
          As respostas ficam guardadas: dá para sair e continuar depois.
        </p>
      </Stack>
      {exam.items.map((item) => (
        <Panel as="section" key={item.position} className="question" aria-labelledby={`q-${item.position}`}>
          <Stack gap={5}>
            <QuestionHead position={item.position} total={total} question={item.question} />
            <div className="question__statement">
              <Markdown text={item.question.statement} />
            </div>
            <fieldset
              className="question__options"
              data-format={item.question.format}
              disabled={busy}
            >
              <legend className="visually-hidden">
                {item.question.format === "true_false" ? "Julgue o item" : "Alternativas"}
              </legend>
              {optionsOf(item.question).map(({ letter, text }) => (
                <Option
                  key={letter}
                  name={`simulado-${item.position}`}
                  letter={item.question.format === "true_false" ? null : letter}
                  text={text}
                  checked={choices[item.position] === letter}
                  onChange={() => choose(item.position, letter)}
                />
              ))}
            </fieldset>
            <ActionError>{failed[item.position]}</ActionError>
          </Stack>
        </Panel>
      ))}
      <div className="exam__bar" role="region" aria-label="Entrega do simulado">
        <p className="exam__status" aria-live="polite">
          <strong>
            Respondidas {answered} de {total}
          </strong>
          {left !== null && left > 0 && (
            <span className="t-meta">
              {" "}
              · faltam {Math.ceil(left / 60000)} min
            </span>
          )}
        </p>
        <ActionError>{error}</ActionError>
        {confirming ? (
          <Inline gap={3}>
            <span>
              {total - answered === 1 ? "1 questão está" : `${total - answered} questões estão`} em branco e
              conta{total - answered === 1 ? "" : "m"} como errada{total - answered === 1 ? "" : "s"}.
            </span>
            <Button loading={busy} loadingLabel="Entregando…" onClick={finish}>
              Entregar assim
            </Button>
            <Button variant="tertiary" onClick={() => setConfirming(false)} disabled={busy}>
              Voltar
            </Button>
          </Inline>
        ) : (
          <Button
            loading={busy}
            loadingLabel="Entregando…"
            onClick={() => (answered < total ? setConfirming(true) : finish())}
          >
            Entregar simulado
          </Button>
        )}
      </div>
    </Stack>
  );
}

function Result({ exam }) {
  const heading = useRef(null);
  const { result } = exam;
  const share = result.total ? Math.round((100 * result.correct) / result.total) : null;

  useEffect(() => heading.current?.focus(), []);

  return (
    <Stack gap={5}>
      <Panel raised>
        <Stack gap={5}>
          <Stack gap={2}>
            <h2 className="questions__generate-title" ref={heading} tabIndex={-1}>
              Resultado: {exam.source}
            </h2>
            <p className="exam__score">
              <strong>
                {result.correct} de {result.total}
              </strong>{" "}
              certas{share !== null && <span className="t-meta"> ({share}%)</span>}
            </p>
            <p className="t-meta">
              Entregue em {dateTime(exam.finished_at)}.
              {result.dropped > 0 &&
                ` ${result.dropped === 1 ? "1 questão saiu" : `${result.dropped} questões saíram`} do banco durante o simulado e não conta${result.dropped === 1 ? "" : "m"}.`}
            </p>
          </Stack>
          <ul className="performance__subjects" aria-label="Resultado por disciplina">
            {result.disciplines.map((d) => (
              <li key={d.name} className="exam__discipline">
                <span className="performance__name">{d.name}</span>
                <p className="performance__score">
                  <span className="performance__window">
                    {d.correct} de {d.total}
                  </span>
                  <span>{Math.round((100 * d.correct) / d.total)}%</span>
                  <span className="performance__bar" aria-hidden="true">
                    <span style={{ inlineSize: `${(100 * d.correct) / d.total}%` }} />
                  </span>
                </p>
              </li>
            ))}
          </ul>
          <Inline gap={3}>
            <Button variant="secondary" href="#/simulados">
              Novo simulado
            </Button>
            <Button variant="tertiary" href="#/desempenho">
              Ver o desempenho
            </Button>
          </Inline>
        </Stack>
      </Panel>
      {exam.items.map((item) => (
        <Corrected key={item.position} item={item} total={exam.items.length} />
      ))}
    </Stack>
  );
}

function Corrected({ item, total }) {
  const { question, choice, key } = item;
  const keyWord = question.format === "true_false" ? TRUE_FALSE.find((o) => o.letter === key)?.text : key;
  const verdict = !item.counted
    ? "Saiu do banco durante o simulado; não conta."
    : !choice
      ? `Em branco. Gabarito: ${keyWord}.`
      : item.correct
        ? "Você acertou."
        : `Você errou. Gabarito: ${keyWord}.`;

  return (
    <Panel as="section" className="question" aria-labelledby={`q-${item.position}`}>
      <Stack gap={5}>
        <QuestionHead position={item.position} total={total} question={question} />
        <div className="question__statement">
          <Markdown text={question.statement} />
        </div>
        <fieldset className="question__options" data-format={question.format} disabled>
          <legend className="visually-hidden">
            {question.format === "true_false" ? "Julgue o item" : "Alternativas"}
          </legend>
          {optionsOf(question).map(({ letter, text }) => (
            <Option
              key={letter}
              name={`correcao-${item.position}`}
              letter={question.format === "true_false" ? null : letter}
              text={text}
              checked={choice === letter}
              state={letter === key ? "key" : letter === choice ? "wrong" : null}
              chosen={letter === choice}
              onChange={() => {}}
            />
          ))}
        </fieldset>
        <Stack gap={5} className="question__answered">
          <p className="question__verdict" data-correct={item.counted ? item.correct : undefined}>
            <Icon name={!item.counted ? "info" : item.correct ? "check-circle" : "close"} size={24} />
            {verdict}
          </p>
          {item.choice_note && (
            <Stack gap={2}>
              <h3 className="question__subtitle">Por que não é a {choice}</h3>
              <Markdown text={item.choice_note} />
            </Stack>
          )}
          <details className="exam__details">
            <summary>Explicação e base</summary>
            <Stack gap={4}>
              <Stack gap={2}>
                <h3 className="question__subtitle">Explicação</h3>
                <Markdown text={item.explanation} />
              </Stack>
              <Stack gap={2}>
                <h3 className="question__subtitle">Base</h3>
                <Markdown text={item.basis} />
              </Stack>
            </Stack>
          </details>
          {item.counted && <ReportKey id={question.id} />}
        </Stack>
      </Stack>
    </Panel>
  );
}
