// Receipt verifier + tamper lab. Everything runs through stateless API calls:
// the seal is recomputed by the API (a checksum, not a secret), then /api/verify
// re-executes the evidence and returns every check.

const $ = (selector) => document.querySelector(selector);
const textarea = $("#v-json");
const sourceTag = $("#v-source");
const errorBox = $("#v-error");
const stamp = $("#v-stamp");
const verdict = $("#v-verdict");
const summary = $("#v-summary");
const checksBox = $("#v-checks");
const runButton = $("#v-run`);
const latestButton = $("#v-latest`);
const resealBox = $("#v-reseal");
let original = null;
let originalText = "";
let sourceName = "sample receipt";

// Static mode detection: if /api/health fails, we're on GitHub Pages without a backend.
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
detectStaticMode().then(() => {
  // continue after detection
});

function pretty(value) {
  return JSON.stringify(value, null, 2);
}

function showError(message) {
  errorBox.textContent = message || "";
  errorBox.hidden = !message;
}

function setStamp(label, kind) {
  stamp.textContent = label;
  stamp.className = "tag" + (kind ? ` ${kind}` : "");
}

function setBusy(busy) {
  runButton.disabled = busy;
  latestButton.disabled = busy;
}

async function readError(response) {
  const body = await response.json().catch(() => ({}));
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) {
    return body.detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
  }
  return `HTTP ${response.status}`;
}

function renderChecks(result) {
  const checks = result.checks || [];
  const failed = checks.filter((check) => !check.ok);
  const passed = checks.length - failed.length;
  const ordered = [...failed, ...checks.filter((check) => check.ok)];
  checksBox.replaceChildren();
  for (const check of ordered) {
    const row = document.createElement("div");
    row.className = `v-check ${check.ok ? "ok" : "bad"}`;
    const mark = document.createElement("strong");
    mark.textContent = check.ok ? "PASS " : "FAIL ";
    const name = document.createElement("code");
    name.textContent = check.name;
    const detail = document.createElement("span");
    detail.textContent = ` ${check.detail}`;
    row.append(mark, name, detail);
    checksBox.append(row);
  }
  if (result.ok) {
    verdict.textContent = "Receipt verified.";
    setStamp("VERIFIED", "verdict");
  } else {
    const names = failed.slice(0, 3).map((check) => check.name).join(", ");
    verdict.textContent = failed.length
      ? `Forgery caught: ${failed.length} of ${checks.length} checks failed.`
      : "Receipt rejected.";
    setStamp("REJECTED", "dispute");
    if (names) summary.textContent = `Failed: ${names}${failed.length > 3 ? " ..." : ""}`;
  }
  if (result.ok) {
    const scope = result.provenance_checked === false
      ? " · data + methods verified; model_mode/assurance are sealed claims, not event-log-checked in this portable lab"
      : "";
    summary.textContent = `${passed}/${checks.length} checks passed · receipt ${String(
      result.receipt_hash || "",
    ).slice(0, 16)}…${scope}`;
  } else {
    const prefix = `${passed}/${checks.length} passed`;
    summary.textContent = summary.textContent
      ? `${prefix} · ${summary.textContent}`
      : `${prefix}`;
  }
}

async function verifyNow() {
  if (staticMode) {
    setStamp("STATIC", "dispute");
    verdict.textContent = "Static mode: no backend API available.";
    summary.textContent = "";
    checksBox.replaceChildren();
    showError("Verification not available in static mode. See the live lab or demo film.", true);
    setBusy(false);
    return;
  }
  const text = textarea.value.trim();
  try {
    JSON.parse(text);
  } catch (error) {
    setStamp("INVALID JSON", "dispute");
    verdict.textContent = "That is not valid JSON.";
    showError(error.message);
    checksBox.replaceChildren();
    summary.textContent = "";
    return;
  }
  showError("");
  setStamp("checking", "");
  verdict.textContent = "Checking the receipt...";
  summary.textContent = "";
  checksBox.replaceChildren();
  setBusy(true);
  try {
    // Send the raw JSON text so float spellings in the receipt are preserved.
    const response = await fetch("/api/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: text,
    });
    if (!response.ok) {
      showError(`Verification failed: ${await readError(response)}`);
      setStamp("INVALID", "dispute");
      verdict.textContent = "The API rejected this receipt's shape.";
      checksBox.replaceChildren();
      summary.textContent = "";
      return;
    }
    const body = await response.json();
    renderChecks(body.receipts?.[0] || { ok: false, checks: [] });
  } catch (error) {
    setStamp("UNREACHABLE", "dispute");
    verdict.textContent = "Could not reach the verifier API.";
    showError(`Network error: ${error.message}`);
  } finally {
    setBusy(false);
  }
}

async function sealCurrent() {
  if (staticMode) {
    showError("Seal recomputation not supported in static mode.", true);
    return false;
  }
  const text = textarea.value.trim();
  try {
    JSON.parse(text);
  } catch (error) {
    showError(error.message);
    return false;
  }
  const response = await fetch("/api/receipts/seal", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: text,
  });
  if (!response.ok) {
    showError(`Could not re-seal: ${await readError(response)}`);
    return false;
  }
  const body = await response.json();
  textarea.value = pretty(body.receipt);
  return true;
}

async function runVerify() {
  showError("");
  await verifyNow();
}

async function loadReceiptText(text, label) {
  originalText = text;
  original = JSON.parse(text);
  sourceName = label;
  sourceTag.textContent = label;
  textarea.value = text;
  await verifyNow();
}

async function loadSample() {
  if (staticMode) {
    showError("Sample receipt not available in static mode.", true);
    setStamp("unavailable", "dispute");
    verdict.textContent = "No receipt loaded.";
    return;
  }
  const response = await fetch("/assets/sample-receipt.json");
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  await loadReceiptText(await response.text(), "sample receipt");
}

async function loadLatest() {
  if (staticMode) {
    showError("Latest run not available in static mode.", true);
    setBusy(false);
    return;
  }
  showError("");
  setBusy(true);
  try {
    const listResponse = await fetch("/api/runs?limit=50");
    if (!listResponse.ok) throw new Error(await readError(listResponse));
    const runs = await listResponse.json();
    const completed = runs.find((run) => run.status === "COMPLETED");
    if (!completed) {
      showError("No completed run with a receipt yet. Run a question in the console first.");
      return;
    }
    const receiptResponse = await fetch(
      `/api/runs/${encodeURIComponent(completed.id)}/receipt`,
    );
    if (!receiptResponse.ok) throw new Error(await readError(receiptResponse));
    await loadReceiptText(await receiptResponse.text(), `run ${completed.id}`);
  } catch (error) {
    showError(`Could not load the latest run: ${error.message}`);
  } finally {
    setBusy(false);
  }
}

function cloneCurrent() {
  try {
    return JSON.parse(textarea.value);
  } catch {
    return original ? JSON.parse(JSON.stringify(original)) : null;
  }
}

async function tamper(kind) {
  if (kind === "reset") {
    if (!originalText) return;
    await loadReceiptText(originalText, sourceName);
    return;
  }
  const receipt = cloneCurrent();
  if (!receipt) return;
  if (kind === "answer" && receipt.answer) {
    receipt.answer.value = Number(receipt.answer.value) + 1;
    receipt.answer.display = `$${Number(receipt.answer.value).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  } else if (kind === "step" && Array.isArray(receipt.steps) && receipt.steps[0]) {
    receipt.steps[0].value = Number(receipt.steps[0].value) + 1;
  } else if (kind === "question") {
    receipt.question = String(receipt.question || "").includes("enterprise")
      ? String(receipt.question).replace("enterprise", "midmarket")
      : `${receipt.question || "Question"} for midmarket customers`;
  } else if (kind === "dataset") {
    receipt.dataset = "another-dataset";
    receipt.dataset_sha256 = "0".repeat(64);
  }
  textarea.value = pretty(receipt);
  showError("");
  setBusy(true);
  try {
    if (resealBox.checked && !(await sealCurrent())) {
      setStamp("INVALID", "dispute");
      return;
    }
  } finally {
    setBusy(false);
  }
  await verifyNow();
}

async function boot() {
  // Allow /verify?run=<id> to open a real run's receipt in the lab.
  const runId = new URLSearchParams(window.location.search).get("run");
  try {
    if (runId) {
      const response = await fetch(`/api/runs/${encodeURIComponent(runId)}/receipt`);
      if (!response.ok) throw new Error(await readError(response));
      await loadReceiptText(await response.text(), `run ${runId}`);
    } else {
      if (staticMode) {
        showError("Receipt lab not available in static mode.", true);
        setStamp("unavailable", "dispute");
        verdict.textContent = "No receipt loaded.";
      } else {
        await loadSample();
      }
    }
  } catch (error) {
    if (!staticMode) {
      showError(`Could not load a receipt: ${error.message}`);
      setStamp("unavailable", "dispute");
      verdict.textContent = "No receipt loaded.";
    }
  }
  runButton.addEventListener("click", runVerify);
  latestButton.addEventListener("click", loadLatest);
  document.querySelectorAll("[data-tamper]").forEach((button) => {
    button.addEventListener("click", () => tamper(button.dataset.tamper));
  });
  textarea.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      event.preventDefault();
      runVerify();
    }
  });
}

boot();
