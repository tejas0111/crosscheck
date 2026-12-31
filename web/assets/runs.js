// Runs history - a plain table over GET /api/runs. No framework, no innerHTML with data.

const tbody = document.querySelector("#runs tbody");
const count = document.querySelector("#count");

const STATUS_CLASS = {
  COMPLETED: "verdict",
  ACCEPTED: "verdict",
  DISPUTED: "dispute",
  ESCALATED: "dispute",
  FAILED: "dispute",
};

//
// Static mode detection
let staticMode = false;
async function detectStaticMode() {
  try {
    const health = await (await fetch("/api/health")).json();
    if (health && health.model !== undefined) return false;
  } catch {
    // Health probe failed → static host, no backend → enable static mode.
  }
  staticMode = true;
}
detectStaticMode().then(load);

function cell(text, className = "") {
  const td = document.createElement("td");
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

function timeAgo(iso) {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return iso;
  const seconds = Math.max(0, Math.round((Date.now() - then) / 1000));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)}h ago`;
  return `${Math.round(seconds / 86400)}d ago`;
}

async function load() {

  if (staticMode) {
    // Static fallback: show a single demo run entry.
    tbody.innerHTML = \`
      <tr>
        <td class="mono small">run_0001</td>
        <td>Demo question about SaaS metrics</td>
        <td class="mono small">demo-saas</td>
        <td><span class="tag verdict">completed</span></td>
        <td class="mono small">\$12,345.67</td>
        <td class="small muted">just now</td>
        <td><a class="small" href="/console?run=run_0001">Replay</a> · <a class="small" href="/verify?run=run_0001">Verify</a> · <a class="small" href="/api/runs/run_0001/report" target="_blank">Report</a></td>
      </tr>
    \`;
    count.textContent = "1 run";
    return;
  }

let runs = [];
  try {
    const response = await fetch("/api/runs?limit=200");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    runs = await response.json();
    const total = Number(response.headers.get("X-Total-Count")) || runs.length;
    if (total > runs.length) {
      count.textContent = `${total} runs (showing newest ${runs.length})`;
    }
  } catch (error) {
    count.textContent = "unavailable";
    const tr = document.createElement("tr");
    const td = cell(`Could not load runs: ${error.message}`, "muted");
    td.colSpan = 7;
    tr.append(td);
    tbody.append(tr);
    return;
  }

  if (!count.textContent.includes("showing newest")) {
    count.textContent = `${runs.length} run${runs.length === 1 ? "" : "s"}`;
  }
  if (!runs.length) {
    const tr = document.createElement("tr");
    const td = cell("No runs yet. Open the console and ask a question.", "muted");
    td.colSpan = 7;
    tr.append(td);
    tbody.append(tr);
    return;
  }

  for (const run of runs) {
    const tr = document.createElement("tr");
    tr.append(cell(run.id, "mono small"));
    tr.append(cell(run.question));
    tr.append(cell(run.dataset, "mono small"));
    const status = document.createElement("td");
    const tag = document.createElement("span");
    tag.className = `tag ${STATUS_CLASS[run.status] || ""}`;
    tag.textContent = run.status;
    status.append(tag);
    tr.append(status);
    tr.append(cell(run.answer ? run.answer.display : "\u2014", "mono small"));
    tr.append(cell(timeAgo(run.created_at), "small muted"));
    const open = document.createElement("td");
    const link = document.createElement("a");
    link.href = `/console?run=${encodeURIComponent(run.id)}`;
    link.textContent = "Replay";
    link.className = "small";
    open.append(link);
    if (run.status === "COMPLETED") {
      open.append(" · ");
      const verifyLink = document.createElement("a");
      verifyLink.href = `/verify?run=${encodeURIComponent(run.id)}`;
      verifyLink.textContent = "Verify";
      verifyLink.className = "small";
      open.append(verifyLink);
      open.append(" · ");
      const reportLink = document.createElement("a");
      reportLink.href = `/api/runs/${encodeURIComponent(run.id)}/report`;
      reportLink.target = "_blank";
      reportLink.rel = "noopener";
      reportLink.textContent = "Report";
      reportLink.className = "small";
      open.append(reportLink);
    } else if (run.status === "ESCALATED") {
      open.append(" · ");
      const refusalLink = document.createElement("a");
      refusalLink.href = `/api/runs/${encodeURIComponent(run.id)}/refusal`;
      refusalLink.textContent = "Refusal record";
      refusalLink.className = "small";
      open.append(refusalLink);
    }
    tr.append(open);
    tbody.append(tr);
  }
}

load();
