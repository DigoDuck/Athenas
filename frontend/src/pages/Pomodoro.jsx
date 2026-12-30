import { useEffect, useRef, useState } from "react";

import { api } from "../api.js";
import { Button, Icon, NumberField } from "../ui/index.js";
import "./pomodoro.css";

// Pomodoro (spec 4.9, DECISIONS.md D-037, D-089). An end time in localStorage, not a countdown, so
// the timer survives a reload and stays right in a throttled background tab.

const KEY = "athenas.pomodoro";
const VIEW_KEY = "athenas.pomodoro.view";
const OPEN_EVENT = "athenas:pomodoro-open";
const BUTTON_ID = "pomodoro-abrir";
const MINUTE = 60_000;
const DEFAULTS = { focus: "25", rest: "5" };
const PRESETS = [
  { label: "Curto", focus: "15", rest: "3" },
  { label: "Clássico", focus: "25", rest: "5" },
  { label: "Longo", focus: "50", rest: "10" },
];

function readTimer() {
  try {
    const timer = JSON.parse(localStorage.getItem(KEY));
    return Number.isFinite(timer?.endsAt) ? timer : null;
  } catch {
    return null;
  }
}

function writeTimer(timer) {
  try {
    if (timer) localStorage.setItem(KEY, JSON.stringify(timer));
    else localStorage.removeItem(KEY);
  } catch {
    // Without storage the timer still runs; it only stops surviving a reload.
  }
}

// "numbers" is the clock, "ring" the small circle. Kept per browser, like the timer. On a phone the
// numbers would cover the text, so the circle comes first there.
function readView() {
  const first = window.matchMedia("(max-width: 767px)").matches ? "ring" : "numbers";
  try {
    return localStorage.getItem(VIEW_KEY) ?? first;
  } catch {
    return first;
  }
}

// The break counts from the focus's end, not from when a tick noticed it.
function settle(timer, now) {
  if (!timer || now < timer.endsAt) return timer;
  if (timer.phase === "focus") {
    const endsAt = timer.endsAt + timer.breakMinutes * MINUTE;
    if (now < endsAt) return { phase: "break", endsAt, minutes: timer.breakMinutes };
  }
  return null;
}

function clock(ms) {
  const seconds = Math.max(Math.ceil(ms / 1000), 0);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function focusTimer(focus, rest) {
  return { phase: "focus", endsAt: Date.now() + focus * MINUTE, minutes: focus, breakMinutes: rest };
}

// Starts a focus round with the last times chosen (Home's "Iniciar com foco") and tells the widget.
// A focus already running keeps its time: going on with the study is not a new round.
export async function startFocusSession() {
  const running = settle(readTimer(), Date.now());
  if (running?.phase === "focus") return running;
  const settings = await api.get("/api/settings/");
  const next = focusTimer(settings.pomodoro_focus_minutes, settings.pomodoro_break_minutes);
  writeTimer(next);
  window.dispatchEvent(new CustomEvent("athenas:pomodoro-changed"));
  return next;
}

// Opens the widget from the navigation; the widget itself lives in the corner of the page.
export function PomodoroButton() {
  return (
    <button
      type="button"
      id={BUTTON_ID}
      className="ui-nav__item ui-nav__item--tool"
      onClick={() => window.dispatchEvent(new Event(OPEN_EVENT))}
    >
      <Icon name="clock" size={28} />
      <span className="ui-nav__label">Pomodoro</span>
    </button>
  );
}

export default function Pomodoro() {
  // A phase that ended while the app was closed settles silently: the notice is for the moment.
  const [timer, setTimer] = useState(() => settle(readTimer(), Date.now()));
  const [now, setNow] = useState(Date.now);
  const [notice, setNotice] = useState(null);
  const [choosing, setChoosing] = useState(false);
  const [view, setView] = useState(readView);
  const root = useRef(null);
  const moveFocus = useRef(false);

  const current = useRef(timer);
  useEffect(() => {
    current.current = timer;
  }, [timer]);

  // Each action here replaces the element that had the focus, so it goes to what took its place,
  // or back to the navigation when the widget closed.
  useEffect(() => {
    if (!moveFocus.current) return;
    moveFocus.current = false;
    const button = document.getElementById(BUTTON_ID);
    // On a narrow window the navigation is closed by now, so its own button takes the focus.
    const back = button?.offsetParent ? button : document.querySelector(".ui-shell__menu-button");
    (root.current.querySelector("[data-takes-focus]") ?? back)?.focus();
  });

  // Only a change made here is written: echoing one adopted from another tab could undo a
  // newer one made there.
  function change(next) {
    writeTimer(next);
    setTimer(next);
  }

  function show(next) {
    moveFocus.current = true;
    setView(next);
    try {
      localStorage.setItem(VIEW_KEY, next);
    } catch {
      // Without storage the choice lasts until the page is left.
    }
  }

  useEffect(() => {
    function syncFromStorage() {
      const at = Date.now();
      const stored = settle(readTimer(), at);
      const own = settle(current.current, at);
      if (stored?.phase === own?.phase && stored?.endsAt === own?.endsAt) return;
      setNow(at);
      setNotice(null);
      setChoosing(false);
      setTimer(stored);
    }
    function onStorage(e) {
      if (e.key === KEY) syncFromStorage();
    }
    function onOpen() {
      moveFocus.current = true;
      setNotice(null);
      if (current.current) show("numbers");
      else setChoosing(true);
    }
    window.addEventListener("storage", onStorage);
    window.addEventListener("athenas:pomodoro-changed", syncFromStorage);
    window.addEventListener(OPEN_EVENT, onOpen);
    return () => {
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("athenas:pomodoro-changed", syncFromStorage);
      window.removeEventListener(OPEN_EVENT, onOpen);
    };
  }, []);

  useEffect(() => {
    if (!timer) return;
    const id = setInterval(() => {
      const at = Date.now();
      setNow(at);
      const next = settle(timer, at);
      if (next === timer) return;
      change(next);
      // Without a next phase the break is over, even when a sleep skipped it whole.
      setNotice(
        next
          ? { text: `Fim do foco. Pausa de ${timer.breakMinutes} min.` }
          : { text: "Fim da pausa.", again: true },
      );
    }, 1000);
    return () => clearInterval(id);
  }, [timer]);

  // The clock never waits for the server: the times are kept for the next round on the side.
  function start({ focus, rest }, isNew) {
    moveFocus.current = true;
    setNow(Date.now());
    setNotice(null);
    setChoosing(false);
    change(focusTimer(Number(focus), Number(rest)));
    if (!isNew) return;
    api
      .patch("/api/settings/", { pomodoro_focus_minutes: focus, pomodoro_break_minutes: rest })
      .catch(() =>
        setNotice({ text: "O foco começou, mas estes tempos não ficaram guardados para a próxima vez." }),
      );
  }

  function close() {
    moveFocus.current = true;
    setChoosing(false);
  }

  function again() {
    moveFocus.current = true;
    startFocusSession().catch(() => {
      moveFocus.current = true;
      setNotice(null);
      setChoosing(true);
    });
  }

  function stop() {
    moveFocus.current = true;
    setNotice(null);
    change(null);
  }

  return (
    <div className="pomodoro" ref={root} data-print="hide">
      {/* The live region stays in the page, so a notice placed in it is announced. */}
      <div role="status">
        {notice && (
          <div className="pomodoro__notice">
            <Icon name="clock" />
            <p>{notice.text}</p>
            {notice.again && (
              <Button variant="tertiary" onClick={again}>
                Novo foco
              </Button>
            )}
            <button
              type="button"
              className="pomodoro__icon-button"
              aria-label="Fechar aviso do pomodoro"
              onClick={() => setNotice(null)}
            >
              <Icon name="close" />
            </button>
          </div>
        )}
      </div>
      {timer ? (
        <Running timer={timer} now={now} view={view} onShow={show} onStop={stop} />
      ) : (
        choosing && <Setup onStart={start} onClose={close} />
      )}
    </div>
  );
}

function Running({ timer, now, view, onShow, onStop }) {
  const left = Math.max(timer.endsAt - now, 0);
  const focus = timer.phase === "focus";
  const phase = focus ? "Foco" : "Pausa";
  if (view === "ring") {
    // A timer started before the widget existed does not say how long it was.
    const total = (timer.minutes ?? Number(focus ? DEFAULTS.focus : DEFAULTS.rest)) * MINUTE;
    const minutes = Math.ceil(left / MINUTE);
    const label = `${phase}: ${minutes === 1 ? "falta 1 minuto" : `faltam ${minutes} minutos`}. Mostrar os números`;
    return (
      <button
        type="button"
        className="pomodoro__ring"
        aria-label={label}
        title={label}
        data-takes-focus
        onClick={() => onShow("numbers")}
      >
        <Ring elapsed={Math.min(Math.max(1 - left / total, 0), 1)} />
        {!focus && <Icon name="cup" />}
      </button>
    );
  }
  const end = new Date(timer.endsAt).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return (
    <section className="pomodoro__card" data-view="numbers" aria-label="Pomodoro">
      <div className="pomodoro__head">
        <p className="pomodoro__phase">
          <Icon name={focus ? "clock" : "cup"} />
          {phase} até {end}
        </p>
        <button
          type="button"
          className="pomodoro__icon-button"
          aria-label="Mostrar só o círculo"
          title="Mostrar só o círculo"
          data-takes-focus
          onClick={() => onShow("ring")}
        >
          <Icon name="minimize" />
        </button>
      </div>
      <div className="pomodoro__row">
        {/* Read on demand, not announced every second. */}
        <p className="pomodoro__time">{clock(left)}</p>
        <Button variant="tertiary" onClick={onStop}>
          Parar
        </Button>
      </div>
    </section>
  );
}

// Empties clockwise. Green, blue, yellow, orange and red take a fifth of the time each; how much of
// the circle is left says the same without color.
function Ring({ elapsed }) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true">
      <circle className="pomodoro__ring-track" cx="32" cy="32" r="22" />
      <circle
        className="pomodoro__ring-left"
        cx="32"
        cy="32"
        r="22"
        pathLength="1"
        strokeDasharray="1 1"
        strokeDashoffset={-elapsed}
        style={{ stroke: `var(--color-timer-${Math.min(Math.floor(elapsed * 5), 4) + 1})` }}
      />
    </svg>
  );
}

const LIMITS = { focus: 180, rest: 60 };

function Setup({ onStart, onClose }) {
  const [saved, setSaved] = useState(null);
  const [times, setTimes] = useState(null);
  const [errors, setErrors] = useState({});

  // The last times chosen, on any device. Without an answer the classic ones still start.
  useEffect(() => {
    let mounted = true;
    api.get("/api/settings/").then(
      (data) => {
        if (!mounted) return;
        const last = {
          focus: String(data.pomodoro_focus_minutes),
          rest: String(data.pomodoro_break_minutes),
        };
        setSaved(last);
        setTimes(last);
      },
      () => mounted && setTimes(DEFAULTS),
    );
    return () => {
      mounted = false;
    };
  }, []);

  function choose(next) {
    setTimes({ ...times, ...next });
    setErrors({});
  }

  function submit(event) {
    event.preventDefault();
    const wrong = Object.fromEntries(
      Object.entries(LIMITS)
        .filter(([name, max]) => !/^\d+$/.test(times[name]) || Number(times[name]) < 1 || Number(times[name]) > max)
        .map(([name, max]) => [name, `Use de 1 a ${max}.`]),
    );
    setErrors(wrong);
    if (Object.keys(wrong).length) event.currentTarget.elements[`${Object.keys(wrong)[0]}-minutes`].focus();
    else onStart(times, times.focus !== saved?.focus || times.rest !== saved?.rest);
  }

  const field = (name, label) => (
    <NumberField
      name={`${name}-minutes`} // a field named "focus" would hide the form's own focus()
      label={label}
      unit="min"
      min={1}
      max={LIMITS[name]}
      jump={5}
      disabled={!times}
      error={errors[name]}
      value={times?.[name] ?? ""}
      onChange={(value) => choose({ [name]: value })}
    />
  );

  return (
    <form
      className="pomodoro__card pomodoro__card--setup"
      aria-labelledby="pomodoro-titulo"
      tabIndex={-1}
      data-takes-focus
      noValidate
      onSubmit={submit}
      onKeyDown={(e) => {
        if (e.key !== "Escape") return;
        e.preventDefault(); // focus mode must not take the same key
        onClose();
      }}
    >
      <div className="pomodoro__head">
        <h2 id="pomodoro-titulo" className="t-subsection-title">
          Pomodoro
        </h2>
        <button type="button" className="pomodoro__icon-button" aria-label="Fechar pomodoro" onClick={onClose}>
          <Icon name="close" />
        </button>
      </div>
      <div className="pomodoro__presets" role="group" aria-label="Tempos prontos">
        {PRESETS.map(({ label, focus, rest }) => (
          <button
            key={label}
            type="button"
            className="pomodoro__preset"
            aria-pressed={times?.focus === focus && times?.rest === rest}
            disabled={!times}
            onClick={() => choose({ focus, rest })}
          >
            {label}
            <span>
              {focus} + {rest} min
            </span>
          </button>
        ))}
      </div>
      <div className="pomodoro__times">
        {field("focus", "Foco")}
        {field("rest", "Pausa")}
      </div>
      <Button type="submit" disabled={!times}>
        Iniciar foco
      </Button>
    </form>
  );
}
