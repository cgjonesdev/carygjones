/** Private job inbox page: add, edit, and delete jobs in place (no reloads), and pick Source from the link. */
(function (root) {
  // Copy of SOURCE_HOSTS in tools/cloud_run/job_inbox.py; change both together.
  const SOURCE_HOSTS = [
    ["linkedin.com", "linkedin"],
    ["lnkd.in", "linkedin"],
    ["indeed.com", "indeed"],
    ["craigslist.org", "craigslist"],
    ["glassdoor.com", "glassdoor"],
    ["builtin.com", "builtin"],
    ["builtinla.com", "builtin"],
    ["wellfound.com", "wellfound"],
    ["angel.co", "wellfound"],
  ];

  const NETWORK_MSG =
    "Couldn't reach the server. Check your connection and try again; nothing you typed was lost.";

  function linkHost(raw) {
    let value = String(raw || "").trim();
    if (!value || /[\x00-\x1f\x7f\s]/.test(value)) return "";
    if (!/^[a-z][a-z0-9+.\-]*:/i.test(value)) value = `https://${value.replace(/^\/+/, "")}`;
    let url;
    try {
      url = new URL(value);
    } catch (_) {
      return "";
    }
    if (url.protocol !== "http:" && url.protocol !== "https:") return "";
    if (url.username || url.password) return "";
    const host = url.hostname.toLowerCase();
    return host.includes(".") ? host : "";
  }

  function inferJobSource(raw) {
    const host = linkHost(raw);
    if (!host) return "";
    const match = SOURCE_HOSTS.find(([domain]) => host === domain || host.endsWith(`.${domain}`));
    return match ? match[1] : "other";
  }

  function readToken() {
    const hash = String(window.location.hash || "").replace(/^#/, "").trim();
    if (hash) return decodeURIComponent(hash);
    const params = new URLSearchParams(window.location.search);
    return (params.get("token") || "").trim();
  }

  async function resolveApiBase() {
    const host = window.location.hostname;
    if (host === "localhost" || host === "127.0.0.1") {
      return window.location.origin;
    }
    try {
      const resp = await fetch("../admin/config.json", { cache: "no-store" });
      if (resp.ok) {
        const cfg = await resp.json();
        if (cfg.apiBase) return String(cfg.apiBase).replace(/\/+$/, "");
      }
    } catch (_) {
      /* fallback below */
    }
    return window.location.origin;
  }

  function setText(el, value) {
    if (el) el.textContent = value == null ? "" : String(value);
  }

  function setField(form, name, value) {
    const field = form.querySelector(`[name="${name}"]`);
    if (!field) return;
    field.value = value || "";
    field.defaultValue = value || "";
  }

  function setSource(select, value) {
    if (!select) return;
    Array.from(select.options || []).forEach((option) => {
      option.selected = option.defaultSelected = option.value === value;
    });
    select.value = value;
  }

  function fillJobRow(row, lead) {
    const part = (name) => row.querySelector(`[data-job="${name}"]`);
    const id = String(lead.id || "");
    row.id = `job-${id}`;
    row.dataset.jobId = id;

    const title = part("title");
    title.setAttribute("href", lead.url || "#");
    setText(title, lead.display_title);

    const status = part("status");
    status.className = `job-status job-status--${lead.status || "new"}`;
    setText(status, lead.status_label || "New");
    setText(part("meta"), lead.meta_label);

    const note = part("note");
    setText(note, lead.note);
    note.hidden = !lead.note;

    part("reply").hidden = !lead.reply;
    setText(part("reply-text"), lead.reply);

    part("edit-summary").setAttribute("aria-label", `Edit ${lead.display_title || ""}`);
    part("delete-summary").setAttribute("aria-label", `Delete ${lead.display_title || ""}`);
    part("edit-error").id = `job-${id}-error`;

    const edit = row.querySelector('form[data-job-form="edit"]');
    ["url", "title", "location", "note", "post_text"].forEach((name) => setField(edit, name, lead[name]));
    setSource(edit.querySelector('select[name="source"]'), lead.source || "other");
    return row;
  }

  function bindJobForm(form) {
    const link = form.querySelector('input[name="url"]');
    const source = form.querySelector('select[name="source"]');
    const auto = form.querySelector('input[name="source_auto"]');
    const hint = form.querySelector("[data-source-hint]");
    if (!link || !source || !auto) return;

    function apply() {
      if (auto.value !== "1") return;
      const inferred = inferJobSource(link.value);
      if (inferred) source.value = inferred;
      if (hint) hint.hidden = !inferred;
    }

    link.addEventListener("input", apply);
    link.addEventListener("change", apply);
    link.addEventListener("paste", () => setTimeout(apply, 0));
    source.addEventListener("change", () => {
      auto.value = "0";
      if (hint) hint.hidden = true;
    });
    if (form.dataset.jobForm !== "edit") apply();
  }

  function resetSourceInference(form) {
    const auto = form.querySelector('input[name="source_auto"]');
    const hint = form.querySelector("[data-source-hint]");
    if (auto) auto.value = "1";
    if (hint) hint.hidden = true;
  }

  function formValues(form) {
    return Object.fromEntries(new FormData(form).entries());
  }

  async function send(method, url, body) {
    let response;
    try {
      response = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch (_) {
      return { network: true, status: 0, data: {} };
    }
    const data = await response.json().catch(() => ({}));
    return { network: false, status: response.status, data };
  }

  function setBusy(button, busy) {
    if (!button) return;
    if (busy) {
      button.dataset.idleLabel = button.textContent;
      button.textContent = button.dataset.busyLabel || "Saving…";
    } else if (button.dataset.idleLabel) {
      button.textContent = button.dataset.idleLabel;
    }
    button.disabled = busy;
  }

  function announce(region, heading, text) {
    if (!region) return;
    const box = document.createElement("div");
    box.className = "intake-notice";
    const title = document.createElement("h4");
    title.textContent = heading;
    const body = document.createElement("p");
    body.textContent = text;
    box.append(title, body);
    region.replaceChildren(box);
  }

  function showError(el, parts, field) {
    if (!el) return;
    el.replaceChildren(...parts);
    el.hidden = false;
    if (field) {
      field.classList.add("is-invalid");
      field.setAttribute("aria-invalid", "true");
      if (el.id) field.setAttribute("aria-describedby", el.id);
    }
  }

  function clearError(el, field) {
    if (el) {
      el.replaceChildren();
      el.hidden = true;
    }
    if (field) {
      field.classList.remove("is-invalid");
      field.removeAttribute("aria-invalid");
      field.removeAttribute("aria-describedby");
    }
  }

  function duplicateParts(lead) {
    const link = document.createElement("a");
    link.href = `#job-${lead.id}`;
    link.textContent = lead.display_title || "the existing job";
    return ["Already in the inbox. That link is already saved as ", link, "."];
  }

  async function initInbox(main) {
    const lockedEl = document.getElementById("inbox-locked");
    const lockedMsg = document.getElementById("inbox-locked-msg");
    const bodyEl = document.getElementById("inbox-body");

    const token = readToken();
    if (!token) {
      lockedEl.hidden = false;
      return;
    }

    const apiBase = await resolveApiBase();
    const apiPath = `${apiBase}/api/job-inbox/${encodeURIComponent(token)}`;

    const initial = await send("GET", apiPath);
    if (initial.network) {
      lockedMsg.textContent = NETWORK_MSG;
      lockedEl.hidden = false;
      return;
    }
    if (initial.status !== 200) {
      lockedEl.hidden = false;
      return;
    }

    bodyEl.hidden = false;

    const list = main.querySelector("[data-job-list]");
    const template = document.getElementById("job-row-template");
    const addForm = main.querySelector('form[data-job-form="new"]');
    const addStatus = document.getElementById("job-add-status");
    const listStatus = document.getElementById("job-list-status");
    const heading = document.getElementById("job-list-title");

    function rows() {
      return Array.from(list.children).filter((el) => el.classList.contains("job-item"));
    }

    function findRow(id) {
      return rows().find((row) => row.dataset.jobId === String(id)) || null;
    }

    function syncCount() {
      const count = rows().length;
      setText(main.querySelector("[data-job-count]"), count ? `(${count})` : "");
      list.hidden = !count;
      main.querySelector("[data-job-intro]").hidden = !count;
      main.querySelector("[data-job-empty]").hidden = Boolean(count);
    }

    function highlight(row, { scroll = false } = {}) {
      rows().forEach((other) => other.classList.toggle("is-highlighted", other === row));
      if (row && scroll) row.scrollIntoView({ block: "center", behavior: "smooth" });
    }

    function bindRow(row) {
      const editPanel = row.querySelector('details[data-job-action="edit"]');
      const deletePanel = row.querySelector('details[data-job-action="delete"]');
      const editForm = editPanel.querySelector("form");
      const deleteForm = deletePanel.querySelector("form");
      const editError = row.querySelector('[data-job="edit-error"]');
      const deleteError = row.querySelector('[data-job="delete-error"]');
      const editUrl = editForm.querySelector('input[name="url"]');
      bindJobForm(editForm);

      function closePanel(panel) {
        if (panel === editPanel) {
          editForm.reset();
          resetSourceInference(editForm);
          clearError(editError, editUrl);
        } else {
          clearError(deleteError);
        }
        panel.open = false;
        panel.querySelector("summary").focus();
      }

      row.querySelectorAll("[data-close-action]").forEach((btn) => {
        btn.addEventListener("click", () => closePanel(btn.closest("details")));
      });

      [editPanel, deletePanel].forEach((panel) => {
        panel.addEventListener("toggle", () => {
          if (!panel.open) return;
          const other = panel === editPanel ? deletePanel : editPanel;
          if (other.open) other.open = false;
        });
      });

      editForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = editForm.querySelector('button[type="submit"]');
        clearError(editError, editUrl);
        setBusy(button, true);
        const { network, status, data } = await send(
          "PUT",
          `${apiPath}/${encodeURIComponent(row.dataset.jobId)}`,
          formValues(editForm)
        );
        setBusy(button, false);
        if (status === 200 && data.lead) {
          fillJobRow(row, data.lead);
          resetSourceInference(editForm);
          editPanel.open = false;
          highlight(row);
          announce(listStatus, "Changes saved.", "Cary sees the updated job too.");
          editPanel.querySelector("summary").focus();
        } else if (status === 409 && data.lead) {
          showError(editError, duplicateParts(data.lead), editUrl);
          highlight(findRow(data.lead.id));
        } else {
          const message = network ? NETWORK_MSG : data.error || "That didn't save. Try again.";
          showError(editError, [message], status === 400 ? editUrl : null);
        }
      });

      deleteForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = deleteForm.querySelector('button[type="submit"]');
        clearError(deleteError);
        setBusy(button, true);
        const { network, status, data } = await send(
          "DELETE",
          `${apiPath}/${encodeURIComponent(row.dataset.jobId)}`
        );
        setBusy(button, false);
        if (status === 200 || status === 404) {
          row.remove();
          syncCount();
          announce(
            listStatus,
            status === 200 ? "Job deleted." : "That job was already removed.",
            "It's gone from your list and Cary's inbox."
          );
          heading.focus();
        } else {
          showError(deleteError, [network ? NETWORK_MSG : data.error || "That didn't delete. Try again."]);
        }
      });
    }

    function appendRow(lead, { prepend = false } = {}) {
      const row = template.content.firstElementChild.cloneNode(true);
      fillJobRow(row, lead);
      if (prepend) list.prepend(row);
      else list.append(row);
      bindRow(row);
      syncCount();
      return row;
    }

    (initial.data.leads || []).forEach((lead) => appendRow(lead));
    syncCount();

    if (addForm) {
      bindJobForm(addForm);
      const addError = addForm.querySelector(".intake-error");
      const addUrl = addForm.querySelector('input[name="url"]');
      addForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = addForm.querySelector('button[type="submit"]');
        clearError(addError, addUrl);
        setBusy(button, true);
        const { network, status, data } = await send("POST", apiPath, formValues(addForm));
        setBusy(button, false);
        if (status === 201 && data.lead) {
          highlight(appendRow(data.lead, { prepend: true }));
          ["url", "title", "location", "note", "post_text"].forEach((name) => {
            const el = addForm.querySelector(`[name="${name}"]`);
            if (el) el.value = "";
          });
          addForm.querySelector('select[name="source"]').value = addForm.dataset.defaultSource;
          resetSourceInference(addForm);
          announce(addStatus, "Added to the inbox.", "Cary sees it now. It's at the top of your list below.");
          addUrl.focus();
        } else if (status === 409 && data.lead) {
          const existing = findRow(data.lead.id) || appendRow(data.lead, { prepend: true });
          highlight(existing, { scroll: true });
          announce(
            addStatus,
            "Already in the inbox.",
            "That link was added before, so nothing new was saved. It's highlighted below."
          );
        } else {
          const message = network ? NETWORK_MSG : data.error || "That didn't save. Try again.";
          showError(addError, [message], status === 400 ? addUrl : null);
          addUrl.focus();
        }
      });
    }
  }

  const api = { inferJobSource, linkHost, fillJobRow, SOURCE_HOSTS };
  root.JobInbox = api;
  if (typeof document !== "undefined") {
    const main = document.querySelector("[data-job-inbox]");
    if (main) void initInbox(main);
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
