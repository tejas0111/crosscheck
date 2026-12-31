/* Same-origin API reference rendered from /api/openapi.json (no CDN, no build step). */
(() => {
  const target = document.getElementById("api-list");
  const filter = document.getElementById("api-filter");
  if (!target) return;
  let spec = null;

  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (cls) node.className = cls;
    return node;
  };

  const refName = (ref) => String(ref || "").split("/").pop();
  const resolve = (schema) => {
    if (!schema || !schema.$ref) return schema || {};
    const name = refName(schema.$ref);
    return (spec.components && spec.components.schemas && spec.components.schemas[name]) || schema;
  };
  const typeOf = (schema) => {
    if (!schema) return "unspecified";
    const s = resolve(schema);
    if (s.anyOf) return s.anyOf.map(typeOf).join(" | ");
    if (s.type === "array") return `${typeOf(s.items)}[]`;
    return s.type || "object";
  };

  const render = () => {
    if (!spec) return;
    const needle = (filter?.value || "").trim().toLowerCase();
    target.replaceChildren();
    const groups = new Map();
    for (const [path, methods] of Object.entries(spec.paths || {})) {
      for (const [method, op] of Object.entries(methods)) {
        const text = `${method} ${path} ${op.summary || ""} ${op.description || ""} ${(op.tags || []).join(" ")}`.toLowerCase();
        if (needle && !text.includes(needle)) continue;
        const tag = (op.tags && op.tags[0]) || path.split("/").filter(Boolean)[1] || "api";
        if (!groups.has(tag)) groups.set(tag, []);
        groups.get(tag).push({ path, method, op });
      }
    }
    if (!groups.size) {
      target.append(el("p", "No endpoints match that filter.", "muted"));
      return;
    }
    for (const [tag, entries] of groups) {
      const section = el("section", null, "api-group");
      section.append(el("h2", tag));
      for (const { path, method, op } of entries.sort((a, b) => a.path.localeCompare(b.path) || a.method.localeCompare(b.method))) {
        const card = el("article", null, "api-endpoint");
        const head = el("div", null, "api-head");
        head.append(el("span", method.toUpperCase(), `api-method api-${method.toLowerCase()}`));
        head.append(el("code", path, "api-path"));
        card.append(head);
        if (op.summary) card.append(el("p", op.summary, "api-summary"));
        if (op.description) card.append(el("p", op.description, "small muted"));
        const params = op.parameters || [];
        if (params.length) {
          const list = el("ul", null, "api-params");
          for (const p of params) {
            const s = resolve(p.schema);
            list.append(el("li", `${p.name}${p.required ? " (required)" : ""} — ${p.in} ${typeOf(s)}`));
          }
          card.append(list);
        }
        const bodyRef = op.requestBody?.content?.["application/json"]?.schema;
        if (bodyRef) {
          const schema = resolve(bodyRef);
          const props = schema.properties || {};
          const required = new Set(schema.required || []);
          const fields = Object.keys(props);
          if (fields.length) {
            card.append(el("p", `JSON body: ${fields.map((f) => `${f}${required.has(f) ? "*" : ""}: ${typeOf(props[f])}`).join(", ")}`, "small"));
          }
        }
        if (op.responses) {
          const codes = Object.keys(op.responses).sort();
          card.append(el("p", `Responses: ${codes.join(", ")}`, "small muted"));
        }
        section.append(card);
      }
      target.append(section);
    }
  };

  filter?.addEventListener("input", render);
  fetch("/api/openapi.json")
    .then((response) => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    })
    .then((data) => {
      spec = data;
      const summary = document.getElementById("api-count");
      if (summary) {
        const count = Object.values(data.paths || {}).reduce((n, methods) => n + Object.keys(methods).length, 0);
        summary.textContent = `${count} operations · OpenAPI ${data.openapi}`;
      }
      render();
    })
    .catch((error) => {
      target.replaceChildren(el("p", `Could not load /api/openapi.json: ${error.message}`, "error"));
    });
})();
