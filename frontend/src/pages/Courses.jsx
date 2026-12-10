import { useCallback, useEffect, useState } from "react";

import { api } from "../api.js";
import { Button, GeneratedByBadge, List, ListRow, Panel, Stack, StateMessage, Tag } from "../ui/index.js";
import { ActionError } from "./forms.jsx";
import "./courses.css";

// Cursos (DECISIONS.md D-045, D-048): the catalog of pre-built courses. Starting one copies it
// into this person's own track; the catalog itself is nobody's data. Starting again after a new
// version only adds what the copy lacks.

const checkedOn = (day) => new Date(`${day}T12:00:00`).toLocaleDateString("pt-BR");

export default function Courses() {
  const [courses, setCourses] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);
  const [startError, setStartError] = useState(null);

  const load = useCallback(
    () =>
      api.get("/api/courses/").then(
        (data) => {
          setCourses(data);
          setError(null);
        },
        (e) => setError(e.message),
      ),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  async function start(slug) {
    setBusy(slug);
    setStartError(null);
    try {
      const { track } = await api.post(`/api/courses/${slug}/start/`);
      window.location.hash = `#/roadmap/${track}`;
    } catch (e) {
      setStartError(`Não foi possível começar o curso. ${e.message}`);
      setBusy(null);
    }
  }

  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <h1>Cursos</h1>
        <p className="t-meta courses__intro">
          Cursos prontos, escritos por IA a partir de fontes conferidas. Começar um curso cria a trilha dele
          na sua conta; o que você já tem fica como está. Os cartões do curso entram direto na revisão: se
          um estiver errado, use Reportar erro.
        </p>
      </Stack>
      {error ? (
        <StateMessage
          kind="error"
          title="Não foi possível carregar os cursos."
          action={<Button onClick={load}>Tentar novamente</Button>}
        >
          {error}
        </StateMessage>
      ) : !courses ? (
        <p className="t-meta">Carregando…</p>
      ) : courses.length === 0 ? (
        <StateMessage
          title="Nenhum curso pronto ainda."
          action={
            <Button variant="secondary" href="#/novo-tema">
              Montar um tema
            </Button>
          }
        >
          Os cursos aparecem aqui quando entrarem no catálogo. Enquanto isso, monte um tema com a sua IA.
        </StateMessage>
      ) : (
        <Panel>
          <ActionError>{startError}</ActionError>
          <List label="Cursos">
            {courses.map((course) => (
              <ListRow
                key={course.slug}
                title={course.name}
                meta={`${course.description} Fontes conferidas em ${checkedOn(course.checked_on)}.`}
                badges={
                  <>
                    <Tag>{course.area}</Tag>
                    <Tag>{course.subtopics === 1 ? "1 subtema" : `${course.subtopics} subtemas`}</Tag>
                    <GeneratedByBadge by="claude" />
                  </>
                }
                action={<CourseAction course={course} busy={busy} onStart={start} />}
              />
            ))}
          </List>
        </Panel>
      )}
    </Stack>
  );
}

function CourseAction({ course, busy, onStart }) {
  const started = course.track !== null;
  // Row actions stay secondary: a list of courses has no single way forward. A copy from an
// older version gets "Atualizar", which adds the new parts and never rewrites.
  if (started && course.track_version >= course.version) {
    return (
      <Button variant="secondary" href={`#/roadmap/${course.track}`} iconEnd="arrow-right">
        Abrir
      </Button>
    );
  }
  return (
    <Button
      variant="secondary"
      icon={started ? "refresh" : undefined}
      loading={busy === course.slug}
      loadingLabel={started ? "Atualizando…" : "Começando…"}
      disabled={busy !== null && busy !== course.slug}
      onClick={() => onStart(course.slug)}
    >
      {started ? "Atualizar" : "Começar este curso"}
    </Button>
  );
}
