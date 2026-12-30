import { Button, TextField } from "../ui/index.js";
import "./planWeek.css";

const FIELDS = [
  {
    name: "plan_cue",
    label: "Depois de",
    help: "Algo que você já faz, como o café da manhã.",
    maxLength: 120,
  },
  {
    name: "plan_action",
    label: "Abro",
    help: "O que você estuda, como Direito Constitucional.",
    maxLength: 120,
  },
  {
    name: "plan_fallback",
    label: "Se não der (opcional)",
    help: "Um plano B menor, como leio uma página no ônibus.",
    maxLength: 160,
  },
];

// "Seu plano" (DECISIONS.md D-084). `saved` is what the server holds: the reminder is made from it.
export default function PlanGroup({ form, saved, errors, change }) {
  const changed = [...FIELDS.map((field) => field.name), "plan_time"].some(
    (name) => form[name] !== saved[name],
  );
  const hasReminder = saved.plan_cue && saved.plan_action && saved.plan_time;
  return (
    <fieldset className="settings__group">
      <legend className="t-section-title">Seu plano</legend>
      <p className="t-meta">
        Complete a frase, se quiser. É uma pista para começar, e nada confere se ela foi seguida.
      </p>
      {FIELDS.map((field) => (
        <TextField
          key={field.name}
          className="plan-group__text"
          label={field.label}
          help={field.help}
          error={errors[field.name]}
          maxLength={field.maxLength}
          autoCapitalize="none"
          autoComplete="off"
          value={form[field.name] ?? ""}
          onChange={(e) => change(field.name, e.target.value)}
        />
      ))}
      <TextField
        label="Hora do lembrete (opcional)"
        help="Só para o lembrete na sua agenda. O plano vale sem hora."
        error={errors.plan_time}
        type="time"
        name="plan_time"
        value={form.plan_time ?? ""}
        onChange={(e) => change("plan_time", e.target.value)}
      />
      {hasReminder && (
        <div className="plan-group__reminder">
          {changed ? (
            <p className="t-meta">Salve para baixar o lembrete com o plano novo.</p>
          ) : (
            <Button variant="secondary" icon="clock" href="/api/plan/reminder.ics" download>
              Baixar lembrete
            </Button>
          )}
          <p className="t-meta">
            O lembrete fica na sua agenda e toca todo dia. Os dias se mudam lá, e o Athenas não sabe
            se ele tocou.
          </p>
        </div>
      )}
    </fieldset>
  );
}
