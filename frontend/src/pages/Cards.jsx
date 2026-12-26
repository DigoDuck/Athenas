import { useCallback, useEffect, useState } from "react";

import { api } from "../api.js";
import {
  Breadcrumb,
  Button,
  Icon,
  Inline,
  Panel,
  Stack,
  StateMessage,
  TextArea,
} from "../ui/index.js";
import { CardApproval } from "./ContentEditor.jsx";
import { ActionError } from "./forms.jsx";
import { CardText } from "./Review.jsx";
import SubtopicHeader, { NextUpActions, notifyCountsChanged } from "./SubtopicHeader.jsx";
import "./study.css";

// The subtopic's cards as a part of their own, with a review goal (DECISIONS.md D-051):
// pending ones are approved one at a time (spec 4.3), active ones can be inspected, reported or
// edited (when manual), and new manual cards for this subtopic can be created right here.
export default function Cards({ subtopicId }) {
  const [reading, setReading] = useState(null);
  const [cards, setCards] = useState(null);
  const [error, setError] = useState(null);
  const [version, setVersion] = useState(0);
  const [creating, setCreating] = useState(false);
  const [draft, setDraft] = useState({ front: "", back: "" });

  const fetchCards = useCallback(
    () => api.get(`/api/flashcards/?subtopic=${subtopicId}`),
    [subtopicId],
  );

  const loadAll = useCallback(
    () =>
      Promise.all([
        api.get(`/api/subtopics/${subtopicId}/reading/`),
        fetchCards(),
        api.get("/api/flashcards/?state=suspended"),
      ]).then(
        ([readingData, cardsData, suspended]) => {
          setReading(readingData);
          // A manual card on the concept, reported before D-052, has no other screen to be edited on.
          const conceptCards = suspended.filter(
            (c) => c.origin === "manual" && c.subtopic === null && c.concept === readingData.concept_id,
          );
          setCards([...cardsData, ...conceptCards]);
          setError(null);
        },
        setError,
      ),
    [subtopicId, fetchCards],
  );

  useEffect(() => {
    loadAll();
  }, [loadAll, version]);

  if (error || !reading || !cards) {
    return (
      <Stack gap={6}>
        <Breadcrumb items={[{ label: "Biblioteca", href: "#/biblioteca" }, { label: "Cartões" }]} />
        <h1>Cartões</h1>
        {error ? (
          <StateMessage
            kind="error"
            title="Não foi possível carregar os cartões."
            action={<Button onClick={loadAll}>Tentar novamente</Button>}
          >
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
  // A manual card reported before D-052 has no Markdown to fix it from: editing brings it back.
  const reported = cards.filter((c) => c.state === "suspended" && c.origin === "manual");
  const count = active.length + pending.length;
  const refresh = () => setVersion((v) => v + 1);

  return (
    <div className="study study--cards">
      <SubtopicHeader
        subtopicId={subtopicId}
        current="cartoes"
        data={reading}
        cardsOverride={{ pending: pending.length, active: active.length }}
        provenanceNote="Confira cada cartão antes de aprovar para a revisão."
        actions={
          <Button
            variant="secondary"
            icon={creating ? "close" : "plus"}
            aria-expanded={creating}
            aria-controls={creating ? "novo-cartao-subtema" : undefined}
            onClick={() => setCreating(!creating)}
          >
            {creating ? "Fechar novo cartão" : "Novo cartão"}
          </Button>
        }
      />
      <Panel as="article" raised className="study__column study__sheet" aria-labelledby="meta">
        <section className="study__section cards__goal">
          <h2 id="meta">Objetivo de revisão</h2>
          <p className="t-reading">
            Lembrar sem consultar o essencial de {reading.subtopic}
            {count ? `: ${count === 1 ? "1 fato" : `${count} fatos`}, um por cartão.` : "."} Cada
            cartão volta nas Revisões quando estiver perto de ser esquecido.
          </p>
        </section>

        {creating && (
          <SubtopicManualCardForm
            subtopicId={subtopicId}
            subtopicName={reading.subtopic}
            draft={draft}
            onDraft={setDraft}
            onCreated={refresh}
          />
        )}

        {count + reported.length === 0 ? (
          <StateMessage
            title="Este subtema ainda não tem cartões."
            action={
              <Inline gap={3}>
                <Button variant="secondary" icon="plus" onClick={() => setCreating(true)}>
                  Criar cartão neste subtema
                </Button>
                <Button href={`#/estudo/${subtopicId}`}>Voltar à leitura</Button>
              </Inline>
            }
          >
            Os cartões vêm da seção Flashcards do conteúdo, ou você pode criar cartões manuais
            direto aqui.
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
                  onDecide={refresh}
                />
              </section>
            )}
            {active.length > 0 && (
              <section className="study__section">
                <h2>Na revisão ({active.length})</h2>
                <ol className="cards__list">
                  {active.map((card) => (
                    <CardRow key={card.id} card={card} onChanged={refresh} />
                  ))}
                </ol>
              </section>
            )}
            {reported.length > 0 && (
              <section className="study__section">
                <h2>Fora da revisão ({reported.length})</h2>
                <p className="t-meta">
                  Você reportou estes cartões. Corrija o texto e eles voltam para a revisão.
                </p>
                <ol className="cards__list">
                  {reported.map((card) => (
                    <CardRow key={card.id} card={card} onChanged={refresh} />
                  ))}
                </ol>
              </section>
            )}
          </>
        )}
        <footer className="study__finish">
          <NextUpActions nextUp={reading.next_up} subtopicId={subtopicId} closing={false} />
          <Button variant={reading.next_up ? "secondary" : "primary"} href="#/revisoes" iconEnd="arrow-right">
            Ir para as Revisões
          </Button>
        </footer>
      </Panel>
    </div>
  );
}

function SubtopicManualCardForm({ subtopicId, subtopicName, draft, onDraft, onCreated }) {
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [created, setCreated] = useState(false);

  async function submit(e) {
    e.preventDefault();
    const missing = {
      front: !draft.front.trim() && "Escreva a frente do cartão.",
      back: !draft.back.trim() && "Escreva o verso do cartão.",
    };
    setErrors(missing);
    setCreated(false);
    if (Object.values(missing).some(Boolean)) return;
    setSaving(true);
    try {
      await api.post("/api/flashcards/", {
        subtopic: subtopicId,
        front: draft.front.trim(),
        back: draft.back.trim(),
      });
      onDraft({ front: "", back: "" });
      setCreated(true);
      notifyCountsChanged();
      onCreated();
    } catch (failure) {
      setErrors({ form: `Não foi possível criar o cartão. ${failure.message}` });
    }
    setSaving(false);
  }

  return (
    <section
      id="novo-cartao-subtema"
      className="study__section cards__create"
      aria-labelledby="novo-cartao-titulo"
    >
      <Stack as="form" gap={4} onSubmit={submit} noValidate>
        <Stack gap={1}>
          <h2 id="novo-cartao-titulo">Novo cartão em {subtopicName}</h2>
          <p className="t-meta">
            Cartões manuais entram direto na revisão deste subtema, sem etapa de aprovação.
          </p>
        </Stack>
        <TextArea
          label="Frente (pergunta)"
          required
          rows={3}
          value={draft.front}
          error={errors.front || undefined}
          onChange={(e) => onDraft({ ...draft, front: e.target.value })}
        />
        <TextArea
          label="Verso (resposta)"
          required
          rows={4}
          value={draft.back}
          error={errors.back || undefined}
          onChange={(e) => onDraft({ ...draft, back: e.target.value })}
        />
        <ActionError>{errors.form}</ActionError>
        <Inline justify="between">
          <p className="t-meta cards__status" role="status">
            {created ? "Cartão criado e adicionado à revisão." : ""}
          </p>
          <Button type="submit" icon="check" loading={saving} loadingLabel="Criando…">
            Criar cartão
          </Button>
        </Inline>
      </Stack>
    </section>
  );
}

function CardRow({ card, onChanged }) {
  const [mode, setMode] = useState(null); // "edit" | "report" | null
  const [front, setFront] = useState(card.front);
  const [back, setBack] = useState(card.back);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function saveEdit(e) {
    e.preventDefault();
    if (!front.trim() || !back.trim()) {
      setError("Preencha a frente e o verso do cartão.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.patch(`/api/flashcards/${card.id}/`, {
        front: front.trim(),
        back: back.trim(),
      });
      setMode(null);
      notifyCountsChanged();
      onChanged();
    } catch (failure) {
      setError(`Não foi possível salvar o cartão. ${failure.message}`);
    }
    setBusy(false);
  }

  async function submitReport(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/flashcards/${card.id}/report/`, { note: note.trim() });
      notifyCountsChanged();
      onChanged();
    } catch (failure) {
      setError(`Não foi possível reportar o cartão. ${failure.message}`);
    }
    setBusy(false);
  }

  return (
    <li>
      <details>
        <summary>
          <span className="t-meta">{card.label || (card.subtopic ? "Manual" : "Manual · conceito")}</span>
          <div className="cards__front">
            <CardText card={card} side="front" />
          </div>
          <Icon name="chevron-down" size={22} className="study__chevron" />
        </summary>
        <div className="cards__detail">
          <div className="cards__back">
            <CardText card={card} side="back" />
          </div>
          {mode === "edit" ? (
            <Stack as="form" gap={3} onSubmit={saveEdit} className="cards__inline-form">
              <TextArea
                label="Frente"
                rows={2}
                value={front}
                onChange={(e) => setFront(e.target.value)}
              />
              <TextArea
                label="Verso"
                rows={3}
                value={back}
                onChange={(e) => setBack(e.target.value)}
              />
              <ActionError>{error}</ActionError>
              <Inline gap={3}>
                <Button type="submit" variant="secondary" loading={busy} loadingLabel="Salvando…">
                  Salvar alterações
                </Button>
                <Button
                  variant="tertiary"
                  onClick={() => {
                    setFront(card.front);
                    setBack(card.back);
                    setError(null);
                    setMode(null);
                  }}
                >
                  Cancelar
                </Button>
              </Inline>
            </Stack>
          ) : mode === "report" ? (
            <Stack as="form" gap={3} onSubmit={submitReport} className="cards__inline-form">
              <TextArea
                label="O que está errado?"
                help="Opcional. O cartão sai da sua revisão até o texto dele mudar."
                rows={2}
                maxLength={1000}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <ActionError>{error}</ActionError>
              <Inline gap={3}>
                <Button type="submit" variant="secondary" loading={busy} loadingLabel="Tirando…">
                  Tirar da revisão
                </Button>
                <Button
                  variant="tertiary"
                  onClick={() => {
                    setError(null);
                    setMode(null);
                  }}
                >
                  Cancelar
                </Button>
              </Inline>
            </Stack>
          ) : (
            <Inline gap={3} className="cards__row-actions">
              {card.origin === "manual" && (
                <Button variant="tertiary" icon="pencil" onClick={() => setMode("edit")}>
                  Editar cartão
                </Button>
              )}
              {card.state === "active" && card.origin !== "manual" && (
                <Button variant="tertiary" icon="alert-circle" onClick={() => setMode("report")}>
                  Reportar erro
                </Button>
              )}
            </Inline>
          )}
        </div>
      </details>
    </li>
  );
}
