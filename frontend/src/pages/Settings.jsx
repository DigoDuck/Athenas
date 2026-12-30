import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { Button, Icon, Inline, NumberField, Panel, StateMessage } from "../ui/index.js";
import PlanGroup from "./PlanGroup.jsx";
import SettingsDay from "./SettingsDay.jsx";
import WeekGroup from "./WeekGroup.jsx";
import "./settings.css";

// Configurações (spec 3.2, DECISIONS.md D-037, D-089). The API checks the bounds and names the field.
// The pomodoro's times are chosen in its own widget.

const GROUPS = [
  {
    legend: "Revisões",
    fields: [
      {
        name: "review_cap",
        label: "Revisões por dia",
        help: "Conta cada cartão uma vez por dia, com os novos incluídos. De 1 a 200.",
        min: 1,
        max: 200,
        jump: 5,
      },
      {
        name: "new_card_cap",
        label: "Cartões novos por dia",
        help: "Entram nas vagas que as revisões do dia deixam livres. Com 0, nenhum cartão novo entra.",
        min: 0,
        max: 200,
      },
      {
        name: "desired_retention",
        label: "Retenção desejada",
        unit: "%",
        help:
          "A chance de lembrar que o agendamento busca: mais alta traz revisões mais próximas. " +
          "Vale a partir da próxima avaliação de cada cartão. De 70% a 97%.",
        min: 70,
        max: 97,
      },
    ],
  },
];

const toForm = (data) => ({
  ...Object.fromEntries(Object.entries(data).map(([key, value]) => [key, String(value ?? "")])),
  desired_retention: String(Math.round(data.desired_retention * 100)),
});

// Whole percentages only, so the value stored is the one the field shows after the save. An
// empty or unreadable field goes as "", so the API answers with its own message.
const toApi = (form) => ({
  ...form,
  // Left out: the widget may have saved newer ones while this screen was open.
  pomodoro_focus_minutes: undefined,
  pomodoro_break_minutes: undefined,
  desired_retention: form.desired_retention === "" ? "" : Math.round(Number(form.desired_retention)) / 100,
  // Empty is no hour and no goal. The server dates the answer to the weekly invitation by itself.
  plan_time: form.plan_time || null,
  weekly_goal_days: form.weekly_goal_days || null,
  plan_answered_at: undefined,
});

// The theme lives in this browser, not in the API: index.html reads it before the first paint,
// even on screens that load before any account exists (D-058).
const THEME_KEY = "athenas-theme";
const THEMES = [
  { id: "light", label: "Claro", name: "Mármore" },
  { id: "dark", label: "Escuro", name: "Grafite e Lavanda" },
];

function saveTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    // Private mode or storage off: the theme still changes for this visit.
  }
}

export default function Settings() {
  const [theme, setTheme] = useState(() => (document.documentElement.dataset.theme === "dark" ? "dark" : "light"));
  const [form, setForm] = useState(null);
  const [saved, setSaved] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState(null);
  const formRef = useRef(null);
  const focusError = useRef(false);

  // After a refused save, the first field marked wrong takes the focus.
  useEffect(() => {
    if (focusError.current) formRef.current?.querySelector("[aria-invalid]")?.focus();
    focusError.current = false;
  }, [errors]);

  const load = useCallback(
    () =>
      api.get("/api/settings/").then(
        (data) => {
          setForm(toForm(data));
          setSaved(toForm(data));
          setLoadError(null);
        },
        setLoadError,
      ),
    [],
  );

  useEffect(() => {
    load();
  }, [load]);

  function change(name, value) {
    setForm({ ...form, [name]: value });
    setErrors({ ...errors, [name]: undefined });
    setStatus(null);
  }

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setStatus(null);
    try {
      const body = toApi(form);
      // An hour typed by half reads as empty; sent as unreadable, the API asks for the rest.
      if (formRef.current.elements.plan_time?.validity.badInput) body.plan_time = "?";
      const data = toForm(await api.patch("/api/settings/", body));
      // A field changed while the save was on its way keeps what the person typed.
      setForm((now) =>
        Object.fromEntries(
          Object.entries(data).map(([key, value]) => [key, now[key] === form[key] ? value : now[key]]),
        ),
      );
      setSaved(data);
      setErrors({});
      setStatus({ kind: "saved", text: "Configurações salvas." });
    } catch (e) {
      const fields = e.status === 400 && e.data ? e.data : {};
      focusError.current = true;
      setErrors(Object.fromEntries(Object.entries(fields).map(([key, value]) => [key, [value].flat().join(" ")])));
      setStatus({
        kind: "error",
        text: Object.keys(fields).length ? "Nada foi salvo. Confira os campos marcados." : `Nada foi salvo. ${e.message}`,
      });
    }
    setSaving(false);
  }

  // Right after a save, only what was typed while it was on its way differs from the server.
  const unsaved = form && Object.keys(saved).some((key) => form[key] !== saved[key]);

  return (
    <div className="settings">
      <header className="settings__head">
        <h1>Configurações</h1>
      </header>
      <Panel as="div" className="settings__sheet">
        {loadError ? (
          <StateMessage
            kind="error"
            title="Não foi possível carregar as configurações."
            action={<Button onClick={load}>Tentar novamente</Button>}
          >
            {loadError.message}
          </StateMessage>
        ) : !form ? (
          <p className="t-meta">Carregando…</p>
        ) : (
          <form ref={formRef} className="settings__form" noValidate onSubmit={submit}>
            {/* An API from before these groups sends none of their fields. */}
            {"plan_cue" in form && (
              <>
                <PlanGroup form={form} saved={saved} errors={errors} change={change} />
                <WeekGroup form={form} errors={errors} change={change} />
              </>
            )}
            {GROUPS.map((group) => (
              <fieldset key={group.legend} className="settings__group">
                <legend className="t-section-title">{group.legend}</legend>
                {group.fields.map(({ name, ...field }) => (
                  <NumberField
                    key={name}
                    {...field}
                    error={errors[name]}
                    value={form[name]}
                    onChange={(value) => change(name, value)}
                  />
                ))}
              </fieldset>
            ))}
            {"timezone" in form && <SettingsDay form={form} errors={errors} change={change} />}
            <Inline gap={4} className="settings__actions">
              <Button type="submit" loading={saving}>
                Salvar
              </Button>
              {/* Present before any text, so the result is announced when it appears. */}
              <p className="settings__status" role="status" data-kind={status?.kind}>
                {status?.kind === "saved" && unsaved
                  ? "Configurações salvas. O que você mudou depois ainda não foi salvo."
                  : status?.text}
              </p>
            </Inline>
          </form>
        )}
        <fieldset className="settings__group">
          <legend className="t-section-title">Aparência</legend>
          <div className="settings__themes">
            {THEMES.map(({ id, label, name }) => (
              <label key={id} className="settings__theme">
                <input
                  type="radio"
                  name="theme"
                  className="visually-hidden"
                  checked={theme === id}
                  onChange={() => {
                    saveTheme(id);
                    setTheme(id);
                  }}
                />
                <ThemePreview theme={id} />
                <span className="settings__theme-name">
                  <Icon name={theme === id ? "check-circle" : "circle"} />
                  <span>
                    {label} <span className="t-meta">{name}</span>
                  </span>
                </span>
              </label>
            ))}
          </div>
          <p className="t-meta">Muda na hora e vale para este navegador.</p>
        </fieldset>
        {form && (
          <section className="settings__group" aria-labelledby="settings-data">
            <h2 id="settings-data" className="t-section-title">
              Seus dados
            </h2>
            <p>
              Um arquivo JSON com tudo o que é seu no Athenas: áreas, conteúdos, respostas, cartões e
              revisões. A senha não vai junto.
            </p>
            <div>
              <Button variant="secondary" href="/api/my-data/" download>
                Baixar meus dados
              </Button>
            </div>
          </section>
        )}
      </Panel>
    </div>
  );
}

// A page in miniature, in the colors of the theme it offers.
function ThemePreview({ theme }) {
  return (
    <span className="theme-preview" data-theme={theme} aria-hidden="true">
      <span className="theme-preview__nav">
        <span />
        <span />
        <span />
      </span>
      <span className="theme-preview__page">
        <span className="theme-preview__title">Aa</span>
        <span className="theme-preview__line" />
        <span className="theme-preview__line" />
        <span className="theme-preview__action" />
      </span>
    </span>
  );
}
