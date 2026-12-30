import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { Button, Icon, Inline, Panel, StateMessage } from "../ui/index.js";
import HomePlan from "./HomePlan.jsx";
import { startFocusSession } from "./Pomodoro.jsx";
import { cardsToday, heroConfig, nextStep, warmupNote } from "./sessionStep.js";
import "./home.css";

// Home screen (spec 4.5.2, DECISIONS.md D-026, D-052, D-066, D-067): the warm-up first, then the
// adaptive resume that never traps the learner on an already-completed subtopic, optional 1-click
// Pomodoro start, flagged subtopics, and each track's next step.
export default function Home() {
  const [home, setHome] = useState(null);
  const [error, setError] = useState(null);
  const [startingFocus, setStartingFocus] = useState(false);
  // StrictMode runs effects twice in dev; one load is one `app_opened`, not two.
  const loaded = useRef(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setHome(await api.post("/api/home/"));
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    if (loaded.current) return;
    loaded.current = true;
    load();
  }, [load]);

  async function goWithFocus(href) {
    setStartingFocus(true);
    try {
      await startFocusSession();
    } catch {
      // Even if reading settings fails, navigation is never blocked.
    }
    setStartingFocus(false);
    window.location.hash = href;
  }

  if (error || !home) {
    return (
      <div className="scenic">
        <h1>Início</h1>
        <Panel raised className="scenic__board">
          {error ? (
            <StateMessage
              kind="error"
              title="Não foi possível carregar o início."
              action={<Button onClick={load}>Tentar novamente</Button>}
            >
              {error}
            </StateMessage>
          ) : (
            <p className="t-meta">Carregando…</p>
          )}
        </Panel>
      </div>
    );
  }

  const flagged = home.flagged_subtopics ?? [];
  const practiceTarget = home.resume?.subtopic ?? home.last_stop?.subtopic ?? null;

  return (
    <div className="scenic">
      <h1>Início</h1>
      <SmartHero
        hero={homeHero(home)}
        startingFocus={startingFocus}
        onFocusStart={goWithFocus}
        canClose={home.studied_today && home.warmup.reviews + home.warmup.missed === 0}
      />
      <Panel raised className="scenic__board">
        {(home.next_steps.length > 0 || practiceTarget || flagged.length > 0) && (
          <div className="home__columns">
            {home.next_steps.length > 0 && <NextSteps steps={home.next_steps} />}
            {flagged.length > 0 ? (
              <FlaggedSubtopics items={flagged} />
            ) : (
              practiceTarget && (
                <section className="home__column" aria-labelledby="home-practice">
                  <h2 id="home-practice">Coloque em palavras</h2>
                  <div className="home__item">
                    <Icon name="pencil" size={32} />
                    <p className="home__lead">Pratique o conteúdo que está estudando.</p>
                  </div>
                  <div className="home__indent">
                    <Button
                      variant="secondary"
                      icon="pencil"
                      href={`#/pratica/${practiceTarget}`}
                    >
                      Abrir prática
                    </Button>
                  </div>
                </section>
              )
            )}
          </div>
        )}
        <div className="home__lines">
          <section className="home__reviews" aria-labelledby="home-reviews">
            <Icon name="reviews" size={28} />
            <h2 id="home-reviews">Revisões de hoje</h2>
            {/* The way in is the opening action above, so this only says how many. */}
            <p>
              {home.reviews_today > 0 ? cardsToday(home.reviews_today) : "Nenhum cartão para hoje"}.
            </p>
          </section>
          {home.plan_week && <HomePlan {...home.plan_week} />}
        </div>
      </Panel>
    </div>
  );
}

// While the warm-up has something, it leads and the focus step is one touch away.
function homeHero(home) {
  const focus = heroConfig(home.resume, home.has_subtopics);
  if (home.warmup.reviews + home.warmup.missed === 0) return focus;
  const { href, cta } = nextStep(home);
  return {
    eyebrow: "Aquecer",
    title: "Comece pelo que você já viu",
    subtitle: warmupNote(home.warmup),
    note: focus.step && <span className="home__then">Depois: {focus.step}.</span>,
    href,
    cta,
    canFocus: true,
    other: { href: focus.href, label: focus.skip ?? focus.cta },
    pendingNotice: focus.pendingNotice,
  };
}

function SmartHero({ hero, startingFocus, onFocusStart, canClose }) {
  return (
    <section className="scenic__hero scenic__opening" aria-labelledby="home-title">
      <p className="scenic__eyebrow">{hero.eyebrow}</p>
      <h2 id="home-title" className="scenic__title">
        {hero.title}
      </h2>
      {hero.subtitle && <p className="scenic__subtitle">{hero.subtitle}</p>}
      {hero.note && <p className="scenic__note">{hero.note}</p>}
      <Inline gap={3} className="scenic__action">
        <Button href={hero.href} iconEnd="arrow-right">
          {hero.cta}
        </Button>
        {hero.canFocus && (
          <Button
            variant="secondary"
            icon="clock"
            loading={startingFocus}
            loadingLabel="Iniciando…"
            onClick={() => onFocusStart(hero.href)}
          >
            Iniciar com foco
          </Button>
        )}
        {hero.other && (
          <Button variant="secondary" icon={hero.other.icon} href={hero.other.href}>
            {hero.other.label}
          </Button>
        )}
      </Inline>
      {canClose && (
        <p className="home__close">
          <a href="#/fechar">Encerrar por hoje</a>
        </p>
      )}
      {hero.pendingNotice && (
        <p className="home__pending-note">
          <a href={`#/cartoes/${hero.pendingNotice.subtopic}`}>
            {hero.pendingNotice.count}{" "}
            {hero.pendingNotice.count === 1 ? "cartão pendente" : "cartões pendentes"} em{" "}
            {hero.pendingNotice.subtopic_name}
          </a>
        </p>
      )}
    </section>
  );
}

function NextSteps({ steps }) {
  return (
    <section className="home__column" aria-labelledby="home-path">
      <h2 id="home-path">Seu percurso</h2>
      <ul className="home__steps">
        {steps.map((step) => {
          const href = step.subtopic ? `#/estudo/${step.subtopic}` : "#/roadmap";
          return (
            <li key={step.track_name} className="home__item">
              <Icon name="graduation" size={32} />
              <div>
                <a className="home__lead home__step-link" href={href}>
                  {step.track_name}
                </a>
                <p className="home__meta">
                  Próximo passo: {step.concept_name}
                  {step.subtopic_name && ` · ${step.subtopic_name}`}
                </p>
              </div>
            </li>
          );
        })}
      </ul>
      <div className="home__indent">
        <Button variant="tertiary" href="#/roadmap" iconEnd="arrow-right" className="home__link">
          Ver roadmap
        </Button>
      </div>
    </section>
  );
}

function FlaggedSubtopics({ items }) {
  return (
    <section className="home__column" aria-labelledby="home-flagged">
      <h2 id="home-flagged">Marcados para revisar</h2>
      <ul className="home__flagged">
        {items.slice(0, 3).map((item) => (
          <li key={item.id}>
            <a className="home__flagged-link" href={`#/estudo/${item.id}`}>
              <Icon name="bookmark" size={20} />
              <span>
                <strong>{item.name}</strong>
                <span className="t-meta"> · {item.concept_name}</span>
              </span>
            </a>
          </li>
        ))}
      </ul>
      <div className="home__indent">
        <Button
          variant="tertiary"
          href="#/biblioteca?filtro=revisar"
          iconEnd="arrow-right"
          className="home__link"
        >
          Ver todos na Biblioteca
        </Button>
      </div>
    </section>
  );
}
