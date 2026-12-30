import { useCallback, useEffect, useState } from "react";

import { Button } from "../ui/index.js";

const FOCUS_KEY = "athenas:modo-foco";
// A radio takes no text, so F still works right after choosing an alternative in Questões.
const TYPING = 'input:not([type="radio"]), textarea, select, [contenteditable]';

function readFocus() {
  try {
    return localStorage.getItem(FOCUS_KEY) === "1";
  } catch {
    return false;
  }
}

function exitFullScreenUnlessFocused() {
  if (document.fullscreenElement && document.documentElement.dataset.focusMode !== "on") {
    document.exitFullscreen().catch(() => {});
  }
}

// Focus mode on the study screens (D-052, D-072): no navigation, no scenery and, where the browser
// allows it, full screen. F toggles it and Escape leaves it, never while typing. A screen with its
// own use for Escape handles the key first, in the capture phase, and prevents its default.
export function useFocusMode() {
  const [focusMode, setFocusMode] = useState(readFocus);

  // Only the button and F call this: the browser grants full screen to a gesture alone.
  const toggleFocusMode = useCallback(() => {
    if (!focusMode) {
      document.documentElement.requestFullscreen?.().then(exitFullScreenUnlessFocused, () => {});
    }
    setFocusMode(!focusMode);
  }, [focusMode]);

  useEffect(() => {
    // The study screens change size with the mode (D-090): the line at the top of the window stays.
    const line =
      window.scrollY > 0 &&
      [...document.querySelectorAll(".ui-shell__content :is(h1, h2, h3, p, li, tr, pre)")].find(
        (node) => node.getBoundingClientRect().top >= 0,
      );
    const before = line && line.getBoundingClientRect().top;
    document.documentElement.dataset.focusMode = focusMode ? "on" : "off";
    if (line) {
      window.scrollBy({ top: line.getBoundingClientRect().top - before, behavior: "instant" });
    }
    exitFullScreenUnlessFocused();
    try {
      localStorage.setItem(FOCUS_KEY, focusMode ? "1" : "0");
    } catch {
      // Kept in memory only.
    }
  }, [focusMode]);

  // Only on the way out: doing this on every toggle would lay the page out before it is measured.
  useEffect(
    () => () => {
      document.documentElement.dataset.focusMode = "off";
      // After the next screen's effect: another study screen keeps full screen, any other ends it.
      queueMicrotask(exitFullScreenUnlessFocused);
    },
    [],
  );

  // The browser's own Escape leaves full screen without telling the page which key it was.
  useEffect(() => {
    function onFullScreenChange() {
      if (!document.fullscreenElement) setFocusMode(false);
    }
    document.addEventListener("fullscreenchange", onFullScreenChange);
    return () => document.removeEventListener("fullscreenchange", onFullScreenChange);
  }, []);

  useEffect(() => {
    function onKeyDown(e) {
      if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.repeat) return;
      if (e.target.closest?.(TYPING)) return;
      if (e.key.toLowerCase() === "f" || (e.key === "Escape" && focusMode)) {
        e.preventDefault();
        toggleFocusMode();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [focusMode, toggleFocusMode]);

  return [focusMode, toggleFocusMode];
}

export function FocusToggle({ focusMode, onToggle, ref }) {
  return (
    <Button
      ref={ref}
      variant="secondary"
      icon={focusMode ? "minimize" : "maximize"}
      aria-pressed={focusMode}
      // After a pointer click the focus leaves the button, so Space and Enter go back to the screen
      // (Revisões shows the answer with them). A keyboard activation has detail 0 and keeps its focus.
      onClick={(e) => {
        if (e.detail > 0) e.currentTarget.blur();
        onToggle();
      }}
    >
      {focusMode ? "Sair do foco" : "Modo foco"} <kbd>F</kbd>
    </Button>
  );
}
