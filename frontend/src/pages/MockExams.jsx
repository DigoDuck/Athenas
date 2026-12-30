import { useCallback, useEffect, useState } from "react";

import { api } from "../api.js";
import { Button, Inline, List, ListRow, Panel, Select, Stack, StateMessage } from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import QuestionsNav from "./QuestionsNav.jsx";
import "./questions.css";

// Simulados (DECISIONS.md D-056): start one from the whole bank, a caderno or a theme (D-088), go
// back to one in progress, and reopen the ones already handed in.

const SIZES = [10, 20, 30, 50].map((n) => ({ value: String(n), label: `${n} questões` }));
const LIMITS = [
  ["30", "30 minutos"],
  ["60", "1 hora"],
  ["120", "2 horas"],
  ["180", "3 horas"],
  ["240", "4 horas"],
].map(([value, label]) => ({ value, label }));

export const dateTime = (iso) =>
  new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
export const clock = (iso) =>
  new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

export default function MockExams() {
  const [exams, setExams] = useState(null);
  const [collections, setCollections] = useState([]);
  const [tracks, setTracks] = useState([]);
  const [error, setError] = useState(null);

  const load = useCallback(
    () =>
      Promise.all([
        api.get("/api/mock-exams/"),
        api.get("/api/question-collections/"),
        api.get("/api/tracks/"),
      ]).then(
        ([examList, collectionList, trackList]) => {
          setExams(examList);
          setCollections(collectionList);
          setTracks(trackList);
          setError(null);
        },
        (e) => setError(e.message),
      ),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  const open = exams?.filter((exam) => !exam.finished_at) ?? [];
  const done = exams?.filter((exam) => exam.finished_at) ?? [];

  return (
    <Stack gap={6}>
      <Stack gap={4}>
        <h1>Questões</h1>
        <QuestionsNav current="simulados" />
        <p className="t-meta questions__intro">
          Um simulado sorteia questões do banco, de um caderno ou de um tema e só mostra o gabarito
          quando você entrega. As respostas entram no banco e no Desempenho como as outras; as que ficarem em branco
          contam como erradas no resultado.
        </p>
      </Stack>
      {error ? (
        <StateMessage
          kind="error"
          title="Não foi possível carregar os simulados."
          action={<Button onClick={load}>Tentar novamente</Button>}
        >
          {error}
        </StateMessage>
      ) : !exams ? (
        <p className="t-meta">Carregando…</p>
      ) : (
        <>
          {open.length > 0 && (
            <Panel>
              <Stack gap={3}>
                <h2 className="questions__generate-title">Em andamento</h2>
                <List label="Simulados em andamento">
                  {open.map((exam) => (
                    <ListRow
                      key={exam.id}
                      title={exam.source}
                      meta={`${exam.size} questões, começou em ${dateTime(exam.started_at)}${
                        exam.ends_at ? `, termina às ${clock(exam.ends_at)}` : ""
                      }.`}
                      action={
                        <Button variant="secondary" href={`#/simulado/${exam.id}`} iconEnd="arrow-right">
                          Continuar
                        </Button>
                      }
                    />
                  ))}
                </List>
              </Stack>
            </Panel>
          )}
          <NewExam collections={collections} tracks={tracks} />
          {done.length > 0 && (
            <Panel>
              <Stack gap={3}>
                <h2 className="questions__generate-title">Entregues</h2>
                <List label="Simulados entregues">
                  {done.map((exam) => (
                    <ListRow
                      key={exam.id}
                      title={exam.source}
                      href={`#/simulado/${exam.id}`}
                      meta={`Entregue em ${dateTime(exam.finished_at)}: ${exam.correct} de ${exam.counted} certas.`}
                    />
                  ))}
                </List>
              </Stack>
            </Panel>
          )}
        </>
      )}
    </Stack>
  );
}

function NewExam({ collections, tracks }) {
  // One list for the two sources: "c<id>" is a caderno, "t<id>" a theme.
  const sources = [
    ...collections.map((c) => ({ value: `c${c.id}`, label: `Caderno: ${c.name} (${c.size})` })),
    ...tracks.map((t) => ({ value: `t${t.id}`, label: `Tema: ${t.name}` })),
  ];
  const query = new URLSearchParams(window.location.hash.split("?")[1] ?? "");
  const preset = query.has("tema") ? `t${query.get("tema")}` : `c${query.get("caderno")}`;
  // A link from Perfil names how many questions a theme's proof needs (D-088): a number the list
  // lacks, within what the API takes, gets its own option.
  const asked = Number(query.get("questoes"));
  const listed = SIZES.some((option) => option.value === String(asked));
  const sizes =
    !listed && asked >= 5 && asked <= 100
      ? [...SIZES, { value: String(asked), label: `${asked} questões` }].sort((a, b) => a.value - b.value)
      : SIZES;
  const [form, setForm] = useState({
    source: sources.some((s) => s.value === preset) ? preset : "",
    size: sizes.some((option) => option.value === String(asked)) ? String(asked) : "10",
    time_limit: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value });

  async function start(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const exam = await api.post("/api/mock-exams/", {
        collection: form.source.startsWith("c") ? Number(form.source.slice(1)) : null,
        track: form.source.startsWith("t") ? Number(form.source.slice(1)) : null,
        size: Number(form.size),
        time_limit: form.time_limit ? Number(form.time_limit) : null,
      });
      window.location.hash = `#/simulado/${exam.id}`;
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <Panel>
      <form onSubmit={start} noValidate aria-labelledby="novo-simulado">
        <Stack gap={4}>
          <h2 className="questions__generate-title" id="novo-simulado">
            Novo simulado
          </h2>
          <div className="questions__filters">
            <Select
              label="Questões de"
              value={form.source}
              placeholder="Todo o banco"
              options={sources}
              onChange={set("source")}
            />
            <Select label="Quantas" value={form.size} options={sizes} onChange={set("size")} />
            <Select
              label="Tempo"
              value={form.time_limit}
              placeholder="Sem limite"
              options={LIMITS}
              onChange={set("time_limit")}
            />
          </div>
          <p className="t-meta">Se houver menos questões, o simulado usa as que houver.</p>
          <ActionError>{error}</ActionError>
          <Inline>
            <Button type="submit" loading={busy} loadingLabel="Sorteando…" icon="hourglass">
              Começar simulado
            </Button>
          </Inline>
        </Stack>
      </form>
    </Panel>
  );
}
