import { Icon } from "../ui/index.js";

// The screens under Questões (DECISIONS.md D-055, D-056). They keep "Questões" marked in the navigation
// and borrow the station's part links, so the bank reads as one place.
const PARTS = [
  { key: "questoes", label: "Banco", icon: "list" },
  { key: "simulados", label: "Simulados", icon: "hourglass" },
  { key: "desempenho", label: "Desempenho", icon: "check-circle" },
];

export default function QuestionsNav({ current }) {
  return (
    <nav className="study__parts" aria-label="Partes de Questões">
      {PARTS.map(({ key, label, icon }) => (
        <a
          key={key}
          href={`#/${key}`}
          className="study__part"
          aria-current={key === current ? "page" : undefined}
        >
          <Icon name={icon} size={22} />
          <span>{label}</span>
        </a>
      ))}
    </nav>
  );
}
