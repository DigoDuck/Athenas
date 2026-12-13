import { useCallback, useEffect, useState } from "react";

import { api } from "../api.js";
import {
  Breadcrumb,
  Button,
  Icon,
  Panel,
  Stack,
  StateMessage,
} from "../ui/index.js";
import { CardApproval } from "./ContentEditor.jsx";
import { SubtopicParts } from "./Study.jsx";
import "./study.css";

// The subtopic's cards as a part of their own, with a review goal (DECISIONS.md D-051): the
// pending ones are approved one at a time (spec 4.3), the active ones are listed with the back
// folded, and reviewing happens in Revisões, under the daily caps.
export default function Cards({ subtopicId }) {
  const [reading, setReading] = useState(null);
  const [cards, setCards] = useState(null);
  const [error, setError] = useState(null);
  const [version, setVersion] = useState(0);

  const fetchCards = useCallback(
    () => api.get(`/api/flashcards/?subtopic=${subtopicId}`),
    [subtopicId],
  );

  useEffect(() => {
    api.get(`/api/subtopics/${subtopicId}/reading/`).then(setReading, setError);
  }, [subtopicId]);

  useEffect(() => {
    fetchCards().then(setCards, setError);
  }, [fetchCards, version]);

  if (error || !reading || !cards) {
    return (
      <Stack gap={6}>
        <Breadcrumb items={[{ label: "Biblioteca", href: "#/biblioteca" }, { label: "Cartões" }]} />
        <h1>Cartões</h1>
        {error ? (
          <StateMessage kind="error" title="Não foi possível carregar os cartões.">
            {error.message}
          </StateMessage>
        ) : (
          <p className="t-meta">Carregando…</p>
        )}
      </Stack>
    );
  }

  const active = cards.filter((c) => c.state === "active");
  const pending = cards.filter((c) => c.state === "pending");
  const count = active.length + pending.length;

  return (
    <div className="study study--cards">
      <Stack gap={4} className="study__head">
        <Breadcrumb
          items={[
            { label: "Biblioteca", href: "#/biblioteca" },
            { label: reading.concept, href: "#/biblioteca" },
            { label: reading.subtopic },
          ]}
        />
        <h1>{reading.subtopic}</h1>
        <SubtopicParts subtopicId={subtopicId} current="cartoes" cards={count} />
      </Stack>
      <Panel as="article" raised className="study__column study__sheet" aria-labelledby="meta">
        <section className="study__section cards__goal">
          <h2 id="meta">Objetivo de revisão</h2>
          <p className="t-reading">
            Lembrar sem consultar o essencial de {reading.subtopic}
            {count ? `: ${count === 1 ? "1 fato" : `${count} fatos`}, um por cartão.` : "."} Cada
            cartão volta nas Revisões quando estiver perto de ser esquecido.
          </p>
        </section>
        {count === 0 ? (
          <StateMessage
            title="Este subtema não tem cartões."
            action={<Button href={`#/estudo/${subtopicId}`}>Voltar à leitura</Button>}
          >
            Os cartões vêm da seção Flashcards do conteúdo, ou são criados em Revisões.
          </StateMessage>
        ) : (
          <>
            {pending.length > 0 && (
              <section className="study__section">
                <h2>Para aprovar</h2>
                <p className="t-meta">
                  Um cartão só entra nas Revisões depois que você confere e aprova.
                </p>
                <CardApproval
                  subtopicId={subtopicId}
                  version={version}
                  generatedBy={reading.generated_by}
                  onDecide={() => setVersion((v) => v + 1)}
                />
              </section>
            )}
            {active.length > 0 && (
              <section className="study__section">
                <h2>Na revisão</h2>
                <ol className="cards__list">
                  {active.map((card) => (
                    <li key={card.id}>
                      <details>
                        <summary>
                          <span className="t-meta">{card.label || "Manual"}</span>
                          <span>{card.front}</span>
                          <Icon name="chevron-down" size={22} className="study__chevron" />
                        </summary>
                        <p className="study__text">{card.back}</p>
                      </details>
                    </li>
                  ))}
                </ol>
              </section>
            )}
          </>
        )}
        <footer className="study__finish">
          <span />
          <Button href="#/revisoes" iconEnd="arrow-right">
            Ir para as Revisões
          </Button>
        </footer>
      </Panel>
    </div>
  );
}
