// Parti interattive della pagina. Il contenuto è già tutto nell'HTML: qui si mostrano e
// nascondono parti già pronte e si disegna il grafico negli anni. Nessun HTML viene
// costruito da testo (niente innerHTML), così la Content Security Policy può vietarlo.
"use strict";

const tutti = (selettore, radice = document) => [...radice.querySelectorAll(selettore)];

// Pulsanti a scelta singola: segna quello scelto e chiama azione con il suo valore
function sceltaSingola(attributo, azione) {
  const pulsanti = tutti(`button[data-${attributo}]`);
  for (const pulsante of pulsanti) {
    pulsante.addEventListener("click", () => {
      for (const altro of pulsanti) altro.setAttribute("aria-pressed", String(altro === pulsante));
      azione(pulsante.dataset[attributo]);
    });
  }
}

// 1. I cerchi: ogni regola accende un gruppo diverso
const gruppiPerLivello = [["p", "f", "o", ""], ["p", "f", "o"], ["p", "f"], ["p"]];
sceltaSingola("livello", (livello) => {
  for (const cerchio of tutti("#cerchi .d")) {
    const gruppo = ["p", "f", "o"].find((g) => cerchio.classList.contains(g)) ?? "";
    cerchio.classList.toggle("off", !gruppiPerLivello[livello].includes(gruppo));
  }
  for (const testo of tutti(".readout [data-livello]")) testo.hidden = testo.dataset.livello !== livello;
});

// 2. Stesso anno, numeri diversi
sceltaSingola("anno", (anno) => {
  for (const pannello of tutti(".pannello")) pannello.hidden = pannello.dataset.anno !== anno;
  document.getElementById("titolo-confronto").textContent = `${anno}: lo stesso anno, numeri diversi`;
});

// 3. Il grafico negli anni, disegnato con i numeri già calcolati dalla build
const svg = document.getElementById("grafico");
const G = JSON.parse(document.getElementById("grafico-dati").textContent);
const primo = G.anni[0];
const ultimo = G.anni[G.anni.length - 1];
let modo = "n";
let annoScelto = null;
let fotogramma = 0;

function elemento(tag, attributi, testo) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [nome, valore] of Object.entries(attributi)) e.setAttribute(nome, valore);
  if (testo !== undefined) e.textContent = testo;
  return e;
}

const margini = (W) => ({ l: 44, r: W < 520 ? 12 : 170, t: 22, b: 34 });

function disegna() {
  fotogramma = 0;
  const W = svg.clientWidth;
  const H = svg.clientHeight;
  if (!W) return;
  const stretto = W < 520;
  const m = margini(W);
  const { massimo, tacche } = G.scale[modo];
  const x = (anno) => m.l + ((anno - primo) / (ultimo - primo)) * (W - m.l - m.r);
  const y = (v) => H - m.b - (v / massimo) * (H - m.t - m.b);
  const parti = [];
  const etichette = [];
  for (const [valore, etichetta] of tacche) {
    parti.push(elemento("line", { x1: m.l, x2: W - m.r, y1: y(valore), y2: y(valore), stroke: "var(--rule)" }));
    parti.push(elemento("text", { x: m.l - 8, y: y(valore) + 5, "text-anchor": "end" }, etichetta));
  }
  G.anni.forEach((anno, i) => {
    if (!stretto || i % 2 === 0 || anno === ultimo) parti.push(elemento("text", { x: x(anno), y: H - 10, "text-anchor": "middle" }, anno));
  });
  if (annoScelto) parti.push(elemento("line", { x1: x(annoScelto), x2: x(annoScelto), y1: m.t, y2: H - m.b, stroke: "var(--mute)", "stroke-dasharray": "3 3" }));
  G.linee.forEach((linea, i) => {
    const scarto = (i - 1) * (stretto ? 5 : 7);
    const definitivi = linea.punti.filter((p) => !p.provvisorio);
    for (const p of definitivi) {
      const [, basso, alto] = p[modo];
      parti.push(elemento("line", { x1: x(p.anno) + scarto, x2: x(p.anno) + scarto, y1: y(basso), y2: y(alto), stroke: linea.colore, "stroke-width": 2, opacity: 0.35 }));
    }
    parti.push(elemento("polyline", { points: definitivi.map((p) => `${x(p.anno) + scarto},${y(p[modo][0])}`).join(" "), fill: "none", stroke: linea.colore, "stroke-width": 2.5 }));
    for (const p of linea.punti) {
      parti.push(p.provvisorio
        ? elemento("circle", { cx: x(p.anno) + scarto, cy: y(p[modo][0]), r: 5, fill: "var(--bg)", stroke: linea.colore, "stroke-width": 2.5 })
        : elemento("circle", { cx: x(p.anno) + scarto, cy: y(p[modo][0]), r: 4.5, fill: linea.colore }));
    }
    if (!stretto) {
      const ultimoDefinitivo = definitivi[definitivi.length - 1];
      etichette.push({ y: y(ultimoDefinitivo[modo][0]) + 5, colore: linea.colore, testo: linea.etichetta });
    }
  });
  // Le etichette a destra non si sovrappongono: se due linee finiscono vicine, si allargano
  etichette.sort((a, b) => a.y - b.y);
  for (let i = 1; i < etichette.length; i++) etichette[i].y = Math.max(etichette[i].y, etichette[i - 1].y + 18);
  for (const e of etichette) parti.push(elemento("text", { x: x(ultimo) + 16, y: e.y, style: `fill:${e.colore};font-weight:700` }, e.testo));
  // «provvisorio» sta accanto al cerchio vuoto più alto dell'ultimo anno; sui telefoni in alto a destra
  const provvisori = G.linee.flatMap((l) => l.punti.filter((p) => p.provvisorio).map((p) => y(p[modo][0])));
  if (provvisori.length) {
    parti.push(stretto
      ? elemento("text", { x: W - 2, y: m.t - 6, "text-anchor": "end", style: "fill:var(--mute)" }, `${ultimo} provvisorio`)
      : elemento("text", { x: x(ultimo) - 12, y: Math.min(...provvisori) + 5, "text-anchor": "end", style: "fill:var(--mute)" }, "provvisorio"));
  }
  svg.replaceChildren(...parti);
}

const ridisegna = () => { if (!fotogramma) fotogramma = requestAnimationFrame(disegna); };

function leggi(anno) {
  annoScelto = anno;
  document.getElementById("lettura").textContent = G.letture[modo][anno];
  ridisegna();
}

new ResizeObserver(ridisegna).observe(svg);
svg.addEventListener("pointerdown", (e) => {
  const r = svg.getBoundingClientRect();
  const m = margini(r.width);
  const frazione = (e.clientX - r.left - m.l) / (r.width - m.l - m.r);
  leggi(Math.min(ultimo, Math.max(primo, Math.round(primo + frazione * (ultimo - primo)))));
});
svg.addEventListener("keydown", (e) => {
  if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
  e.preventDefault();
  leggi(Math.min(ultimo, Math.max(primo, (annoScelto ?? G.ultimoIstat) + (e.key === "ArrowRight" ? 1 : -1))));
});
sceltaSingola("modo", (scelto) => {
  modo = scelto;
  if (annoScelto) leggi(annoScelto);
  else ridisegna();
});

// 4. Menu: segna la sezione che si sta leggendo
const voci = tutti(".nav a");
const osservatore = new IntersectionObserver((sezioni) => {
  for (const s of sezioni) if (s.isIntersecting) for (const a of voci) a.toggleAttribute("aria-current", a.hash === `#${s.target.id}`);
}, { rootMargin: "-40% 0px -55% 0px" });
for (const a of voci) {
  const sezione = document.querySelector(a.hash);
  if (sezione) osservatore.observe(sezione);
}

// 5. Copia di un file di dati negli appunti
for (const pulsante of tutti("button[data-copia]")) {
  pulsante.addEventListener("click", async () => {
    const esito = document.getElementById("esito-copia");
    try {
      const risposta = await fetch(pulsante.dataset.copia);
      if (!risposta.ok) throw new Error(risposta.statusText);
      await navigator.clipboard.writeText(await risposta.text());
      esito.textContent = "Copiato. Ora incollalo in un foglio di calcolo.";
    } catch {
      esito.textContent = "Il browser non permette di copiare: scarica il file con i link qui sopra.";
    }
  });
}

// 6. In stampa si aprono le tabelle e le note nascoste
addEventListener("beforeprint", () => {
  for (const d of tutti("details:not([open])")) { d.open = true; d.dataset.apertoPerStampa = ""; }
});
addEventListener("afterprint", () => {
  for (const d of tutti("details[data-aperto-per-stampa]")) { d.open = false; delete d.dataset.apertoPerStampa; }
});
