import { useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { Button, Icon, Inline } from "../ui/index.js";
import "./planWeek.css";

const SETTINGS = "#/configuracoes";
const daysOf = (n) => (n === 1 ? "1 dia" : `${n} dias`);

// The plan, the week and the weekly invitation on Início (spec 4.5.7 to 4.5.9). Quiet lines on the
// board, under the day's reviews: the way forward stays the opening action.
export default function HomePlan({ plan, goal, week, invite }) {
  const [answer, setAnswer] = useState(null);
  const asking = invite && !answer;
  return (
    <>
      {plan && (
        <section className="home__reviews" aria-labelledby="home-plan">
          <Icon name="clock" size={28} />
          <h2 id="home-plan">Seu plano</h2>
          <p className="home-plan__text">
            {plan.sentence} {plan.fallback}
          </p>
          {!asking && (
            <a href={SETTINGS} aria-label="Mudar seu plano">
              Mudar
            </a>
          )}
        </section>
      )}
      {week && (
        <section className="home__reviews" aria-labelledby="home-week">
          <Icon name="check-circle" size={28} />
          <h2 id="home-week">Sua semana</h2>
          <p className="home-plan__text">
            {weekLine(week.done, goal)}
            {week.total > week.done && (
              <span className="t-meta"> {daysOf(week.total)} de estudo desde o começo.</span>
            )}
          </p>
        </section>
      )}
      {invite && (
        <Invitation
          kind={invite}
          goal={goal}
          hasPlan={Boolean(plan)}
          answer={answer}
          onAnswer={setAnswer}
        />
      )}
    </>
  );
}

function weekLine(done, goal) {
  // Out of reach, the server sends no goal, and nothing here says there was one.
  if (!goal) return `${daysOf(done)} de estudo nesta semana.`;
  if (done < goal) return `${done} de ${daysOf(goal)} nesta semana.`;
  return `Você chegou a ${daysOf(goal)} de estudo nesta semana${goal < 7 ? "; os outros são folga" : ""}.`;
}

function invitationText(kind, goal, hasPlan) {
  if (kind === "write") return "Um plano costuma ajudar a começar. Quer escrever o seu?";
  const week = goal ? `: ${daysOf(goal)}${goal === 1 ? " qualquer" : goal < 7 ? " quaisquer" : ""}` : "";
  // With a goal and no plan there is no plan to name, and a goal out of reach is not named either.
  return `Semana nova${week}. Quer manter ${hasPlan ? "seu plano" : "assim"} ou mudar?`;
}

const reveal = (line) => line?.scrollIntoView({ block: "end" });

function Invitation({ kind, goal, hasPlan, answer, onAnswer }) {
  const [sending, setSending] = useState(null);
  const [error, setError] = useState(null);
  const done = useRef(null);

  // The buttons leave with the answer, so the focus goes to the line that confirms it.
  useEffect(() => {
    if (answer) done.current?.focus();
  }, [answer]);

  async function send(name) {
    setSending(name);
    try {
      await api.post("/api/plan/answer/");
    } catch (e) {
      setSending(null);
      setError(`Sua resposta não foi salva. ${e.message}`);
      return;
    }
    if (name === "change") window.location.assign(SETTINGS);
    else onAnswer(name);
  }

  const button = (name, label) => (
    <Button
      variant="secondary"
      loading={sending === name}
      disabled={sending !== null && sending !== name}
      onClick={() => send(name)}
    >
      {label}
    </Button>
  );

  if (answer) {
    return (
      <p ref={done} tabIndex={-1} className="home-plan__invite t-meta">
        {answer !== "keep"
          ? "Certo. O plano fica em Configurações, se quiser."
          : hasPlan
            ? "Plano mantido."
            : "Certo, fica como está."}
      </p>
    );
  }
  return (
    <section className="home-plan__invite" aria-label="Convite da semana">
      <p>{invitationText(kind, goal, hasPlan)}</p>
      <Inline gap={3}>
        {kind === "write" ? button("change", "Escrever plano") : button("keep", "Manter")}
        {kind === "write" ? button("later", "Agora não") : button("change", "Mudar")}
      </Inline>
      {error && (
        // Under the buttons, so they stay put; brought into view at the window's bottom edge.
        <p ref={reveal} className="home-plan__error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
