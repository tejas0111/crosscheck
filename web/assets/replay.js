// Backend-free replay of a real recorded run on the landing page.
// Progressive enhancement: the static markup already shows the final state; if the
// JSON cannot be fetched, or JS is off, nothing changes and nothing breaks.

const mini = document.querySelector("[data-replay]");
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });

function field(name) {
  return mini ? mini.querySelector(`[data-field="${name}"]`) : null;
}

function set(name, text) {
  const node = field(name);
  if (node && text !== undefined && text !== null) node.textContent = text;
}

function apply(payload) {
  const events = payload.events || [];
  const find = (type, predicate) =>
    events.find((event) => event.type === type && (!predicate || predicate(event.payload)));

  const claim = find("claim.proposed", (p) => p.attempt === 0);
  const challenge = find("challenge.issued", (p) => p.attempt === 0);
  const disputed = events.find(
    (event) => event.type === "verdict.rendered" && event.payload.kind === "DISPUTED",
  );
  const ruling = find("adjudication.ruled");
  const receipt = payload.receipt;

  if (payload.run) set("question", payload.run.question);
  if (claim) set("analyst", money.format(claim.payload.value));
  if (challenge) {
    const detail = challenge.payload.detail || {};
    set("verifier", money.format(challenge.payload.value));
    if (detail.item_rows !== undefined && detail.naive_join_rows !== undefined) {
      set("fanout", `${detail.item_rows} → ${detail.naive_join_rows} rows`);
    }
  }
  if (disputed) set("delta", money.format(Math.abs(disputed.payload.delta)));
  if (ruling) {
    set(
      "ruling",
      `${ruling.payload.culprit} · ${ruling.payload.actionable ? "actionable" : "not actionable"}`,
    );
  }
  if (receipt) set("final", receipt.answer.display);
}

function steps() {
  return [...mini.querySelectorAll("[data-step]")];
}

function play() {
  if (!mini || mini.dataset.played === "1") return;
  mini.dataset.played = "1";
  const order = [1, 2, 3, 4, 5, 6];
  if (reduced) return;
  mini.classList.add("replaying");
  for (const node of steps()) node.classList.remove("on");

  let index = 0;
  function tick() {
    const step = order[index];
    for (const node of steps()) {
      if (Number(node.dataset.step) === step) node.classList.add("on");
    }
    index += 1;
    if (index < order.length) setTimeout(tick, 620);
    else setTimeout(() => mini.classList.remove("replaying"), 900);
  }
  setTimeout(tick, 260);
}

function watch() {
  if (!mini) return;
  if (!("IntersectionObserver" in window)) {
    play();
    return;
  }
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          play();
          observer.disconnect();
        }
      }
    },
    { threshold: 0.4 },
  );
  observer.observe(mini);
}

if (mini) {
  fetch(mini.dataset.replay)
    .then((response) => (response.ok ? response.json() : Promise.reject(new Error(String(response.status)))))
    .then((payload) => {
      apply(payload);
      watch();
    })
    .catch(() => {
      // Keep the static fallback - the page still tells the story.
    });
}
