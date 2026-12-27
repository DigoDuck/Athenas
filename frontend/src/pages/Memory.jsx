import { useCallback, useEffect, useState } from "react";

import { api } from "../api.js";
import { Button, List, ListRow, Panel, Stack, StateMessage } from "../ui/index.js";
import "./memory.css";

// Memória (spec 4.12, DECISIONS.md D-086): what stayed, in numbers no calendar cuts. A number still
// at zero is left out, and the areas come by name, so nothing reads as a score to fill.

const noun = (n, [one, many]) => (n === 1 ? one : many);
const count = (n, names) => `${n.toLocaleString("pt-BR")} ${noun(n, names)}`;
const FIRM = ["item firme", "itens firmes"];
const COMPLETED = ["subtema concluído", "subtemas concluídos"];
const STUDY_DAYS = ["dia de estudo", "dias de estudo"];

const inWords = (parts) => parts.filter(Boolean).join(" e ");

// Noon, so no time zone of the browser moves the day.
const dayInWords = (day) =>
  new Date(`${day}T12:00:00`).toLocaleDateString("pt-BR", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });

function figures({ firm, completed, study_days: days }) {
  return [
    {
      value: firm.total,
      label: FIRM,
      detail: inWords([
        firm.questions > 0 && count(firm.questions, ["questão", "questões"]),
        firm.cards > 0 && count(firm.cards, ["cartão", "cartões"]),
      ]),
    },
    {
      value: completed.subtopics,
      label: COMPLETED,
      detail:
        completed.concepts > 0 && count(completed.concepts, ["conceito completo", "conceitos completos"]),
    },
    {
      value: days.total,
      label: STUDY_DAYS,
      detail: days.since && `desde ${dayInWords(days.since)}`,
    },
  ].filter(({ value }) => value > 0);
}

export default function Memory() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(
    () =>
      api.get("/api/memory/").then(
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

  const shown = data ? figures(data) : [];

  return (
    <Stack gap={6}>
      <Stack gap={4}>
        <h1>Memória</h1>
        <p className="t-meta memory__intro">
          O que ficou do seu estudo até aqui. Uma questão que você acertou, ou um cartão que você lembrou,
          em três dias diferentes é um item firme, porque lembrar em dias separados costuma mostrar mais
          do que repetir no mesmo dia.
        </p>
      </Stack>
      {error ? (
        <StateMessage
          kind="error"
          title="Não foi possível carregar a memória."
          action={<Button onClick={load}>Tentar novamente</Button>}
        >
          {error}
        </StateMessage>
      ) : !data ? (
        <p className="t-meta">Carregando…</p>
      ) : shown.length === 0 ? (
        <StateMessage
          title="Sua memória começa aqui."
          action={
            <Button variant="secondary" href="#/inicio">
              Ir para o início
            </Button>
          }
        >
          Os itens firmes, os subtemas concluídos e os dias de estudo aparecem aqui conforme você estuda.
        </StateMessage>
      ) : (
        <>
          <Panel as="div">
            <ul className="memory__figures" aria-label="O que ficou">
              {shown.map(({ value, label, detail }) => (
                <li key={label[0]} className="memory__figure">
                  <span className="memory__value">{value.toLocaleString("pt-BR")}</span>{" "}
                  <span className="memory__label">{noun(value, label)}</span>{" "}
                  {detail && <span className="t-meta memory__detail">{detail}</span>}
                </li>
              ))}
            </ul>
          </Panel>
          {data.areas.length > 0 && (
            <Stack as="section" gap={4} aria-labelledby="memoria-areas">
              <h2 id="memoria-areas">Por área</h2>
              <List label="Áreas">
                {data.areas.map(({ id, name, firm, subtopics }) => (
                  <ListRow
                    key={id}
                    title={name}
                    meta={inWords([
                      firm > 0 && count(firm, FIRM),
                      subtopics > 0 && count(subtopics, COMPLETED),
                    ])}
                  />
                ))}
              </List>
            </Stack>
          )}
        </>
      )}
    </Stack>
  );
}
