import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { Button, Icon, Inline, Panel, Stack, StateMessage, TextArea } from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import { heroConfig } from "./sessionStep.js";
import "./closing.css";

// Closing the session (spec 4.5.6, DECISIONS.md D-069): one optional recall, then what comes next
// as text, never as a button that starts more study.

const draftKey = (account) => `athenas:fechar:${account}`;

function readDraft(account) {
  try {
    return localStorage.getItem(draftKey(account)) ?? "";
  } catch {
    return "";
  }
}

function writeDraft(account, text) {
  try {
    if (text) localStorage.setItem(draftKey(account), text);
    else localStorage.removeItem(draftKey(account));
    return true;
  } catch {
    return false;
  }
}

// The server's days are Bahia days (spec 3.3), so "tomorrow" is read there too.
function dayInWords(day) {
  const tomorrow = new Date(Date.now() + 24 * 60 * 60 * 1000);
  if (day === tomorrow.toLocaleDateString("en-CA", { timeZone: "America/Bahia" })) return "amanhã";
  return new Date(`${day}T12:00:00`).toLocaleDateString("pt-BR", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

// With everything done the step would be looking for a new subject, which the closing never offers.
const nextInWords = (next) => (next && next.action !== "all_done" ? heroConfig(next).step : null);

// What the server says returns on that day (D-075).
const RETURNS = { reviews: "suas revisões", questions: "questões para refazer" };

export default function Closing({ account }) {
  const [closing, setClosing] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(() => api.get("/api/session/closing/").then(setClosing, setError), []);

  useEffect(() => {
    load();
  }, [load]);

  const next = closing && nextInWords(closing.next);
  return (
    <Stack gap={5} className="closing">
      <h1>Fechar a sessão</h1>
      {error ? (
        <StateMessage
          kind="error"
          title="Não foi possível abrir o fechamento."
          action={
            <Button
              onClick={() => {
                setError(null);
                load();
              }}
            >
              Tentar novamente
            </Button>
          }
        >
          {error.message}
        </StateMessage>
      ) : !closing ? (
        <p className="t-meta">Carregando…</p>
      ) : (
        <>
          <Recall account={account} recalledToday={closing.recalled_today} />
          <section aria-labelledby="closing-title">
            <Stack gap={3}>
              <h2 id="closing-title">Por hoje está bom.</h2>
              {closing.recovered_today > 0 && (
                <p>
                  {closing.recovered_today === 1
                    ? "Hoje você acertou uma questão que tinha errado em outro dia."
                    : `Hoje você acertou ${closing.recovered_today} questões que tinha errado em outro dia.`}
                </p>
              )}
              {(next || closing.return_day) && (
                <dl className="closing__next">
                  {next && (
                    <div>
                      <dt>Na próxima vez</dt>
                      <dd>{next}</dd>
                    </div>
                  )}
                  {closing.return_day && (
                    <div>
                      <dt>Dia da volta</dt>
                      <dd>
                        {dayInWords(closing.return_day)}, com{" "}
                        {/* A server from before D-075 names no reason: its day was the cards'. */}
                        {(closing.return_with ?? ["reviews"]).map((kind) => RETURNS[kind]).join(" e ")}
                      </dd>
                    </div>
                  )}
                </dl>
              )}
              <Stack gap={1}>
                <p>
                  Antes de estudar um assunto parecido, espere alguns minutos: a pausa pode ajudar a
                  guardar o que você viu.
                </p>
                <p>Quer repetir o que acabou de acertar? Amanhã rende mais.</p>
              </Stack>
            </Stack>
          </section>
        </>
      )}
      <div>
        <Button variant="tertiary" href="#/inicio" className="closing__home">
          Voltar ao Início
        </Button>
      </div>
    </Stack>
  );
}

function Recall({ account, recalledToday }) {
  const [text, setText] = useState(() => readDraft(account));
  // Starts at the confirmation when today already has one, unless a draft is waiting.
  const [done, setDone] = useState(recalledToday && !text);
  const [recalled, setRecalled] = useState(recalledToday);
  const [stored, setStored] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const field = useRef(null);
  const confirmation = useRef(null);
  const moved = useRef(false);

  // The control that had the focus leaves with each change, so the focus follows it.
  useEffect(() => {
    if (moved.current) (done ? confirmation : field).current?.focus();
  }, [done]);

  function change(value) {
    setText(value);
    setStored(writeDraft(account, value));
  }

  function show(next) {
    moved.current = true;
    setDone(next);
  }

  async function save() {
    if (saving || !text.trim()) return;
    setSaving(true);
    setError(null);
    const sent = readDraft(account);
    try {
      await api.post("/api/session/recall/", { text });
      // Leaving during a slow save and writing again makes a newer draft, which stays.
      if (readDraft(account) === sent) change("");
      else setText("");
      setRecalled(true);
      show(true);
    } catch (e) {
      setError(`Não foi possível salvar. ${e.message} Seu texto continua aqui.`);
    }
    setSaving(false);
  }

  if (done) {
    return (
      <Panel raised className="closing__recall">
        <Inline gap={3} justify="between">
          <Inline gap={3} className="closing__saved">
            <Icon name="check-circle" size={24} />
            <p ref={confirmation} tabIndex={-1} role="status">
              O que ficou de hoje está guardado.
            </p>
          </Inline>
          <Button variant="tertiary" onClick={() => show(false)}>
            Escrever mais
          </Button>
        </Inline>
      </Panel>
    );
  }
  return (
    <Panel
      as="form"
      raised
      className="closing__recall"
      onSubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      <TextArea
        ref={field}
        label="O que ficou de hoje?"
        help={`${
          recalled
            ? "Você já guardou um texto hoje; este entra como outro."
            : "Um minuto, sem consultar. Escrever é opcional."
        } Atalho: Ctrl+Enter salva.`}
        rows={3}
        value={text}
        readOnly={saving}
        onChange={(e) => change(e.target.value)}
        onKeyDown={(e) => {
          if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
            e.preventDefault();
            save();
          }
        }}
      />
      <ActionError>{error}</ActionError>
      <Inline gap={4}>
        <Button type="submit" variant="secondary" loading={saving} disabled={!text.trim()}>
          Salvar
        </Button>
        <p className="t-meta" role="status">
          {!stored
            ? "Não foi possível guardar o rascunho neste navegador."
            : text && "Rascunho guardado neste navegador."}
        </p>
      </Inline>
    </Panel>
  );
}
