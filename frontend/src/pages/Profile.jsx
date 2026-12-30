import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { Badge, Button, Icon, Inline, List, ListRow, Panel, Stack, StateMessage } from "../ui/index.js";
import "./profile.css";

// Perfil (spec 4.13, DECISIONS.md D-088): the days of study in a year's grid and a level per
// theme. A theme is a track of the Roadmap and its assuntos are the track's concepts. A day
// without study has no words of its own, the themes come by name, and what the next level asks is
// stated, never charged.

const LEVELS = [
  ["beginner", "Iniciante"],
  ["basic", "Básico"],
  ["intermediate", "Intermediário"],
  ["advanced", "Avançado"],
  ["expert", "Especialista"],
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
const SUBTOPICS = ["subtema", "subtemas"];
const ITEMS = ["item", "itens"];
const rightOf = (right, answered) =>
  `${right} de ${count(answered, ITEMS)} ${answered === 1 ? "certo" : "certos"}`;
const duration = (minutes) =>
  minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} min`;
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
          <StudyDays days={data.days} />
          <Levels themes={data.themes} loose={data.loose} rules={data.rules} />
        </>
      )}
    </Stack>
  );
}

function StudyDays({ days }) {
  return (
    <Panel aria-labelledby="perfil-dias">
      <Stack gap={5}>
        <Stack gap={2}>
          <h2 id="perfil-dias">{count(days.total, DAYS)}</h2>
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
          aria-label={`Grade do último ano: ${count(Object.keys(days.grid).length, DAYS)}. A lista por mês, abaixo, traz cada dia.`}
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
            )}. Atividades por dia: ${isos
              // A no-break space, so a day never parts from its count at the end of a line.
              .map((iso) => `${Number(iso.slice(8))}\u00a0(${grid[iso]})`)
              .join(", ")}.`}
          />
        ))}
    </List>
  );
}

function Levels({ themes, loose, rules }) {
  return (
    <Panel aria-labelledby="perfil-niveis">
      <Stack gap={6}>
        <Stack gap={2}>
          <h2 id="perfil-niveis">Seu nível em cada tema</h2>
          <p className="t-meta profile__text">
            Tema é uma trilha do Roadmap, e os assuntos são os conceitos dela. O nível junta três
            medidas: quanto do tema você concluiu, o tempo de estudo e as suas respostas.
          </p>
        </Stack>
        {themes.length === 0 ? (
          <p>O nível aparece quando você começa a estudar um tema do Roadmap.</p>
        ) : (
          themes.map((theme) => <Theme key={theme.id} theme={theme} rules={rules} />)
        )}
        {loose.length > 0 && (
          <section className="profile__theme" aria-labelledby="perfil-fora">
            <Stack gap={2}>
              <h3 id="perfil-fora" className="t-subsection-title">
                Assuntos fora de um tema
              </h3>
              <p className="t-meta profile__text">
                O nível é por tema. Aqui fica o que tem estudo registrado e não está em nenhuma
                trilha do Roadmap.
              </p>
            </Stack>
            <ul className="profile__assuntos">
              {loose.map((concept) => (
                <Assunto key={concept.id} concept={concept} rules={rules} loose />
              ))}
            </ul>
          </section>
        )}
        <details className="profile__details">
          <summary>Como o nível é calculado</summary>
          <Rules rules={rules} />
        </details>
        <Inline>
          <Button variant="tertiary" href="#/desempenho">
            Ver acertos por assunto em Desempenho
          </Button>
          <Button variant="tertiary" href="#/memoria">
            Ver o que ficou em Memória
          </Button>
        </Inline>
      </Stack>
    </Panel>
  );
}

function Theme({ theme, rules }) {
  const { id, name, level, next, concepts, proof } = theme;
  const step = LEVELS.findIndex(([key]) => key === level);
  const titleId = `perfil-tema-${id}`;
  const share = theme.answered > 0 ? Math.floor((100 * theme.right) / theme.answered) : null;
  const canSit = next?.needs.some((need) => need.key === "proof" && !need.met && !need.blocked);
  return (
    <section className="profile__theme" aria-labelledby={titleId}>
      <div className="profile__theme-head">
        <h3 id={titleId} className="t-subsection-title profile__name">
          {name}
        </h3>
        <p className="profile__step">
          <span className="profile__meter" aria-hidden="true">
            {LEVELS.map(([key], i) => (
              <span key={key} data-on={i <= step || undefined} />
            ))}
          </span>
          <span>
            <span className="t-meta">Nível no tema: </span>
            <strong>{LEVELS[step][1]}</strong>
          </span>
        </p>
      </div>
      <dl className="profile__facts">
        <div>
          <dt>Progresso</dt>
          <dd>
            {theme.subtopics_done} de {count(theme.subtopics, SUBTOPICS)}
          </dd>
        </div>
        <div>
          <dt>Tempo de estudo</dt>
          <dd>{duration(Math.floor(theme.seconds / 60))}</dd>
        </div>
        <div>
          <dt>Respostas</dt>
          <dd>
            {share === null
              ? "nenhum item respondido"
              : `${rightOf(theme.right, theme.answered)} (${share}%)`}
          </dd>
        </div>
      </dl>
      {next ? (
        <div>
          <h4 className="profile__asks-title">O que {LEVELS.find(([key]) => key === next.level)[1]} pede</h4>
          <ul className="profile__asks">
            {next.needs.map((need) => (
              <Need key={need.key} need={need} theme={theme} rules={rules} />
            ))}
          </ul>
        </div>
      ) : (
        <p className="t-meta">Este é o nível mais alto de um tema.</p>
      )}
      {canSit && (
        <Button
          variant="secondary"
          href={`#/simulados?tema=${id}&questoes=${proof.size}`}
          className="profile__more"
          iconEnd="arrow-right"
        >
          Fazer a prova do tema
        </Button>
      )}
      <details className="profile__details">
        <summary>{count(concepts.length, ["assunto", "assuntos"])} deste tema</summary>
        <ul className="profile__assuntos">
          {concepts.map((concept) => (
            <Assunto key={concept.id} concept={concept} rules={rules} />
          ))}
        </ul>
      </details>
    </section>
  );
}

// What one ask of the next level reads as. A `blocked` ask is one that studying cannot meet: the
// theme lacks the material, so the line says what the theme needs, not what the person owes.
function askText({ key, have, need, blocked }, theme, rules) {
  const proof = theme.proof;
  switch (key) {
    case "progress":
      return blocked
        ? `Subtemas concluídos: ${have}. Este nível pede ${need}, e o tema tem ${count(theme.subtopics, SUBTOPICS)}.`
        : `Subtemas concluídos: ${have} (pede ${need})`;
    case "minutes":
      return `Tempo de estudo: ${duration(have)} (pede ${duration(need)})`;
    case "answered":
      return `Itens respondidos: ${have} (pede ${need})`;
    case "accuracy":
      return `Acertos: ${have}% (pede ${need}%)`;
    case "coverage":
      return `Cartões e perguntas do tema respondidos: ${have} (pede ${need} de ${theme.material})`;
    case "each":
      return `Assuntos com um subtema concluído: ${have} de ${need}`;
    case "recalled":
      return `Assuntos com ${rules.recalled} itens certos em dois dias diferentes: ${have} de ${need}`;
    case "depth":
      return blocked
        ? `Assuntos com ${rules.depth} subtemas ou mais: ${have} de ${need}. Faltam subtemas no restante.`
        : `Assuntos com ${rules.depth} subtemas ou mais: ${have} de ${need}`;
    case "mastered":
      return `Assuntos com domínio comprovado: ${have} de ${need}`;
    default:
      if (have >= need) return "Prova do tema: aprovada";
      if (!blocked) return `Prova do tema: um simulado com ${proof.size} questões do tema ou mais e ${rules.passing}% de acerto`;
      // The bank has the questions and their key was shown lately: nothing to add, only to wait.
      return proof.enough
        ? `Prova do tema: o gabarito das questões do tema apareceu há pouco. Cada uma volta a contar ${rules.fresh_days} dias depois.`
        : `Prova do tema: faltam questões objetivas. Ela pede ${proof.size}, pelo menos ${rules.proof_each} de cada assunto.`;
  }
}

function Need({ need, theme, rules }) {
  // The icon never speaks alone: each state but the open one has its words.
  const [icon, words] = need.met
    ? ["check-circle", " (atendido)"]
    : need.blocked
      ? ["info", " (não depende só de estudar)"]
      : ["circle", ""];
  return (
    <li data-met={need.met || undefined}>
      <Icon name={icon} size={18} />
      <span>
        {askText(need, theme, rules)}
        <span className="visually-hidden">{words}</span>
      </span>
    </li>
  );
}

function Assunto({ concept, rules, loose = false }) {
  const { name, area, subtopics, subtopics_done: done, answered, right, firm, mastered } = concept;
  const facts = [
    subtopics > 0
      ? `${done} de ${count(subtopics, SUBTOPICS)}${
          !loose && subtopics < rules.depth ? ` (o domínio pede ${rules.depth})` : ""
        }`
      : !loose && "em preparação, ainda sem subtemas",
    answered > 0 && rightOf(right, answered),
    firm > 0 && count(firm, ["firme", "firmes"]),
  ].filter(Boolean);
  return (
    <li className="profile__assunto">
      <span className="profile__assunto-name">
        {name}
        {loose && <span className="t-meta"> · {area}</span>}
      </span>
      <span className="t-meta">{facts.join(", ")}</span>
      {mastered && !loose && (
        <Badge tone="success" icon="check-circle">
          Domínio comprovado
        </Badge>
      )}
    </li>
  );
}

function Rules({ rules }) {
  const { levels, mastery } = rules;
  const share = ([part, whole]) => (part === whole ? "todos os" : `${part}/${whole} dos`);
  const asks = {
    basic: `${share(levels.basic.progress)} subtemas concluídos, ${levels.basic.answered} itens respondidos e ${levels.basic.accuracy}% de acerto.`,
    intermediate: `${share(levels.intermediate.progress)} subtemas (no mínimo ${levels.intermediate.least}), ${levels.intermediate.accuracy}% de acerto e ${levels.intermediate.coverage}% dos cartões e perguntas do tema respondidos.`,
    advanced: `${share(levels.advanced.progress)} subtemas (no mínimo ${levels.advanced.least}), com um concluído em cada assunto; ${levels.advanced.accuracy}% de acerto, ${levels.advanced.coverage}% dos cartões e perguntas respondidos e, em cada assunto, ${rules.recalled} itens certos em dois dias diferentes.`,
    expert: `${share(levels.expert.progress)} subtemas, ${rules.depth} ou mais em cada assunto; domínio comprovado de todos os assuntos e a prova do tema.`,
  };
  return (
    <Stack gap={3} className="profile__text">
      <p>
        O nível no tema diz quanto deste tema você estudou e acertou. Não é o nível do material, que
        aparece na Biblioteca, nem um certificado. Cada nível pede tudo o que os anteriores pedem.
      </p>
      <dl className="profile__scale">
        <div>
          <dt>Iniciante</dt>
          <dd>o tema começou.</dd>
        </div>
        {LEVELS.slice(1).map(([id, name]) => (
          <div key={id}>
            <dt>{name}</dt>
            <dd>{asks[id]}</dd>
          </div>
        ))}
      </dl>
      <p>
        Tempo: cada nível pede {rules.minutes} minutos de estudo para cada subtema que ele pede
        concluído. Conta o tempo entre dois registros seguidos, o começo ou o fim de uma atividade,
        quando ele é de até 15 minutos; uma pausa maior não entra. Um simulado conta a sua duração,
        até 2 minutos por questão respondida. É um piso, não um ritmo.
      </p>
      <p>
        Um item é uma questão, uma pergunta da Prática ou um cartão. Vale o último dia em que você
        respondeu: numa questão ou numa pergunta, o pior resultado do dia, e chute conta como erro;
        num cartão, a primeira avaliação do dia. Parcial numa pergunta não conta como acerto, e num
        cartão conta como lembrado. Item firme é o que você acertou em {rules.firm_days} dias
        diferentes.
      </p>
      <p>
        Domínio comprovado de um assunto: {rules.depth} subtemas ou mais, todos concluídos; pelo menos{" "}
        {mastery.answered} itens respondidos, com {rules.passing}% de acerto; {mastery.coverage}% dos
        cartões e perguntas do assunto respondidos; e {mastery.firm} itens firmes.
      </p>
      <p>
        Prova do tema: um simulado com {rules.proof_size} questões do tema ou mais, pelo menos{" "}
        {rules.proof_each} de cada assunto, e {rules.passing}% de acerto. Não conta a questão que
        você respondeu, ou que caiu em outro simulado encerrado, entre os {rules.fresh_days} dias
        antes da prova e o fim dela.
      </p>
      <p>
        O nível vale para o tema como ele está hoje. Ele só desce por algo que você faz, como errar
        itens, reabrir um subtema ou acrescentar subtemas, cartões, perguntas ou um assunto ao tema,
        e nunca porque o tempo passou. Um assunto novo com subtemas pede uma prova nova.
      </p>
    </Stack>
  );
}
