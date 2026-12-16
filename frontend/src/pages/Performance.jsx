import { useCallback, useEffect, useState } from "react";

import { api } from "../api.js";
import { Button, Panel, Stack, StateMessage } from "../ui/index.js";
import QuestionsNav from "./QuestionsNav.jsx";
import "./performance.css";

// Desempenho (DECISIONS.md D-055): answers and accuracy per discipline and subject over the last
// 7 and 30 days. The server counts the first answer of each question per day and leaves out a
// percentage under its minimum; the order is by name, so nothing reads as a ranking.

const WINDOWS = [
  ["last_7", "7 dias"],
  ["last_30", "30 dias"],
];

export default function Performance() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(
    () =>
      api.get("/api/objective-questions/performance/").then(
        (result) => {
          setData(result);
          setError(null);
        },
        (e) => setError(e.message),
      ),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  return (
    <Stack gap={6}>
      <Stack gap={4}>
        <h1>Questões</h1>
        <QuestionsNav current="desempenho" />
        <p className="t-meta performance__intro">
          Quanto você acerta nas questões objetivas, por disciplina e assunto. Vale a primeira resposta
          de cada questão em cada dia, porque depois dela o gabarito já apareceu. A porcentagem aparece a
          partir de {data?.min_answers ?? 5} respostas; questões com gabarito reportado ficam de fora.
        </p>
      </Stack>
      {error ? (
        <StateMessage
          kind="error"
          title="Não foi possível carregar o desempenho."
          action={<Button onClick={load}>Tentar novamente</Button>}
        >
          {error}
        </StateMessage>
      ) : !data ? (
        <p className="t-meta">Carregando…</p>
      ) : data.disciplines.length === 0 ? (
        <StateMessage
          title="Nenhuma resposta nos últimos 30 dias."
          action={
            <Button variant="secondary" href="#/questoes">
              Ir para o banco
            </Button>
          }
        >
          O desempenho aparece aqui conforme você responde questões.
        </StateMessage>
      ) : (
        data.disciplines.map((discipline) => (
          <Panel as="section" key={discipline.id} aria-labelledby={`disciplina-${discipline.id}`}>
            <Stack gap={5}>
              <div className="performance__head">
                <h2 className="performance__discipline" id={`disciplina-${discipline.id}`}>
                  {discipline.name}
                </h2>
                <Scores node={discipline} />
              </div>
              <ul className="performance__subjects" aria-label={`Assuntos de ${discipline.name}`}>
                {discipline.subjects.map((subject) => (
                  <li key={subject.id} className="performance__subject">
                    <span className="performance__name">{subject.name}</span>
                    <Scores node={subject} />
                    <Button
                      variant="tertiary"
                      href={`#/questoes?disciplina=${discipline.id}&assunto=${subject.id}&situacao=erradas`}
                    >
                      Ver erradas<span className="visually-hidden"> de {subject.name}</span>
                    </Button>
                  </li>
                ))}
              </ul>
            </Stack>
          </Panel>
        ))
      )}
    </Stack>
  );
}

function Scores({ node }) {
  return WINDOWS.map(([key, label]) => <Score key={key} label={label} {...node[key]} />);
}

// The bar only repeats the number beside it, so screen readers get the text alone.
function Score({ label, answered, accuracy }) {
  const count = `${answered} ${answered === 1 ? "resposta" : "respostas"}`;
  return (
    <p className="performance__score">
      <span className="performance__window">{label}</span>
      {accuracy === null ? (
        <span className="t-meta">{answered === 0 ? "sem respostas" : count}</span>
      ) : (
        <>
          <span>
            <strong>{accuracy}%</strong> <span className="t-meta">em {count}</span>
          </span>
          <span className="performance__bar" aria-hidden="true">
            <span style={{ inlineSize: `${accuracy}%` }} />
          </span>
        </>
      )}
    </p>
  );
}
