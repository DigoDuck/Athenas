import { createElement, Fragment } from "react";

// The guided session's steps (DECISIONS.md D-066): warm up with what was already seen, then focus.

// How the focus step reads. `step` names it inside a sentence ("Depois: ..."), and `skip` is the
// button that goes to it past the warm-up.
export function heroConfig(resume, hasSubtopics) {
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
      note: "Peça um assunto ou cole um texto seu, como uma aula.",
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
        step: `praticar ${resume.subtopic_name}`,
        skip: "Pular para a prática",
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
        step: `revisar e concluir ${resume.subtopic_name}`,
        skip: "Pular para a conclusão",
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
        step: `começar a leitura de ${resume.subtopic_name}`,
        skip: "Pular para a leitura",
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
        step: `preparar ${resume.concept_name} em Novo tema`,
        skip: "Pular para Novo tema",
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
        step: `conferir os cartões de ${resume.subtopic_name}`,
        skip: "Pular para os cartões",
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
        step: "explorar os cursos",
        skip: "Pular para os cursos",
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
        note: resume.block_heading
          ? createElement(
              Fragment,
              null,
              "Retome em ",
              createElement("strong", null, resume.block_heading),
              `${progressNote}.`,
            )
          : null,
        href: `#/estudo/${resume.subtopic}`,
        cta: "Continuar leitura",
        step: `continuar a leitura de ${resume.subtopic_name}`,
        skip: "Pular para a leitura",
        canFocus: true,
      };
    }
  }
}

export const cardsToday = (count) =>
  count === 1 ? "1 cartão para hoje" : `${count} cartões para hoje`;

// D-067 derives this from `warmup.missed_next`.
const missedHref = () => null;

// The next step from `/api/session/` or `/api/home/`, or null with nothing left. `skip` lists the
// kinds to pass over.
export function nextStep({ warmup, resume }, skip = []) {
  if (warmup.reviews > 0 && !skip.includes("reviews")) {
    return {
      kind: "reviews",
      href: "#/revisoes",
      cta: "Revisar",
      note: cardsToday(warmup.reviews),
    };
  }
  if (warmup.missed > 0 && !skip.includes("missed")) {
    return { kind: "missed", href: missedHref(warmup.missed_next), cta: "Refazer agora", note: "" };
  }
  if (resume && !skip.includes("focus")) {
    const { href, cta, step } = heroConfig(resume);
    return { kind: "focus", href, cta, note: step };
  }
  return null;
}
