import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { Button, List, ListRow, Panel, Stack, StateMessage } from "../ui/index.js";
import "./profile.css";

// Perfil (spec 4.12, DECISIONS.md D-088): the days of study in a year's grid and a level per
// concept read from the answers. A day without study has no words of its own, and the concepts
// come by name, so nothing here reads as a charge or a ranking.

const LEVELS = [
  ["starting", "Começando", "menos de 60% dos itens certos na última vez."],
  ["building", "Em construção", "de 60% a menos de 80%."],
  ["steady", "Consistente", "80% ou mais."],
  ["firm", "Firme", "80% ou mais, e pelo menos metade dos itens certa em três dias diferentes."],
];

// The last tone has no upper end.
const TONES = [
  [1, "1 a 4"],
  [5, "5 a 14"],
  [15, "15 a 29"],
  [30, "30 ou mais"],
];
const toneOf = (activities) => TONES.filter(([from]) => activities >= from).length;

const WEEKS = 53; // as in `profile.css` and the API

const count = (n, [one, many]) => `${n.toLocaleString("pt-BR")} ${n === 1 ? one : many}`;
const DAYS = ["dia de estudo", "dias de estudo"];
const ACTIVITIES = ["atividade", "atividades"];

// Noon, so no time zone of the browser moves the day.
const parseDay = (iso) => new Date(`${iso}T12:00:00`);
const isoDay = (date) =>
  [date.getFullYear(), date.getMonth() + 1, date.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
const inWords = (date, options) =>
  date.toLocaleDateString("pt-BR", { day: "numeric", month: "long", ...options });

export default function Profile({ account }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(
    () =>
      api.get("/api/profile/").then(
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

  const studied = data && data.days.total > 0;

  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <h1>Perfil</h1>
        <p className="t-meta profile__account">
          {account}
          {studied && `, estudando aqui desde ${inWords(parseDay(data.days.first), { year: "numeric" })}`}
        </p>
      </Stack>
      {error ? (
        <StateMessage
          kind="error"
          title="Não foi possível carregar o perfil."
          action={<Button onClick={load}>Tentar novamente</Button>}
        >
          {error}
        </StateMessage>
      ) : !data ? (
        <p className="t-meta">Carregando…</p>
      ) : !studied ? (
        <StateMessage
          title="Seu perfil começa aqui."
          action={
            <Button variant="secondary" href="#/inicio">
              Ir para o início
            </Button>
          }
        >
          Seus dias de estudo e o seu nível em cada tema aparecem conforme você estuda.
        </StateMessage>
      ) : (
        <>
          <StudyDays days={data.days} totals={data.totals} />
          <Levels concepts={data.concepts} minItems={data.min_items} />
        </>
      )}
    </Stack>
  );
}

function StudyDays({ days, totals }) {
  const facts = [
    totals.completed_subtopics > 0 &&
      count(totals.completed_subtopics, ["subtema concluído", "subtemas concluídos"]),
    totals.firm_items > 0 && count(totals.firm_items, ["item firme", "itens firmes"]),
  ].filter(Boolean);
  return (
    <Panel aria-labelledby="perfil-dias">
      <Stack gap={5}>
        <Stack gap={2}>
          <h2 id="perfil-dias">{count(days.total, DAYS)}</h2>
          {facts.length > 0 && <p>{facts.join(" e ")}</p>}
          <p className="t-meta profile__text">
            Cada quadrado é um dia. A cor fica mais forte com o número de atividades: partes lidas,
            respostas, cartões revisados e cópias no caderno.
          </p>
        </Stack>
        <DayGrid days={days} />
        <details className="profile__details">
          <summary>Ver os dias por mês</summary>
          <Months grid={days.grid} />
        </details>
      </Stack>
    </Panel>
  );
}

function DayGrid({ days }) {
  const [shown, setShown] = useState(days.today);
  const scroller = useRef(null);
  // On a narrow window the year scrolls sideways: it opens on today, at the right end.
  useEffect(() => {
    scroller.current.scrollLeft = scroller.current.scrollWidth;
  }, []);

  const cells = [];
  for (const date = parseDay(days.start); isoDay(date) <= days.today; date.setDate(date.getDate() + 1)) {
    cells.push({ iso: isoDay(date), date: new Date(date) });
  }
  const months = cells.flatMap(({ date }, i) => {
    const column = Math.floor(i / 7) + 1;
    // Three columns per name: none too close to the next one or to the end of the year.
    const starts = i === 0 ? date.getDate() <= 7 : date.getDate() === 1;
    return starts && column <= WEEKS - 2 ? [{ column, name: date.toLocaleDateString("pt-BR", { month: "short" }) }] : [];
  });

  const activities = days.grid[shown];
  const day = inWords(parseDay(shown), { weekday: "long" });

  return (
    <div className="profile__grid">
      <div className="profile__scroller" ref={scroller}>
        <div className="profile__months" aria-hidden="true">
          {months.map(({ column, name }) => (
            <span key={column} style={{ gridColumn: `${column} / span 3` }}>
              {name.replace(".", "")}
            </span>
          ))}
        </div>
        <div className="profile__weekdays" aria-hidden="true">
          <span>seg</span>
          <span>qua</span>
          <span>sex</span>
        </div>
        <div
          className="profile__cells"
          role="img"
          aria-label={`Grade do último ano: ${count(Object.keys(days.grid).length, DAYS)}. A lista por mês, abaixo, diz quais.`}
          onPointerOver={(e) => e.target.dataset.day && setShown(e.target.dataset.day)}
          onPointerLeave={(e) => e.pointerType === "mouse" && setShown(days.today)}
        >
          {cells.map(({ iso }) => (
            <span
              key={iso}
              data-day={iso}
              data-tone={toneOf(days.grid[iso] ?? 0)}
              data-before={iso < days.first || undefined}
              data-today={iso === days.today || undefined}
            />
          ))}
        </div>
      </div>
      <div className="profile__foot t-meta">
        <p>
          {shown === days.today ? `Hoje, ${day}` : day}
          {activities && `: ${count(activities, ACTIVITIES)}`}
        </p>
        <ul className="profile__legend" aria-label="Atividades por dia">
          {TONES.map(([from, label], i) => (
            <li key={from}>
              <span data-tone={i + 1} aria-hidden="true" />
              {label}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Months({ grid }) {
  const months = {};
  for (const iso of Object.keys(grid).sort()) (months[iso.slice(0, 7)] ??= []).push(iso);
  return (
    <List label="Dias de estudo por mês">
      {Object.entries(months)
        .reverse()
        .map(([month, isos]) => (
          <ListRow
            key={month}
            title={parseDay(`${month}-01`).toLocaleDateString("pt-BR", { month: "long", year: "numeric" })}
            meta={`${count(isos.length, DAYS)}, ${count(
              isos.reduce((sum, iso) => sum + grid[iso], 0),
              ACTIVITIES,
            )}. Dias ${isos.map((iso) => Number(iso.slice(8))).join(", ")}.`}
          />
        ))}
    </List>
  );
}

function Levels({ concepts, minItems }) {
  const areas = {};
  for (const concept of concepts) (areas[concept.area] ??= []).push(concept);
  return (
    <Panel aria-labelledby="perfil-niveis">
      <Stack gap={5}>
        <Stack gap={2}>
          <h2 id="perfil-niveis">Seu nível em cada tema</h2>
          <p className="t-meta profile__text">
            Vem das suas respostas em questões, perguntas da Prática e cartões. Ler ou concluir um subtema
            não muda o nível, e ele não cai só porque o tempo passou.
          </p>
        </Stack>
        {concepts.length === 0 ? (
          <p>O nível de um tema aparece quando você responde as primeiras questões ou cartões dele.</p>
        ) : (
          Object.entries(areas).map(([area, rows]) => (
            <section key={area} aria-label={area}>
              <h3 className="profile__area">{area}</h3>
              <ul className="profile__levels">
                {rows.map((concept) => (
                  <Level key={concept.id} concept={concept} minItems={minItems} />
                ))}
              </ul>
            </section>
          ))
        )}
        <details className="profile__details">
          <summary>Como o nível é calculado</summary>
          <Stack gap={3} className="profile__text">
            <p>
              Um item é uma questão, uma pergunta ou um cartão que você já respondeu. Vale a primeira
              resposta de cada item em cada dia, porque depois dela a resposta certa já apareceu.
            </p>
            <dl className="profile__scale">
              {LEVELS.map(([id, name, rule]) => (
                <div key={id}>
                  <dt>{name}</dt>
                  <dd>{rule}</dd>
                </div>
              ))}
            </dl>
            <p>
              Item firme é o que você acertou em três dias diferentes ou mais. Itens novos entram na
              conta, então um tema pode sair de Firme enquanto eles ainda não firmaram.
            </p>
          </Stack>
        </details>
        <Button variant="tertiary" href="#/desempenho" className="profile__more">
          Ver acertos por assunto em Desempenho
        </Button>
      </Stack>
    </Panel>
  );
}

function Level({ concept, minItems }) {
  const { name, answered, right, firm, level } = concept;
  const step = LEVELS.findIndex(([id]) => id === level);
  const items = count(answered, ["item respondido", "itens respondidos"]);
  return (
    <li className="profile__level">
      <span className="profile__name">{name}</span>
      <span className="profile__step">
        <span className="profile__meter" aria-hidden="true">
          {LEVELS.map(([id], i) => (
            <span key={id} data-on={i <= step || undefined} />
          ))}
        </span>
        {level ? <strong>{LEVELS[step][1]}</strong> : <span className="t-meta">Poucos dados</span>}
      </span>
      <span className="t-meta">
        {level
          ? [
              items,
              `${count(right, ["certo", "certos"])} na última vez`,
              firm > 0 && count(firm, ["firme", "firmes"]),
            ]
              .filter(Boolean)
              .join(", ")
          : `${items}. O nível aparece a partir de ${minItems}.`}
      </span>
    </li>
  );
}
