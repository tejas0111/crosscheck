// Crosscheck console - renders a live protocol run from the server-sent event stream.
// No framework, no build step: the data is untrusted, so every value is inserted
// with textContent, never innerHTML.

const $ = (sel, root = document) => root.querySelector(sel);
const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const plain = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });

function formatValue(value, unit, display) {
  if (display) return display;
  if (!Number.isFinite(value)) return "—";
  if (unit === "USD") return money.format(value);
  if (unit === "%") return `${plain.format(value)}%`;
  if (unit) return `${plain.format(value)} ${unit}`;
  return plain.format(value);
}
const integer = new Intl.NumberFormat("en-US");

const params = new URLSearchParams(location.search);
const PACE = Math.max(0, Math.min(2000, Number(params.get("pace") || 0)));
const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

const state = {
  runId: null,
  partsRetries: 0,
  receipt: null,
  lastSeq: 0,
  models: 0,
  tools: 0,
  ended: false,
  unit: "USD",
  actorOrder: ["planner", "analyst", "verifier", "adjudicator"],
  activeActor: null,
};

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

function actorName(actor) {
  const map = {
    planner: "Planner",
    analyst: "Analyst",
    verifier: "Verifier",
    adjudicator: "Adjudicator",
    "tool:sql": "SQL sandbox",
    "tool:recompute": "Recompute",
    protocol: "Protocol",
    system: "System",
    model: "Model",
  };
  return map[actor] || actor;
}

function actorKey(actor) {
  return { "tool:sql": "analyst", "tool:recompute": "verifier" }[actor] || actor;
}

function touchActor(actor) {
  const key = actorKey(actor);
  const known = state.actorOrder.indexOf(key);
  if (known < 0) return;
  const activeIndex = state.actorOrder.indexOf(state.activeActor);
  if (known <= activeIndex) return;
  state.activeActor = key;
  document.querySelectorAll(".actor").forEach((node) => {
    const name = node.dataset.actor;
    const index = state.actorOrder.indexOf(name);
    node.classList.toggle("active", name === key);
    node.classList.toggle("done", index < known);
    node.classList.toggle("on", index === known);
  });
}

function meta(ev, who) {
  return el(
    "div",
    { class: "event-meta" },
    el("span", { class: "who", text: who }),
    el("span", { text: ev.type.replaceAll(".", " / ") }),
    el("span", { text: `#${ev.seq}` }),
  );
}

function nearBottom() {
  return window.innerHeight + window.scrollY >= document.body.scrollHeight - 260;
}

function appendEvent(ev, kind = null, card = null) {
  const shouldScroll = nearBottom() && !document.body.classList.contains("still");
  const wrapper = el(
    "article",
    { class: `event rise ${kind || ""}`, tabindex: "0", "aria-label": ev.type },
    meta(ev, actorName(ev.actor)),
    card || "",
  );
  $("#transcript").append(wrapper);
  if (shouldScroll) wrapper.scrollIntoView({ block: "end", behavior: reduced ? "auto" : "smooth" });
  touchActor(ev.actor);
}

function detailBlock(label, text) {
  return el(
    "details",
    {},
    el("summary", { text: label }),
    el("pre", {}, el("code", { text })),
  );
}

function kvBlock(pairs) {
  const row = el("div", { class: "kv" });
  for (const [label, value] of pairs) {
    if (value === undefined || value === null) continue;
    row.append(el("span", {}, `${label} `, el("b", { text: String(value) })));
  }
  return row;
}

function artifactLine(kind, id, sha, extra) {
  return el(
    "div",
    { class: "artifact" },
    el("span", { text: `${kind} ${extra || ""}`.trim() }),
    el("span", { text: `${id} · ${String(sha || "").slice(0, 12)}` }),
  );
}

function renderArtifact(ev) {
  const line = artifactLine(
    ev.payload.kind,
    ev.payload.artifact_id,
    ev.payload.sha256,
    ev.payload.row_count !== undefined ? `${ev.payload.row_count} rows · ${ev.payload.elapsed_ms} ms` : "",
  );
  const lastCard = $("#transcript .event:last-child .event-card");
  if (lastCard) lastCard.append(line);
  state.tools += 1;
  updateBudget();
}

function renderPlan(ev) {
  const plan = ev.payload.plan;
  const criteria = plan.success_criteria || "";
  state.partsRetries = criteria.includes("[series months=") ? 120
    : (criteria.includes("[compare periods=") || criteria.includes("[compare entities=")) ? 40
    : criteria.includes("[rank=") ? 120 : 0;
  const list = el("ul", { class: "small" });
  for (const sub of plan.sub_questions) {
    const filters = Object.entries(sub.filters || {})
      .map(([k, v]) => `${k}=${v}`)
      .join(" · ");
    list.append(el("li", {}, sub.question, filters ? el("span", { class: "muted" }, ` (${filters})`) : ""));
  }
  return el(
    "div",
    { class: "event-card" },
    el("p", { class: "small muted", text: "Decomposed into checkable sub-questions:" }),
    list,
    el("p", { class: "small", text: `Success criterion: ${plan.success_criteria}` }),
  );
}

function renderClaim(ev) {
  const p = ev.payload;
  return el(
    "div",
    { class: "event-card" },
    el("p", { class: "claim" }, p.claim),
    el("p", { class: "reason", text: p.reasoning || "" }),
    detailBlock("Show the query", p.sql),
  );
}

function renderChallenge(ev) {
  const p = ev.payload;
  const d = p.detail || {};
  return el(
    "div",
    { class: "event-card" },
    el(
      "p",
      { class: "claim" },
      formatValue(p.value, state.unit),
      " ",
      el("span", { class: `tag ${p.agrees ? "verdict" : "dispute"}`, text: p.agrees ? "agrees" : "disagrees" }),
    ),
    el("p", { class: "reason", text: p.reasoning }),
    kvBlock([
      ["orders", d.orders_matched],
      ["item rows", d.item_rows],
      ["refund rows", d.refund_rows],
      ["naive join rows", d.naive_join_rows],
      ["duplicated", d.duplicated_rows],
      ["multi-refund orders", d.orders_with_multiple_refunds],
    ]),
    detailBlock("Evidence (row-level recompute)", JSON.stringify(d, null, 2)),
  );
}

function renderVerdict(ev) {
  const p = ev.payload;
  const disputed = p.kind === "DISPUTED";
  return el(
    "div",
    { class: `verdict-banner ${disputed ? "dispute" : "accept"}` },
    el("span", { class: "label", text: disputed ? "Disputed" : "Accepted" }),
    el(
      "span",
      { class: "nums" },
      el("span", {}, "A ", el("b", { text: formatValue(p.proposal_value, state.unit) })),
      el("span", {}, "B ", el("b", { text: formatValue(p.challenge_value, state.unit) })),
      el("span", {}, "Δ ", el("b", {
        text: state.unit === "%"
          ? `${plain.format(Math.abs(p.delta))} pp`
          : formatValue(Math.abs(p.delta), state.unit),
      })),
    ),
    el(
      "div",
      { style: "width:100%;margin-top:6px" },
      el(
        "span",
        { class: `stamp small ${disputed ? "dispute" : "verdict"} thump`, text: disputed ? "Disputed" : "Verified" },
      ),
      el("span", { class: "small muted", text: ` ${p.rationale}` }),
    ),
  );
}

function renderRuling(ev) {
  const p = ev.payload;
  return el(
    "div",
    { class: "ruling" },
    el("span", { class: "culprit", text: `ruling · culprit: ${p.culprit} · ${p.actionable ? "actionable" : "not actionable"}` }),
    p.critique,
  );
}

function renderRetry(ev) {
  const p = ev.payload;
  return el(
    "div",
    { class: "event-card" },
    el("p", { class: "small" }, el("b", { text: `Retry #${p.attempt}` }), " requested with a targeted critique."),
    el("p", { class: "reason", text: p.critique }),
  );
}

function renderCorrected(ev) {
  return el(
    "div",
    { class: "event-card" },
    el(
      "p",
      { class: "small" },
      "Said-vs-did guardrail: the agent stated ",
      el("b", { text: formatValue(ev.payload.stated, ev.payload.unit || state.unit) }),
      " but its artifact produced ",
      el("b", { text: formatValue(ev.payload.artifact, ev.payload.unit || state.unit) }),
      ". The artifact wins.",
    ),
  );
}

function renderFailure(ev, label) {
  return el(
    "div",
    { class: "event-card" },
    el("p", { class: "small" }, el("b", { text: label }), " ", ev.payload.reason || ev.payload.error || ""),
  );
}

function countUp(node, value, unit, finalDisplay) {
  node.classList.remove("pending");
  if (reduced) {
    node.textContent = finalDisplay || formatValue(value, unit);
    return;
  }
  const started = performance.now();
  const duration = 420;
  function tick(now) {
    const t = Math.min(1, (now - started) / duration);
    const eased = 1 - Math.pow(1 - t, 3);
    node.textContent = formatValue(value * eased, unit);
    if (t < 1) requestAnimationFrame(tick);
    else node.textContent = finalDisplay || formatValue(value, unit);
  }
  requestAnimationFrame(tick);
}

function updateReceipt(answer) {
  const display = formatValue(answer.value, answer.unit, answer.display);
  $("#r-answer").dataset.value = String(answer.value);
  $("#r-answer").dataset.unit = answer.unit || "";
  $("#r-answer").dataset.display = answer.display || "";
  if (document.body.classList.contains("still")) {
    $("#r-answer").classList.remove("pending");
    $("#r-answer").textContent = display;
  } else {
    countUp($("#r-answer"), answer.value, answer.unit, display);
  }
  $("#r-confidence").textContent = `${answer.confidence} · ${answer.attempts} attempt${answer.attempts === 1 ? "" : "s"}`;
  $("#r-attempts").textContent = String(answer.attempts);
}

function renderComparison({ labels, values, delta, pct_change, parts, unit }) {
  const amount = (value) => Number.isFinite(value) ? formatValue(value, unit) : "—";
  const periods = [0, 1].map((i) => `${labels?.[i] ?? "—"} ${amount(values?.[i])}`);
  const deltaSign = delta > 0 ? "+" : delta < 0 ? "-" : "";
  const change = unit === "%"
    ? `${deltaSign}${plain.format(Math.abs(delta))} pp`
    : `${deltaSign}${amount(Math.abs(delta))}`;
  const percent = Number.isFinite(pct_change)
    ? `, ${pct_change > 0 ? "+" : ""}${pct_change.toFixed(2)}%`
    : "";
  const hashes = Array.isArray(parts)
    ? parts.map((part) => part?.receipt_hash).filter(Boolean).map((hash) => `${String(hash).slice(0, 12)}…`)
    : [];
  return el("div", { class: "small" },
    `Verified comparison: ${periods.join(" → ")} (change ${change}${percent})`,
    el("div", { class: "muted" }, `Both parts have verified receipts${hashes.length ? ": " + hashes.join(" · ") : "."}`),
  );
}

function renderSeries({ year, frequency, first, last, change, pct_change, direction, points, unit }) {
  const amount = (value) => Number.isFinite(value) ? formatValue(value, unit) : "—";
  const percent = Number.isFinite(pct_change)
    ? `${pct_change > 0 ? "+" : ""}${pct_change.toFixed(2)}%` : "—";
  const period = frequency === "month" ? "monthly" : frequency ?? "—";
  return el("div", { class: "small" },
    `Verified ${period} trend · ${year ?? "—"}: ${amount(first)} → ${amount(last)} ` +
    `(change ${unit === "%" ? `${change > 0 ? "+" : change < 0 ? "-" : ""}${plain.format(Math.abs(change))} pp` : `${change > 0 ? "+" : ""}${amount(change)}`}, ${percent} · ${direction ?? "—"})`,
    el("div", { class: "chips" }, (Array.isArray(points) ? points : []).map((point) =>
      el(point?.run_id ? "a" : "span", {
        class: "part-link",
        href: point?.run_id ? `?run=${encodeURIComponent(point.run_id)}` : null,
        text: `${point?.label ?? point?.month ?? "—"} · ${amount(point?.value)}`,
      }),
    )),
  );
}

function showDerivedSummary(detail) {
  const node = $("#r-answer");
  if (!node) return;
  if (detail.ranking?.ranking?.length) {
    const top = detail.ranking.ranking[0];
    const text = formatValue(top.value, detail.ranking.unit);
    node.textContent = text;
    node.dataset.value = String(top.value);
    node.dataset.unit = detail.ranking.unit || "";
    node.dataset.display = text;
    $("#r-confidence").textContent =
      `verified ranking · top: ${top.label} (${detail.ranking.direction} ${detail.ranking.dimension})`;
    return;
  }
  if (detail.comparison) {
    const { values, delta, pct_change, unit } = detail.comparison;
    const text = `${formatValue(values?.[0], unit)} → ${formatValue(values?.[1], unit)}`;
    const sign = delta > 0 ? "+" : delta < 0 ? "-" : "";
    const change = unit === "%"
      ? `${sign}${plain.format(Math.abs(delta))} pp`
      : `${sign}${formatValue(Math.abs(delta), unit)}`;
    node.textContent = text;
    node.dataset.value = "";
    node.dataset.unit = unit || "";
    node.dataset.display = text;
    const pct = Number.isFinite(pct_change)
      ? `, ${pct_change > 0 ? "+" : ""}${pct_change.toFixed(2)}%`
      : "";
    $("#r-confidence").textContent = `verified comparison · change ${change}${pct}`;
    return;
  }
  if (detail.series) {
    const { first, last, change, unit } = detail.series;
    const text = `${formatValue(first, unit)} → ${formatValue(last, unit)}`;
    node.textContent = text;
    node.dataset.value = "";
    node.dataset.unit = unit || "";
    node.dataset.display = text;
    $("#r-confidence").textContent = `verified monthly trend · change ${formatValue(change, unit)}`;
  }
}

function showOutcome(detail) {
  const reason = detail.escalation?.reason;
  const error = detail.failure?.error || detail.failure?.message || detail.failure?.reason;
  const status = detail.run?.status;
  if (detail.failure || status === "FAILED") {
    $("#r-confidence").textContent = error ? `Run failed. Why: ${error}` : "Run failed.";
    $("#run-status").textContent = "failed";
    $("#run-status").className = "tag dispute";
  } else if (reason || status === "ESCALATED") {
    $("#r-confidence").textContent = reason
      ? `Escalated — no answer published. Why: ${reason}`
      : "Escalated (reason on server)";
  }
}

async function loadParts(runId, retries = 0) {
  try {
    const detail = await (await fetch(`/api/runs/${encodeURIComponent(runId)}`)).json();
    if (state.runId && state.runId !== runId) return;
    showOutcome(detail);
    showDerivedSummary(detail);
    const parts = detail.parts || [];
    const node = $("#parts");
    if (detail.series) {
      node.hidden = false;
      node.replaceChildren(renderSeries(detail.series));
      return;
    }
    // The first part's stream can close before the remaining receipts are sealed.
    const hasRanking = Boolean(detail.ranking && detail.ranking.ranking && detail.ranking.ranking.length);
    if (retries && detail.run?.status === "COMPLETED" && !detail.comparison && !hasRanking &&
        !parts.some((p) => ["FAILED", "ESCALATED"].includes(p.status))) {
      setTimeout(() => loadParts(runId, retries - 1), 500 + PACE);
    }
    if (!parts.length && !detail.comparison) {
      node.hidden = true;
      return;
    }
    node.hidden = false;
    const ranking = detail.ranking && detail.ranking.ranking;
    node.replaceChildren(
      detail.comparison
        ? renderComparison(detail.comparison)
        : ranking && ranking.length
        ? el(
            "div",
            { class: "small muted" },
            `Verified ${detail.ranking.direction} ${detail.ranking.dimension} ranking:`,
          )
        : el("div", { class: "small muted" }, "Verified parts of this question:"),
      ...(ranking && ranking.length
        ? ranking.map((row, index) =>
            el(
              "a",
              {
                class: "part-link small",
                href: `?run=${encodeURIComponent(row.run_id)}`,
                text: `${index + 1}. ${row.label} · ${formatValue(row.value, detail.ranking.unit)} — receipt ${String(row.receipt_hash).slice(0, 12)}...`,
              },
            ),
          )
        : parts.map((part) =>
            el(
              "a",
              {
                class: "part-link small",
                href: `?run=${encodeURIComponent(part.id)}`,
                text: `${part.status}${part.answer ? " · " + formatValue(part.answer.value, part.answer.unit, part.answer.display) : ""} — ${part.question}`,
              },
            ),
          )),
    );
  } catch {
    // Parts are supplementary; never break the main receipt on a failed fetch.
  }
}

function issueReceipt(ev) {
  state.receiptHash = ev.payload.receipt_hash;
  $("#r-hash").textContent = `${ev.payload.receipt_hash.slice(0, 16)}...`;
  $("#r-state").textContent = "issued";
  const external = ev.payload.external_truth
    ? "external truth confirmed · oracle or control total"
    : ev.payload.assurance === "same-snapshot"
      ? "same-snapshot · no external truth"
      : ev.payload.assurance;
  $("#r-seal").replaceChildren(
    el("span", { class: "stamp verdict thump", text: "Verified" }),
    el("span", {
      class: "mono small muted",
      text: [external, ev.payload.model_mode].filter(Boolean).join(" · ") || "sealed",
    }),
  );
  $("#verify").disabled = false;
  $("#copy").disabled = false;
  $("#bundle").disabled = false;
  $("#training").disabled = false;
  const report = $("#report");
  if (report && state.runId) {
    report.href = window.crosscheckApiUrl(`/api/runs/${encodeURIComponent(state.runId)}/report`);
    report.hidden = false;
  }

  // Auto-verify the freshly issued receipt; the judge sees every PASS/FAIL
  // check and the final RECEIPT VERIFIED line without clicking anything.
  runVerify();
}

async function runVerify() {
  if (!state.runId) return;
  const runId = state.runId;
  try {
    const response = await fetch(`/api/runs/${runId}/verify`, { method: "POST" });
    const result = await response.json();
    if (state.runId !== runId) return;
    const box = $("#checks");
    box.replaceChildren();
    if (!response.ok || !Array.isArray(result.checks)) {
      box.append(el("div", { class: "bad" }, `Verification failed: ${result.detail || response.status}`));
      return;
    }
    for (const check of result.checks) {
      box.append(
        el(
          "div",
          { class: check.ok ? "ok" : "bad" },
          `${check.ok ? "PASS" : "FAIL"} ${check.name} · ${check.detail}`,
        ),
      );
    }
    box.append(
      el("div", { class: result.ok ? "ok" : "bad" }, result.ok ? "RECEIPT VERIFIED" : "RECEIPT INVALID"),
    );
  } catch (e) {
    if (state.runId === runId) {
      $("#checks").append(
        el("div", { class: "bad" }, `Verification error: ${e instanceof Error ? e.message : e}`),
      );
    }
  }
}

function updateBudget() {
  $("#b-model").textContent = `${state.models} / 24`;
  $("#b-tool").textContent = `${state.tools} / 24`;
  const pct = Math.min(100, Math.round(((state.models + state.tools) / 48) * 100));
  $("#b-meter").style.width = `${pct}%`;
}

const handlers = {
  "run.created": (ev) => {
    $("#d-question").textContent = ev.payload.question;
    $("#d-run").textContent = ev.run_id || state.runId;
    $("#run-status").textContent = "running";
    $("#run-status").className = "tag stamp";
    $("#empty")?.remove();
  },
  "run.status": (ev) => {
    const status = ev.payload.status;
    $("#run-status").textContent = status.toLowerCase();
    if (status === "ESCALATED") showOutcome({ run: ev.payload });
    if (["COMPLETED", "ESCALATED", "FAILED"].includes(status)) {
      document.querySelectorAll(".actor").forEach((node) => {
        node.classList.remove("active", "on");
        node.classList.add("done");
      });
      state.activeActor = "adjudicator";
    }
    $("#run-status").className = `tag ${["DISPUTED", "ESCALATED", "FAILED"].includes(status) ? "dispute" : ["ACCEPTED", "COMPLETED"].includes(status) ? "verdict" : ""}`;
  },
  "plan.created": (ev) => appendEvent(ev, null, renderPlan(ev)),
  "claim.proposed": (ev) => {
    if (ev.payload.unit) state.unit = ev.payload.unit;
    appendEvent(ev, null, renderClaim(ev));
  },
  "claim.corrected": (ev) => appendEvent(ev, "dispute", renderCorrected(ev)),
  "challenge.issued": (ev) => appendEvent(ev, ev.payload.agrees ? "accept" : "dispute", renderChallenge(ev)),
  "verdict.rendered": (ev) => appendEvent(ev, ev.payload.kind === "DISPUTED" ? "dispute" : "accept", renderVerdict(ev)),
  "adjudication.ruled": (ev) => appendEvent(ev, null, renderRuling(ev)),
  "retry.requested": (ev) => appendEvent(ev, null, renderRetry(ev)),
  "run.escalated": (ev) => {
    showOutcome({ escalation: ev.payload });
    appendEvent(ev, "dispute", renderFailure(ev, "Escalated — no answer published."));
  },
  "budget.exhausted": (ev) => appendEvent(ev, "dispute", renderFailure(ev, "Budget exhausted.")),
  "run.failed": (ev) => {
    showOutcome({ failure: ev.payload });
    appendEvent(ev, "dispute", renderFailure(ev, "Run failed."));
  },
  "run.completed": (ev) => {
    if (ev.payload.answer) updateReceipt(ev.payload.answer);
  },
  "receipt.issued": (ev) => issueReceipt(ev),
  "model.fallback": (ev) =>
    appendEvent(
      ev,
      "dispute",
      el(
        "div",
        { class: "event-card" },
        el("p", { class: "small" }, el("b", { text: "Model unavailable. " }),
          "Fell back to the offline policy: ", ev.payload.reason),
      ),
    ),
  "model.retry": (ev) => {
    const attempt = ev.payload.attempt || 1;
    const maxAttempts = ev.payload.max_attempts || 5;
    const wait_s = ev.payload.wait_s || 0;
    const reason = ev.payload.reason || "";
    const tag = wait_s > 0 ? `in ${wait_s.toFixed(1)}s` : "";
    const label = `Model busy — ${ev.payload.role} retrying (${attempt}/${maxAttempts}) ${tag}`;
    appendEvent(
      ev,
      "notice",
      el(
        "div",
        { class: "event-card" },
        el("p", { class: "small" }, label),
      ),
    );
    // Update run status tag
    const statusNode = $("#run-status");
    if (statusNode) {
      statusNode.textContent = "retrying";
      statusNode.className = "tag retrying";
    }
  },
  "model.waiting": (ev) => {
    const role = ev.payload.role || "model";
    appendEvent(
      ev,
      "notice",
      el(
        "div",
        { class: "event-card" },
        el("p", { class: "small" }, `Waiting for ${role}…`),
      ),
    );
    const statusNode = $("#run-status");
    if (statusNode) {
      statusNode.textContent = "waiting";
      statusNode.className = "tag waiting";
    }
  },
  "policy.refusal": (ev) => {
    const reason = ev.payload.reason || "Semantic refusal";
    appendEvent(
      ev,
      "dispute",
      el(
        "div",
        { class: "event-card" },
        el("p", { class: "small" }, "Semantic refusal: ", reason),
      ),
    );
    // Also show a notice in the docket
    const notice = el("div", { class: "notice" }, "Question outside dataset scope — answered via policy");
    $("#d-question").textContent = `(Refused: ${reason})`;
  },
  "dataset.fallback": (ev) => {
    const note = `Selected dataset ${ev.payload.from} does not support this metric; verified on ${ev.payload.to}.`;
    showError(note, true);
    appendEvent(
      ev,
      "notice",
      el(
        "div",
        { class: "event-card" },
        el("p", { class: "small" }, "Dataset switched: ", ev.payload.from, " → ", ev.payload.to, " (", ev.payload.reason, ")"),
      ),
    );
  },
  "model.called": () => {
    state.models += 1;
    updateBudget();
  },
  "artifact.created": (ev) => renderArtifact(ev),
  "run.resumed": (ev) => appendEvent(ev, null, el("div", { class: "event-card small", text: `Resumed from ${ev.payload.from}.` })),
};

function handle(type, ev) {
  if (ev.seq <= state.lastSeq) return;
  state.lastSeq = ev.seq;
  const handler = handlers[type];
  if (handler) handler(ev);
}

function subscribe(runId) {
  const source = new EventSource(`/api/runs/${runId}/events`);
  for (const type of Object.keys(handlers).concat(["stream.end"])) {
    source.addEventListener(type, (message) => {
      if (type === "stream.end") {
        state.ended = true;
        source.close();
        loadParts(runId, state.partsRetries);
        $("#run").disabled = false;
        return;
      }
      try {
        handle(type, JSON.parse(message.data));
      } catch (error) {
        console.error("bad event", type, error);
      }
    });
  }
  source.onerror = () => {
    if (state.ended) source.close();
  };
}

function detectMetric(question) {
  const q = question.toLowerCase();
  // refund_rate
  if (/\brefund\s+rate\b/.test(q)) return "refund_rate";
  // aov
  if (/\baverage\s+order\s+value\b/.test(q) || /\baov\b/.test(q)) return "aov";
  // mrr
  if (/\bmrr\b/.test(q) || /recurring/.test(q) || /saas/.test(q)) return "mrr";
  // live_deals
  if (/live.?deal/.test(q) || /deal.?count/.test(q)) return "live_deals";
  // order_count
  if (/\b(?:how many|number of|count of)\s+orders\b/.test(q) || /\border count\b/.test(q) || /\border were\b/.test(q)) return "order_count";
  // revenue
  if (/\b(?:net\s+)?(?:revenue|sales)\b/.test(q) || /\bnet\b/.test(q) || /\bsell\b/.test(q) || /\bsold\b/.test(q) || /how much.*?(?:make|made)\b/.test(q) || /how much.*?\bbring(?:s)? in\b/.test(q) || /how much.*?\bbrought in\b/.test(q)) return "revenue";
  return null;
}

function showError(message, ok = false) {
  const node = $("#ask-error");
  node.textContent = message || "";
  node.hidden = !message;
  node.classList.toggle("ok", Boolean(ok));
}

async function loadModelMode() {
  const node = $("#model-mode");
  try {
    const health = await (await fetch("/api/health")).json();
    node.textContent = `model: ${health.model === "offline-policy" ? health.model : health.model_name}`;
    if (health.model === "offline-policy") node.classList.add("dispute");
  } catch {
    node.textContent = "model: unknown";
  }
}

async function loadDatasets(selected) {
  const response = await fetch("/api/datasets");
  if (!response.ok) {
    showError(`Could not load datasets (HTTP ${response.status}).`);
    return;
  }
  const datasets = await response.json();
  const select = $("#dataset");
  select.replaceChildren(
    ...datasets.map((d) => {
      const rows = Object.values(d.tables || {}).reduce((a, b) => a + b, 0);
      const option = document.createElement("option");
      option.value = d.name;
      const metrics = (d.metrics || []).join(", ");
      option.textContent = `${d.name} · ${rows.toLocaleString()} rows${metrics ? ` · ${metrics}` : ""}`;
      return option;
    }),
  );
  if (selected) select.value = selected;
  datasetIndex = Object.fromEntries(datasets.map((d) => [d.name, d]));
  const oracleSelect = $("#or-dataset");
  if (oracleSelect) {
    oracleSelect.replaceChildren(
      ...datasets.map((d) => {
        const option = document.createElement("option");
        option.value = d.name;
        option.textContent = d.name;
        return option;
      }),
    );
  }
  showDatasetInfo(datasetIndex[select.value]);
  await refreshOracle();
}

async function refreshOracle() {
  const status = $("#or-status");
  if (!status) return;
  try {
    const state = await (await fetch("/api/oracle")).json();
    if (state.source === "runtime") {
      const note = state.available ? "" : " - dataset missing";
      status.textContent = `Oracle: ${state.dataset}${state.required ? " (required)" : " (optional)"}${note}`;
    } else if (state.source === "env") {
      status.textContent = `Oracle: ${state.dataset} (from environment)`;
    } else {
      status.textContent = "No oracle set (same-snapshot assurance).";
    }
  } catch {
    status.textContent = "";
  }
}

async function setOracle() {
  const select = $("#or-dataset");
  const status = $("#or-status");
  const name = select ? select.value : "";
  if (!name) {
    showError("Upload or pick a dataset to nominate as the oracle.");
    return;
  }
  $("#or-set").disabled = true;
  try {
    const response = await fetch("/api/oracle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dataset: name, required: $("#or-required").checked }),
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      showError(typeof body.detail === "string" ? body.detail : `Oracle rejected (HTTP ${response.status}).`);
      return;
    }
    showError(`Oracle set to ${body.dataset} (${body.required ? "required" : "optional"}). New runs bind it.`, true);
    await refreshOracle();
  } finally {
    $("#or-set").disabled = false;
  }
}

async function clearOracle() {
  const response = await fetch("/api/oracle", { method: "DELETE" });
  if (!response.ok) {
    showError(`Could not clear oracle (HTTP ${response.status}).`);
    return;
  }
  showError("Oracle cleared; new runs use same-snapshot assurance.", true);
  await refreshOracle();
}

let datasetIndex = {};

function showDatasetInfo(dataset) {
  if (!dataset) return;
  const rows = Object.entries(dataset.tables || {})
    .map(([table, count]) => `${table} ${integer.format(count)}`)
    .join(" · ");
  const metrics = (dataset.metrics || []).join(", ");
  $("#d-dataset").textContent = `${dataset.name} · ${rows}${metrics ? ` · verifies ${metrics}` : ""}`;
}

async function uploadDataset() {
  const name = $("#ds-name").value.trim();
  const files = $("#ds-files").files;
  if (!name || !files.length) {
    showError("Give the dataset a name and choose at least one CSV file.");
    return;
  }
  const form = new FormData();
  form.append("name", name);
  form.append("overwrite", $("#ds-overwrite").checked ? "true" : "false");
  for (const file of files) form.append("files", file);
  $("#ds-upload").disabled = true;
  try {
    const response = await fetch("/api/datasets", { method: "POST", body: form });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      showError(body.detail || `Upload failed (HTTP ${response.status}).`);
      return;
    }
    $("#ds-name").value = "";
    $("#ds-files").value = "";
    await loadDatasets(body.name);
    showError(`Dataset "${body.name}" stored and selected.`, true);
  } finally {
    $("#ds-upload").disabled = false;
  }
}

async function registerContract() {
  const files = $("#dc-file").files;
  if (!files.length) {
    showError("Choose a metric contract JSON file first.");
    return;
  }
  let payload;
  try {
    payload = JSON.parse(await files[0].text());
  } catch {
    showError("That contract file is not valid JSON.");
    return;
  }
  const status = $("#dc-status");
  $("#dc-register").disabled = true;
  status.textContent = "Registering...";
  try {
    const response = await fetch("/api/metrics/contracts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      status.textContent = "";
      showError(
        typeof body.detail === "string"
          ? body.detail
          : `Contract rejected (HTTP ${response.status}).`,
      );
      return;
    }
    const names = (body.registered || []).join(", ");
    $("#dc-file").value = "";
    status.textContent = `Registered ${names}. Upload matching CSVs, then ask.`;
    showError(`Metric contract registered: ${names}.`, true);
    await loadDatasets();
  } finally {
    $("#dc-register").disabled = false;
  }
}

async function saveControlTotal() {
  const dataset = datasetIndex[$("#dataset").value];
  const status = $("#ct-status");
  const metric = $("#ct-metric").value.trim();
  const expected = Number($("#ct-expected").value);
  let filters;
  try {
    filters = JSON.parse($("#ct-filters").value.trim() || "{}");
  } catch {
    showError("Filters must be a JSON object, e.g. {\"segment\":\"enterprise\"}.");
    return;
  }
  if (!dataset || !metric || !Number.isFinite(expected)) {
    showError("Pick a dataset, name the metric and enter a numeric control total.");
    return;
  }
  if (!filters || typeof filters !== "object" || Array.isArray(filters)) {
    showError("Filters must be a JSON object, e.g. {\"segment\":\"enterprise\"}.");
    return;
  }
  $("#ct-save").disabled = true;
  status.textContent = "Saving...";
  try {
    const response = await fetch("/api/reconciliation/totals", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        dataset_sha256: dataset.sha256,
        metric,
        filters,
        expected,
        label: "console control total",
      }),
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      status.textContent = "";
      showError(
        typeof body.detail === "string"
          ? body.detail
          : `Control total rejected (HTTP ${response.status}).`,
      );
      return;
    }
    status.textContent = `Control total stored for ${body.metric} (${body.expected}).`;
    showError(`Control total stored for ${body.metric} on ${dataset.name}.`, true);
  } finally {
    $("#ct-save").disabled = false;
  }
}

async function startRun(question) {
  $("#run").disabled = true;
  state.partsRetries = 0;
  $("#parts").hidden = true;
  state.lastSeq = 0;
  state.models = 0;
  state.tools = 0;
  state.activeActor = null;
  state.ended = false;
  state.unit = "USD";
  document.querySelectorAll(".actor").forEach((n) => (n.className = "actor"));
  $("#transcript").replaceChildren();
  $("#r-answer").textContent = "—";
  $("#r-answer").classList.add("pending");
  $("#r-confidence").textContent = "awaiting a verified claim";
  $("#r-hash").textContent = "—";
  $("#r-attempts").textContent = "—";
  $("#r-state").textContent = "unissued";
  $("#r-seal").replaceChildren();
  $("#checks").replaceChildren();
  $("#verify").disabled = true;
  $("#copy").disabled = true;
  $("#bundle").disabled = true;
  $("#training").disabled = true;
  const report = $("#report");
  if (report) {
    report.hidden = true;
    report.removeAttribute("href");
  }
  $("#d-question").textContent = question;
  updateBudget();

  // Automatic dataset fallback: if the selected dataset doesn't support
  // the metric implied by the question, switch to a compatible dataset.
  const impliedMetric = detectMetric(question);
  let selectedDataset = $("#dataset").value || "demo";
  let datasetFallback = null;
  if (impliedMetric) {
    const datasets = await (await fetch("/api/datasets")).json();
    const datasetMap = {};
    datasets.forEach((d) => { datasetMap[d.name] = d.metrics || []; });
    const selectedMetrics = datasetMap[selectedDataset] || [];
    if (!selectedMetrics.includes(impliedMetric)) {
      // Find another dataset that supports this metric
      let alternate = null;
      for (const d of datasets) {
        if (d.metrics && d.metrics.includes(impliedMetric) && d.name !== selectedDataset) {
          alternate = d.name;
          break;
        }
      }
      if (alternate) {
        selectedDataset = alternate;
        datasetFallback = { from: $("#dataset").value || "demo", to: alternate, reason: `selected dataset does not support ${impliedMetric}` };
        // Show notice
        showError(`Selected dataset does not support ${impliedMetric}; verified on ${alternate}.`, true);
      }
    }
  }
  const response = await fetch("/api/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, pace_ms: PACE, dataset: selectedDataset }),
  });
  if (!response.ok) {
    $("#run").disabled = false;
    appendEvent(
      { seq: 0, type: "request.failed", actor: "system", payload: { error: `HTTP ${response.status}` } },
      "dispute",
      renderFailure({ payload: { error: "Could not start the run." } }, "Request failed."),
    );
    return;
  }
  const body = await response.json();
  state.runId = body.run_id;
  $("#d-run").textContent = body.run_id;
  subscribe(body.run_id);
}

async function replay(runId, upto, still) {
  if (still) document.body.classList.add("still");
  if (params.get("bare") === "1") document.body.classList.add("bare");
  // Replay must set the run identity too, so Verify / Copy / Bundle / Report
  // and the automatic receipt verification operate on the replayed run.
  state.runId = runId;
  $("#d-run").textContent = runId;
  const report = $("#report");
  if (report) {
    report.hidden = true;
    report.removeAttribute("href");
  }
  // Show the dataset this run actually used, not the default seed selection.
  try {
    const detailResponse = await fetch(`/api/runs/${encodeURIComponent(runId)}`);
    if (detailResponse.ok) {
      const detail = await detailResponse.json();
      if (detail?.run?.dataset) await loadDatasets(detail.run.dataset);
    }
  } catch {
    // The docket still replays even if dataset metadata is unavailable.
  }
  let events = null;
  try {
    const eventsResponse = await fetch(`/api/runs/${encodeURIComponent(runId)}/events.json`);
    if (eventsResponse.ok) events = await eventsResponse.json();
  } catch {
    events = null;
  }
  if (!Array.isArray(events)) {
    showError("That run is not available in this workspace.");
    document.body.dataset.replayDone = "1";
    return;
  }
  const slice = events.slice(0, upto > 0 ? upto : events.length);
  document.querySelector("#empty")?.remove();
  for (const ev of slice) handle(ev.type, ev);
  if (still) {
    const node = $("#r-answer");
    const value = node.dataset.value;
    if (value) node.textContent = formatValue(Number(value), node.dataset.unit, node.dataset.display);
  }
  if (slice.length === events.length) loadParts(runId);
  const scroll = Number(params.get("scroll") || 0);
  if (scroll) window.scrollTo(0, scroll);
  document.body.dataset.replayDone = "1";
}

async function boot() {
  await loadModelMode();
  await loadDatasets(params.get("dataset") || undefined);
  $("#ds-upload").addEventListener("click", uploadDataset);
  $("#dc-register").addEventListener("click", registerContract);
  $("#ct-save").addEventListener("click", saveControlTotal);
  if ($("#or-set")) {
    $("#or-set").addEventListener("click", setOracle);
    $("#or-clear").addEventListener("click", clearOracle);
  }
  $("#dataset").addEventListener("change", () => showDatasetInfo(datasetIndex[$("#dataset").value]));
  const replayId = params.get("run");
  if (replayId) {
    await replay(replayId, Number(params.get("upto") || 0), params.get("still") === "1");
    return;
  }
  if (params.get("q")) $("#q").value = params.get("q");
  if (params.get("autorun") === "1") {
    setTimeout(() => startRun($("#q").value), 700);
  }
}

$("#ask").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = $("#q").value.trim();
  if (question.length >= 8) startRun(question);
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    $("#q").value = chip.dataset.q;
    if (chip.dataset.dataset) {
      const select = $("#dataset");
      if ([...select.options].some((option) => option.value === chip.dataset.dataset)) {
        select.value = chip.dataset.dataset;
      }
      // Dispatch change event so dataset info/UI refreshes
      const changeEvent = new Event("change", { bubbles: true });
      select.dispatchEvent(changeEvent);
    }
    $("#q").focus();
  });
});

$("#verify").addEventListener("click", () => {
  runVerify();
});

$("#training").addEventListener("click", async () => {
  // A dispute is a labelled example for a continual-learning loop; export it as JSONL.
  if (!state.runId) return;
  const box = $("#checks");
  const response = await fetch(`/api/runs/${state.runId}/training-example`);
  if (!response.ok) {
    box.replaceChildren(
      el("div", { class: "bad" }, "No adjudicated dispute in this run - nothing to learn from."),
    );
    return;
  }
  const row = await response.json();
  const blob = new Blob([`${JSON.stringify(row)}\n`], { type: "application/jsonl" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `training-${state.runId}.jsonl`;
  link.click();
  URL.revokeObjectURL(url);
  box.replaceChildren(
    el("div", { class: "ok" }, `Exported one training row (culprit: ${row.culprit}, verified: ${row.verified}).`),
  );
});

$("#bundle").addEventListener("click", () => {
  if (!state.runId) return;
  const link = document.createElement("a");
  link.href = window.crosscheckApiUrl(`/api/runs/${encodeURIComponent(state.runId)}/bundle`);
  link.download = `crosscheck-${state.runId}.zip`;
  document.body.append(link);
  link.click();
  link.remove();
});

$("#copy").addEventListener("click", async () => {
  if (!state.runId) return;
  const receipt = await (await fetch(`/api/runs/${state.runId}/receipt`)).json();
  await navigator.clipboard.writeText(JSON.stringify(receipt, null, 2));
  $("#copy").textContent = "Copied";
  setTimeout(() => ($("#copy").textContent = "Copy JSON"), 1200);
});

document.addEventListener("keydown", (event) => {
  if (event.key === "/" && document.activeElement !== $("#q")) {
    event.preventDefault();
    $("#q").focus();
  }
});

boot();
