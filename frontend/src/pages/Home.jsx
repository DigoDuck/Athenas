import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { Button, Icon, Inline, Panel, StateMessage } from "../ui/index.js";
import { startFocusSession } from "./Pomodoro.jsx";
import "./home.css";

// Home screen (spec 4.5.2, DECISIONS.md D-026, D-052): adaptive resume that never traps the
// learner on an already-completed subtopic, optional 1-click Pomodoro start, flagged subtopics,
// today's reviews, and each track's next step.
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

  const resume = home.resume ?? (home.last_stop && { action: "read", ...home.last_stop });
  const flagged = home.flagged_subtopics ?? [];
  const practiceTarget =
    resume?.subtopic ?? home.last_stop?.subtopic ?? null;

  return (
    <div className="scenic">
      <h1>Início</h1>
      <SmartHero
        resume={resume}
        hasSubtopics={home.has_subtopics}
        startingFocus={startingFocus}
        onFocusStart={goWithFocus}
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
        <section className="home__reviews" aria-labelledby="home-reviews">
          <Icon name="reviews" size={28} />
          <h2 id="home-reviews">Revisões de hoje</h2>
          {home.reviews_today > 0 ? (
            <>
              <p>
                {home.reviews_today === 1
                  ? "1 cartão para hoje."
                  : `${home.reviews_today} cartões para hoje.`}
              </p>
              <Button variant="tertiary" href="#/revisoes" iconEnd="arrow-right">
                Revisar
              </Button>
            </>
          ) : (
            <p>Nenhum cartão para hoje.</p>
          )}
        </section>
      </Panel>
    </div>
  );
}

function heroConfig(resume, hasSubtopics) {
  if (!resume && hasSubtopics) {
    return {
      eyebrow: "Uma etapa de cada vez",
      title: "Comece pela Biblioteca",
      subtitle: null,
      note: "Escolha um subtema e comece a ler.",
      href: "#/biblioteca",
      cta: "Abrir a Biblioteca",
      canFocus: false,
    };
  }
  if (!resume) {
    return {
      eyebrow: "Uma etapa de cada vez",
      title: "O que você quer estudar?",
      subtitle: null,
      note: "Leia, pratique e revise qualquer assunto num lugar só.",
      href: "#/novo-tema",
      cta: "Montar um tema",
      canFocus: false,
      other: { href: "#/questoes", icon: "list", label: "Resolver questões" },
    };
  }
  switch (resume.action) {
    case "practice":
      return {
        eyebrow: "Leitura em dia",
        title: resume.subtopic_name,
        subtitle: resume.concept_name,
        note: "Todas as seções foram lidas. Responda na Prática para fechar este ciclo.",
        href: `#/pratica/${resume.subtopic}`,
        cta: "Praticar agora",
        canFocus: true,
      };
    case "complete":
      return {
        eyebrow: "Pronto para concluir",
        title: resume.subtopic_name,
        subtitle: resume.concept_name,
        note: "Leitura e prática concluídas. Confirme a conclusão quando quiser avançar.",
        href: `#/pratica/${resume.subtopic}`,
        cta: "Revisar e concluir",
        canFocus: false,
      };
    case "next":
    case "start_track":
      return {
        eyebrow: resume.action === "start_track" ? "Comece sua trilha" : "Próximo subtema",
        title: resume.subtopic_name,
        subtitle: [resume.concept_name, resume.track_name].filter(Boolean).join(" · "),
        note: resume.completed_subtopic
          ? `Você concluiu ${resume.completed_subtopic}. Siga para a próxima leitura.`
          : "Uma etapa de cada vez.",
        href: `#/estudo/${resume.subtopic}`,
        cta: "Começar leitura",
        canFocus: true,
        pendingNotice: resume.pending_notice,
      };
    case "prepare_concept":
      return {
        eyebrow: "Próxima etapa da trilha",
        title: resume.concept_name,
        subtitle: resume.track_name,
        note: "Este conceito ainda não tem subtemas escritos.",
        href: `#/novo-tema?area=${encodeURIComponent(resume.area_name || "")}&trilha=${encodeURIComponent(resume.track_name || "")}`,
        cta: "Preparar em Novo tema",
        canFocus: false,
        pendingNotice: resume.pending_notice,
      };
    case "cards":
      return {
        eyebrow: "Curadoria pendente",
        title: resume.subtopic_name,
        subtitle: resume.concept_name,
        note: `${resume.pending_cards} ${resume.pending_cards === 1 ? "cartão aguarda" : "cartões aguardam"} sua conferência para entrar na revisão.`,
        href: `#/cartoes/${resume.subtopic}`,
        cta: "Conferir cartões",
        canFocus: false,
      };
    case "all_done":
      return {
        eyebrow: "Percurso concluído",
        title: resume.subtopic_name,
        subtitle: resume.concept_name,
        note: "Todos os subtemas atuais foram concluídos.",
        href: "#/cursos",
        cta: "Explorar cursos",
        canFocus: false,
      };
    default: {
      const progressNote =
        resume.sections_total > 0
          ? ` (${resume.sections_read} de ${resume.sections_total} seções lidas)`
          : "";
      return {
        eyebrow: "Continue de onde parou",
        title: resume.subtopic_name,
        subtitle: resume.concept_name,
        note: resume.block_heading ? (
          <>
            Retome em <strong>{resume.block_heading}</strong>
            {progressNote}.
          </>
        ) : null,
        href: `#/estudo/${resume.subtopic}`,
        cta: "Continuar leitura",
        canFocus: true,
      };
    }
  }
}

function SmartHero({ resume, hasSubtopics, startingFocus, onFocusStart }) {
  const hero = heroConfig(resume, hasSubtopics);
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
