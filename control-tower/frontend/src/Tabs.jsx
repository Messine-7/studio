// Onglets d'une page, au même niveau : on passe de l'un à l'autre d'un glissement du doigt
// (défilement horizontal natif, aimanté) ou en touchant l'onglet. Le défilement natif suit le
// doigt et garde l'inertie d'iOS, sans bibliothèque de gestes.
import { useEffect, useLayoutEffect, useRef, useState } from "react";

const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)");

export default function SwipeTabs({ tabs, active, onChange, label }) {
  const track = useRef(null);
  const bar = useRef(null);
  const panes = useRef([]);
  const index = Math.max(0, tabs.findIndex((t) => t.key === active));
  const [height, setHeight] = useState(null);
  const settling = useRef(-1); // onglet visé par un toucher : on ignore le défilement jusqu'à lui
  const current = useRef(index);
  current.current = index;

  // Position initiale, et après un changement de largeur (rotation de l'iPhone).
  useLayoutEffect(() => {
    const el = track.current;
    const place = () => { el.scrollLeft = current.current * el.clientWidth; };
    place();
    const ro = new ResizeObserver(place);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Descendu loin dans un onglet, on revient en haut du suivant.
  function toTop() {
    const box = bar.current.parentElement.getBoundingClientRect();
    if (box.top < 0) window.scrollTo({ top: window.scrollY + box.top, behavior: "auto" });
  }

  // La zone prend la hauteur de l'onglet affiché : pas de vide sous un onglet court.
  useEffect(() => {
    const pane = panes.current[index];
    if (!pane) return;
    const fit = () => setHeight(pane.offsetHeight);
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(pane);
    return () => ro.disconnect();
  }, [index, tabs.length]);

  // L'onglet actif reste visible dans la barre, qui défile elle aussi sur un écran étroit.
  useEffect(() => {
    const tab = bar.current?.children[index];
    tab?.scrollIntoView({ block: "nearest", inline: "nearest", behavior: REDUCED.matches ? "auto" : "smooth" });
  }, [index]);

  function go(i, focus = false) {
    const el = track.current;
    const next = (i + tabs.length) % tabs.length;
    settling.current = Math.abs(el.scrollLeft - next * el.clientWidth) < 2 ? -1 : next;
    el.scrollTo({ left: next * el.clientWidth, behavior: REDUCED.matches ? "auto" : "smooth" });
    onChange(tabs[next].key);
    if (focus) bar.current?.children[next]?.focus();
    toTop();
  }

  function onScroll() {
    const el = track.current;
    const i = Math.round(el.scrollLeft / el.clientWidth);
    const exact = Math.abs(el.scrollLeft - i * el.clientWidth) < 2;
    if (settling.current >= 0) {
      if (exact && i === settling.current) settling.current = -1;
      return;
    }
    if (exact && i !== index && tabs[i]) {
      onChange(tabs[i].key);
      toTop();
    }
  }

  return (
    <div className="swipe">
      <div className="tabs" role="tablist" aria-label={label} ref={bar}>
        {tabs.map((t, i) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            id={`tab-${t.key}`}
            aria-selected={i === index}
            aria-controls={`pane-${t.key}`}
            tabIndex={i === index ? 0 : -1}
            onClick={() => go(i)}
            onKeyDown={(e) => {
              if (e.key === "ArrowRight") { e.preventDefault(); go(index + 1, true); }
              if (e.key === "ArrowLeft") { e.preventDefault(); go(index - 1, true); }
            }}
          >
            {t.label}
            {t.badge > 0 ? <span className="tab-badge">{t.badge}</span> : t.count > 0 && <span className="tab-count">{t.count}</span>}
          </button>
        ))}
      </div>
      <div className="panes" ref={track} onScroll={onScroll} style={height ? { height } : undefined}>
        {tabs.map((t, i) => (
          <section
            key={t.key}
            ref={(el) => { panes.current[i] = el; }}
            className="pane"
            role="tabpanel"
            id={`pane-${t.key}`}
            aria-labelledby={`tab-${t.key}`}
            {...(i !== index ? { inert: "", "aria-hidden": true } : {})}
          >
            {t.content}
          </section>
        ))}
      </div>
    </div>
  );
}
