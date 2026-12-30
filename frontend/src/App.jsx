import { useCallback, useEffect, useState } from "react";

import Cards from "./pages/Cards.jsx";
import Closing from "./pages/Closing.jsx";
import Courses from "./pages/Courses.jsx";
import Home from "./pages/Home.jsx";
import Library from "./pages/Library.jsx";
import Access from "./pages/Access.jsx";
import Login from "./pages/Login.jsx";
import Memory from "./pages/Memory.jsx";
import MockExam from "./pages/MockExam.jsx";
import MockExams from "./pages/MockExams.jsx";
import NewTheme from "./pages/NewTheme.jsx";
import Notebook from "./pages/Notebook.jsx";
import Performance from "./pages/Performance.jsx";
import Pomodoro, { PomodoroButton } from "./pages/Pomodoro.jsx";
import Practice from "./pages/Practice.jsx";
import Questions from "./pages/Questions.jsx";
import Review from "./pages/Review.jsx";
import Roadmap from "./pages/Roadmap.jsx";
import Settings from "./pages/Settings.jsx";
import Study from "./pages/Study.jsx";
import { api } from "./api.js";
import { AppShell, Button, Icon, StateMessage } from "./ui/index.js";

const PAGES = {
  inicio: { label: "Início", icon: "home", Component: Home },
  roadmap: { label: "Roadmap", icon: "roadmap", Component: Roadmap },
  revisoes: { label: "Revisões", icon: "reviews", Component: Review },
  questoes: { label: "Questões", icon: "list", Component: Questions },
  memoria: { label: "Memória", icon: "layers", Component: Memory },
  biblioteca: {
    label: "Biblioteca",
    icon: "library",
    sectionBefore: "Acervo",
    Component: Library,
  },
  cursos: { label: "Cursos", icon: "graduation", Component: Courses },
  "novo-tema": { label: "Novo tema", icon: "plus", Component: NewTheme },
};

// Configurações is a secondary action at the foot of the navigation (design system 4).
const SECONDARY_PAGES = {
  configuracoes: { label: "Configurações", icon: "settings", Component: Settings },
};

const ALL_PAGES = { ...PAGES, ...SECONDARY_PAGES };

const navItems = (pages) =>
  Object.entries(pages).map(([id, { label, icon, sectionBefore }]) => ({
    id,
    label,
    icon,
    sectionBefore,
    href: `#/${id}`,
  }));
const NAV_ITEMS = navItems(PAGES);
const SECONDARY_NAV_ITEMS = navItems(SECONDARY_PAGES);

// The screens that open the day get a panorama each; the rest stay on plain marble.
const SCENES = { inicio: "home", roadmap: "roadmap" };

// "#/estudo/<subtopic id>" is reading, "#/caderno/<subtopic id>" notebook mode and
// "#/pratica/<subtopic id>" practice and "#/cartoes/<subtopic id>" its cards; the nav keeps
// Biblioteca marked. "#/roadmap/<track id>" opens the Roadmap on that track. A query after "?"
// belongs to the page (Questões, Biblioteca, Prática and Novo tema read parameters there).
const SUBTOPIC_PAGES = { estudo: Study, caderno: Notebook, pratica: Practice, cartoes: Cards };
// Screens reached from the part links of Questões; the nav keeps Questões marked (D-055, D-056).
// "#/simulado/<id>" is one simulado.
const QUESTION_PAGES = { simulados: MockExams, simulado: MockExam, desempenho: Performance };

function currentRoute() {
  const [path] = window.location.hash.replace("#/", "").split("?");
  const [key, id] = path.split("/");
  if (Object.hasOwn(SUBTOPIC_PAGES, key) && /^\d+$/.test(id ?? "")) {
    return { page: "biblioteca", Subpage: SUBTOPIC_PAGES[key], subtopic: Number(id), key };
  }
  if (Object.hasOwn(QUESTION_PAGES, key)) {
    const pageId = /^\d+$/.test(id ?? "") ? Number(id) : null;
    // A simulado without its number is the list of them.
    if (key === "simulado" && pageId === null) return { page: "questoes", Component: MockExams, key };
    return { page: "questoes", Component: QUESTION_PAGES[key], key: `${key}/${pageId}`, id: pageId };
  }
  // Closing the session (D-069) is reached from the study screens, never from the navigation.
  if (key === "fechar") return { page: "inicio", Component: Closing, key };
  return {
    page: Object.hasOwn(ALL_PAGES, key) ? key : "inicio",
    id: /^\d+$/.test(id ?? "") ? Number(id) : null,
  };
}

// Who is signed in: undefined while asking, null for nobody, an Error when the API is down.
function useSession() {
  const [user, setUser] = useState(undefined);
  const fetchUser = () =>
    api
      .get("/api/auth/me/")
      .then(setUser)
      .catch((error) => setUser(error.status === 403 ? null : error));
  useEffect(() => {
    fetchUser();
  }, []);
  const ask = () => {
    setUser(undefined);
    fetchUser();
  };
  return { user, setUser, ask };
}

// "#/acesso/<uid>/<token>": a first-access or recovery link (D-057), open with or without a session.
const accessLink = () => window.location.hash.match(/^#\/acesso\/([^/]+)\/([^/?]+)$/);

// Every tab shares one session cookie, so each says when it signed in or out: the others check who
// it is now before the next click writes into someone else's account (DECISIONS.md D-091).
const tabs = new BroadcastChannel("athenas:session");

export default function App() {
  const { user, setUser: setSession, ask } = useSession();
  const setUser = (account) => {
    setSession(account);
    tabs.postMessage("changed");
  };
  // A link pasted into an open tab only changes the hash: render again to catch it.
  const [, setHash] = useState(window.location.hash);
  useEffect(() => {
    const onHashChange = () => setHash(window.location.hash);
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);
  // First, even with a link: /me sets the CSRF cookie that Access sends back, and a second /me at
  // the same time would replace it under the request.
  if (user === undefined) return null;
  const link = accessLink();
  if (link) {
    // Drop the token from the address and the history once it has been used.
    const signedIn = (account) => {
      window.history.replaceState(null, "", "/");
      setUser(account);
    };
    // By token, so another link pasted into the same tab starts from its own check.
    return <Access key={link[2]} uid={link[1]} token={link[2]} onSignedIn={signedIn} />;
  }
  if (user instanceof Error) {
    return (
      <main className="login">
        <StateMessage
          kind="error"
          title="Não foi possível abrir o Athenas."
          action={<Button onClick={ask}>Tentar de novo</Button>}
        >
          {user.message}
        </StateMessage>
      </main>
    );
  }
  if (user === null) return <Login onSignedIn={setUser} />;
  return <SignedIn account={user.username} />;
}

// A full reload drops every screen's state, and the address goes with it: it can hold a search or
// a name, so nothing of one account reaches the next.
function startOver() {
  tabs.postMessage("changed");
  window.history.replaceState(null, "", "/");
  window.location.reload();
}

function SignedIn({ account }) {
  const [route, setRoute] = useState(currentRoute);
  const [reviewsToday, setReviewsToday] = useState(0);
  const [sessionEnded, setSessionEnded] = useState(false);

  useEffect(() => {
    const onSessionEnded = () => setSessionEnded(true);
    window.addEventListener("athenas:session-ended", onSessionEnded);
    return () => window.removeEventListener("athenas:session-ended", onSessionEnded);
  }, []);

  // The requests refused meanwhile go again (api.js). Someone else gets a clean page instead.
  const back = useCallback(
    (user) => {
      if (user.username !== account) startOver();
      else {
        setSessionEnded(false);
        window.dispatchEvent(new Event("athenas:signed-in"));
      }
    },
    [account],
  );
  const onSignedInAgain = (user) => {
    tabs.postMessage("changed");
    back(user);
  };

  // Someone else may have signed in from another tab: this one would write into their account.
  // Also when the same person came back there: this one's sign-in has nothing left to ask.
  useEffect(() => {
    const checkAccount = () =>
      api.get("/api/auth/me/").then(back, (e) => e.status === 403 && setSessionEnded(true));
    const onVisible = () => document.visibilityState === "visible" && checkAccount();
    document.addEventListener("visibilitychange", onVisible);
    tabs.addEventListener("message", checkAccount);
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      tabs.removeEventListener("message", checkAccount);
    };
  }, [back]);

  // The screens listen for their shortcuts on the window, which `inert` does not reach: a key
  // pressed over the sign-in rated the card behind it. Caught first, it only does what the browser
  // does with it (typing, Tab, Enter).
  useEffect(() => {
    if (!sessionEnded) return undefined;
    const stop = (e) => e.stopPropagation();
    window.addEventListener("keydown", stop, { capture: true });
    return () => window.removeEventListener("keydown", stop, { capture: true });
  }, [sessionEnded]);

  useEffect(() => {
    const refreshNav = () =>
      api.get("/api/nav-summary/").then(
        (summary) => setReviewsToday(summary.reviews_today ?? 0),
        () => {},
      );
    const onHashChange = () => {
      setRoute(currentRoute());
      refreshNav();
    };
    refreshNav();
    window.addEventListener("hashchange", onHashChange);
    window.addEventListener("athenas:counts-changed", refreshNav);
    return () => {
      window.removeEventListener("hashchange", onHashChange);
      window.removeEventListener("athenas:counts-changed", refreshNav);
    };
  }, []);

  const Component = route.Component ?? ALL_PAGES[route.page].Component;
  const items = NAV_ITEMS.map((item) =>
    item.id === "revisoes" ? { ...item, badge: reviewsToday > 0 } : item,
  );

  // A screen may still hold writes (Leitura's read marks, D-087): they go before the session ends.
  const signOut = async () => {
    const last = [];
    window.dispatchEvent(new CustomEvent("athenas:signing-out", { detail: last }));
    await Promise.allSettled(last);
    api.post("/api/auth/logout/").finally(startOver);
  };

  const shell = (
    <AppShell
      items={items}
      secondaryItems={SECONDARY_NAV_ITEMS}
      navFooter={<PomodoroButton />}
      navEnd={
        <button type="button" className="ui-nav__item ui-nav__item--tool" onClick={signOut}>
          <Icon name="log-out" size={28} />
          <span className="ui-nav__label">Sair</span>
        </button>
      }
      current={route.page}
      scene={route.Subpage || route.Component ? null : (SCENES[route.page] ?? null)}
    >
      {route.Subpage ? (
        <route.Subpage key={`${route.key}/${route.subtopic}`} subtopicId={route.subtopic} />
      ) : (
        <Component key={route.key ?? route.id} account={account} trackId={route.id} id={route.id} />
      )}
    </AppShell>
  );

  // The screen stays mounted under the sign-in, so what was typed is there when the person is back.
  // Covered and inert, never `hidden`: Leitura measures its sections to tell which ones were read.
  return (
    <>
      {sessionEnded && <Login returning={account} onSignedIn={onSignedInAgain} />}
      <div inert={sessionEnded}>
        {shell}
        <Pomodoro />
      </div>
    </>
  );
}
