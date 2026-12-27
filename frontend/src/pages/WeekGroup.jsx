import { Select } from "../ui/index.js";
import "./planWeek.css";

const DAYS = [1, 2, 3, 4, 5, 6, 7];

function slack(goal) {
  if (!goal) return "Opcional. Escolha de 1 a 7 dias, e os outros são folga.";
  if (goal === 7) return "7 dias de estudo, sem folga. Com menos dias, os outros são folga.";
  return `${goal} ${goal === 1 ? "dia" : "dias"} de estudo e ${7 - goal} de folga, em qualquer ordem.`;
}

// "Sua semana" (DECISIONS.md D-085).
export default function WeekGroup({ form, errors, change }) {
  return (
    <fieldset className="settings__group week-group">
      <legend className="t-section-title">Sua semana</legend>
      <Select
        label="Dias de estudo por semana"
        help={slack(Number(form.weekly_goal_days))}
        error={errors.weekly_goal_days}
        placeholder="Sem meta"
        options={DAYS.map((n) => ({ value: String(n), label: n === 1 ? "1 dia" : `${n} dias` }))}
        value={form.weekly_goal_days ?? ""}
        onChange={(e) => change("weekly_goal_days", e.target.value)}
      />
    </fieldset>
  );
}
