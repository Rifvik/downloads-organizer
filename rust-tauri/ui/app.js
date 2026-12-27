const { invoke } = window.__TAURI__.core;
const { listen } = window.__TAURI__.event;

// Crisp inline SVG icon library (zero external dependencies)
const ICONS = {
  "layout-grid": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/></svg>`,
  "sliders": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg>`,
  "history": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/></svg>`,
  "settings": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 0 1 0 4h-.09c-.66 0-1.25.4-1.51 1z"/></svg>`,
  "refresh": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>`,
  "undo": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/></svg>`,
  "zap": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`,
  "folder": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`,
  "folder-open": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2"/></svg>`,
  "external-link": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>`,
  "alert": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
  "search": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>`,
  "check-circle": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>`,
  "plus": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>`,
  "trash": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>`,
  "file": `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>`,
};

const state = {
  config: null,
  preview: null,
  history: [],
  selectedPaths: new Set(),
  categoryFilter: null,
  searchQuery: "",
  editingCategoryId: null,
  isOrganizing: false,
};

const $ = (id) => document.getElementById(id);

function hydrateIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => {
    const key = el.getAttribute("data-icon");
    if (ICONS[key]) el.innerHTML = ICONS[key];
  });
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatBytes(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const val = bytes / Math.pow(1024, i);
  return `${val >= 10 || i === 0 ? val.toFixed(0) : val.toFixed(1)} ${units[i]}`;
}

function showToast(msg, type = "info") {
  const stack = $("toast-stack");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  stack.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.25s ease";
    setTimeout(() => el.remove(), 260);
  }, 3400);
}

function applyTheme(pref) {
  let effective = pref;
  if (pref === "system") {
    effective = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  document.documentElement.setAttribute("data-theme", effective);
  document.querySelectorAll("#theme-segmented button").forEach((b) => {
    b.classList.toggle("active", b.dataset.themeOpt === pref);
  });
}

// ── Navigation ───────────────────────────────────────────────────────────────
function switchView(name) {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === name);
  });
  document.querySelectorAll(".view").forEach((v) => {
    v.classList.toggle("active", v.id === `view-${name}`);
  });
  if (name === "history") loadHistory();
}

// ── Config Persistence ───────────────────────────────────────────────────────
async function saveConfigPatch(patch) {
  const next = { ...state.config, ...patch };
  try {
    state.config = await invoke("update_config", { newConfig: next });
    renderSettings();
    renderRules();
    return true;
  } catch (err) {
    showToast(String(err), "error");
    renderSettings();
    return false;
  }
}

// ── Scan & Preview Rendering ─────────────────────────────────────────────────
async function refreshScan() {
  try {
    const preview = await invoke("scan_target");
    state.preview = preview;
    state.selectedPaths = new Set(preview.items.map((i) => i.source_path));
    $("scan-error-banner").classList.add("hidden");
    renderDashboard();
  } catch (err) {
    state.preview = null;
    $("scan-error-text").textContent = String(err);
    $("scan-error-banner").classList.remove("hidden");
    $("category-grid").innerHTML = "";
    $("preview-tbody").innerHTML = "";
    $("preview-empty").classList.remove("hidden");
    $("preview-table-wrap").classList.add("hidden");
    $("badge-pending").textContent = "!";
  }
}

function getFilteredItems() {
  if (!state.preview) return [];
  const q = state.searchQuery.trim().toLowerCase();
  return state.preview.items.filter((item) => {
    if (state.categoryFilter && item.category !== state.categoryFilter) return false;
    if (q && !item.name.toLowerCase().includes(q) && !item.category.toLowerCase().includes(q)) {
      return false;
    }
    return true;
  });
}

function renderDashboard() {
  const preview = state.preview;
  if (!preview) return;

  $("badge-pending").textContent = String(preview.items.length);
  $("summary-total-meta").textContent = `${preview.items.length} item(s) · ${formatBytes(preview.total_bytes)}`;

  // Category cards
  const grid = $("category-grid");
  grid.innerHTML = preview.categories
    .map(
      (cat) => `
    <div class="cat-card ${state.categoryFilter === cat.name ? "selected" : ""}"
         data-cat="${escapeHtml(cat.name)}"
         title="Click to filter preview · Double-click to open folder">
      <div class="cat-card-top">
        <span class="cat-dot" style="background:${escapeHtml(cat.color)}"></span>
        <span class="cat-count">${cat.count}</span>
      </div>
      <div class="cat-name">${escapeHtml(cat.name)}</div>
      <div class="cat-size">${cat.count > 0 ? formatBytes(cat.total_bytes) : "Empty"}</div>
    </div>`
    )
    .join("");

  grid.querySelectorAll(".cat-card").forEach((card) => {
    const catName = card.dataset.cat;
    card.addEventListener("click", () => {
      state.categoryFilter = state.categoryFilter === catName ? null : catName;
      renderDashboard();
    });
    card.addEventListener("dblclick", () => {
      const sep = preview.target_folder.includes("\\") ? "\\" : "/";
      invoke("open_in_explorer", { path: `${preview.target_folder}${sep}${catName}` }).catch((e) =>
        showToast(String(e), "warning")
      );
    });
  });

  // Active filter pill
  if (state.categoryFilter) {
    $("active-filter-text").textContent = state.categoryFilter;
    $("active-filter-pill").classList.remove("hidden");
  } else {
    $("active-filter-pill").classList.add("hidden");
  }

  // Skipped pill
  const skippedBtn = $("btn-toggle-skipped");
  const drawer = $("skipped-drawer");
  if (preview.skipped.length > 0) {
    skippedBtn.textContent = `${preview.skipped.length} skipped`;
    skippedBtn.classList.remove("hidden");
    drawer.innerHTML = preview.skipped
      .map((s) => `<div><strong>${escapeHtml(s.name)}</strong> — ${escapeHtml(s.reason)}</div>`)
      .join("");
  } else {
    skippedBtn.classList.add("hidden");
    drawer.classList.add("hidden");
  }

  // Preview table
  const filtered = getFilteredItems();
  const tbody = $("preview-tbody");

  if (filtered.length === 0) {
    $("preview-table-wrap").classList.add("hidden");
    $("preview-empty").classList.remove("hidden");
  } else {
    $("preview-table-wrap").classList.remove("hidden");
    $("preview-empty").classList.add("hidden");
    tbody.innerHTML = filtered
      .map((item) => {
        const checked = state.selectedPaths.has(item.source_path) ? "checked" : "";
        return `
        <tr>
          <td><input type="checkbox" class="row-chk" data-path="${escapeHtml(item.source_path)}" ${checked} /></td>
          <td>
            <div class="item-cell">
              <span class="btn-icon" style="color:${escapeHtml(item.category_color)}" data-icon="${item.is_dir ? "folder" : "file"}"></span>
              <span class="item-name" title="${escapeHtml(item.name)}">${escapeHtml(item.name)}</span>
            </div>
          </td>
          <td class="meta-text">${item.is_dir ? "Folder" : formatBytes(item.size_bytes)}</td>
          <td>
            <span class="dest-pill">
              <span class="cat-dot" style="background:${escapeHtml(item.category_color)}"></span>
              ${escapeHtml(item.category)}/
            </span>
          </td>
          <td>
            <button class="row-icon-btn" data-reveal="${escapeHtml(item.source_path)}" title="Reveal in Explorer">
              <span class="btn-icon" data-icon="external-link"></span>
            </button>
          </td>
        </tr>`;
      })
      .join("");
    hydrateIcons(tbody);

    tbody.querySelectorAll(".row-chk").forEach((chk) => {
      chk.addEventListener("change", () => {
        if (chk.checked) state.selectedPaths.add(chk.dataset.path);
        else state.selectedPaths.delete(chk.dataset.path);
        updateOrganizeButton();
      });
    });

    tbody.querySelectorAll("[data-reveal]").forEach((btn) => {
      btn.addEventListener("click", () => {
        invoke("open_in_explorer", { path: btn.dataset.reveal }).catch((e) =>
          showToast(String(e), "error")
        );
      });
    });
  }

  updateOrganizeButton();
}

function updateOrganizeButton() {
  const count = state.selectedPaths.size;
  $("btn-organize").disabled = state.isOrganizing || count === 0;
  $("btn-organize-label").textContent = count > 0 ? `Organize (${count})` : "Organize Now";
  if (state.preview && state.preview.items.length > 0) {
    $("chk-select-all").checked = count === state.preview.items.length;
  }
}

// ── Execute Organize & Undo ──────────────────────────────────────────────────
async function handleOrganize() {
  if (state.isOrganizing || state.selectedPaths.size === 0) return;
  state.isOrganizing = true;
  updateOrganizeButton();

  $("progress-wrap").classList.remove("hidden");
  $("progress-fill").style.width = "0%";
  $("progress-text").textContent = "Starting…";

  try {
    const session = await invoke("run_organize", {
      selectedPaths: Array.from(state.selectedPaths),
    });
    const moved = session.records.length;
    const skipped = session.skipped.length;
    showToast(`Organized ${moved} item(s)${skipped ? ` (${skipped} skipped)` : ""}`, "success");
    await loadHistory();
    await refreshScan();
  } catch (err) {
    showToast(String(err), "error");
  } finally {
    state.isOrganizing = false;
    $("progress-wrap").classList.add("hidden");
    updateOrganizeButton();
  }
}

async function handleUndo(sessionId) {
  try {
    const res = await invoke("undo_organize_session", { sessionId });
    if (res.failed.length > 0) {
      showToast(`Restored ${res.restored} item(s), ${res.failed.length} failed`, "warning");
    } else {
      showToast(`Restored ${res.restored} item(s) to original paths`, "success");
    }
    await loadHistory();
    await refreshScan();
  } catch (err) {
    showToast(String(err), "error");
  }
}

// ── Rules View ───────────────────────────────────────────────────────────────
function renderRules() {
  if (!state.config) return;
  const enabledCount = state.config.categories.filter((c) => c.enabled).length;
  $("badge-rules").textContent = String(enabledCount);

  const grid = $("rules-grid");
  grid.innerHTML = state.config.categories
    .map(
      (cat) => `
    <div class="rule-card ${cat.enabled ? "" : "disabled"}">
      <div class="rule-head">
        <span class="cat-dot" style="background:${escapeHtml(cat.color)};width:12px;height:12px;"></span>
        <span class="rule-title">${escapeHtml(cat.name)}</span>
        <label class="switch small">
          <input type="checkbox" class="rule-toggle" data-id="${escapeHtml(cat.id)}" ${cat.enabled ? "checked" : ""} />
          <span class="slider"></span>
        </label>
      </div>
      <div class="ext-chips">
        ${cat.extensions.map((e) => `<span class="ext-chip">${escapeHtml(e)}</span>`).join("")}
      </div>
      <div class="rule-actions">
        <button class="btn btn-ghost rule-edit" data-id="${escapeHtml(cat.id)}" style="height:30px;padding:0 10px;">Edit</button>
        <button class="btn btn-ghost rule-del" data-id="${escapeHtml(cat.id)}" style="height:30px;padding:0 10px;color:var(--danger);">Delete</button>
      </div>
    </div>`
    )
    .join("");

  grid.querySelectorAll(".rule-toggle").forEach((t) => {
    t.addEventListener("change", async () => {
      const updated = state.config.categories.map((c) =>
        c.id === t.dataset.id ? { ...c, enabled: t.checked } : c
      );
      if (await saveConfigPatch({ categories: updated })) refreshScan();
    });
  });

  grid.querySelectorAll(".rule-edit").forEach((btn) => {
    btn.addEventListener("click", () => {
      const cat = state.config.categories.find((c) => c.id === btn.dataset.id);
      if (cat) openCategoryModal(cat);
    });
  });

  grid.querySelectorAll(".rule-del").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const updated = state.config.categories.filter((c) => c.id !== btn.dataset.id);
      if (await saveConfigPatch({ categories: updated })) {
        showToast("Category removed", "info");
        refreshScan();
      }
    });
  });

  $("rule-move-folders").checked = state.config.move_folders;
  $("rule-skip-hidden").checked = state.config.skip_hidden;
  $("input-ignored-exts").value = state.config.ignored_extensions.join(", ");
}

function openCategoryModal(cat = null) {
  state.editingCategoryId = cat ? cat.id : null;
  $("modal-title").textContent = cat ? "Edit Category" : "New Category";
  $("modal-cat-name").value = cat ? cat.name : "";
  $("modal-cat-color").value = cat ? cat.color : "#215E61";
  $("modal-cat-color-hex").textContent = cat ? cat.color : "#215E61";
  $("modal-cat-exts").value = cat ? cat.extensions.join(", ") : "";
  $("category-modal").classList.remove("hidden");
  $("modal-cat-name").focus();
}

function closeCategoryModal() {
  $("category-modal").classList.add("hidden");
}

async function saveCategoryModal() {
  const name = $("modal-cat-name").value.trim();
  const color = $("modal-cat-color").value;
  const exts = $("modal-cat-exts")
    .value.split(",")
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean)
    .map((s) => (s.startsWith(".") ? s : `.${s}`));

  if (!name) {
    showToast("Please enter a category name.", "warning");
    return;
  }

  let nextCategories;
  if (state.editingCategoryId) {
    nextCategories = state.config.categories.map((c) =>
      c.id === state.editingCategoryId ? { ...c, name, color, extensions: exts } : c
    );
  } else {
    const id = `cat_${Date.now()}`;
    nextCategories = [
      ...state.config.categories,
      { id, name, icon: "folder", color, extensions: exts, enabled: true },
    ];
  }

  if (await saveConfigPatch({ categories: nextCategories })) {
    closeCategoryModal();
    showToast(`Saved category "${name}"`, "success");
    refreshScan();
  }
}

// ── History View ─────────────────────────────────────────────────────────────
async function loadHistory() {
  try {
    state.history = await invoke("get_history");
    $("badge-history").textContent = String(state.history.length);

    const lastUndoable = state.history.find((s) => !s.undone && s.records.length > 0);
    $("btn-undo-last").disabled = !lastUndoable;
    $("btn-undo-last").dataset.sessionId = lastUndoable ? lastUndoable.id : "";

    const list = $("history-list");
    if (state.history.length === 0) {
      list.innerHTML = "";
      $("history-empty").classList.remove("hidden");
      return;
    }

    $("history-empty").classList.add("hidden");
    list.innerHTML = state.history
      .map((s) => {
        const dt = new Date(s.timestamp).toLocaleString();
        return `
        <div class="history-card">
          <div class="history-top">
            <div class="history-meta">
              <strong>${escapeHtml(dt)}</strong>
              <span class="trigger-pill">${escapeHtml(s.trigger)}</span>
              <span class="meta-text">${s.records.length} moved</span>
              ${s.undone ? `<span class="undone-pill">Undone</span>` : ""}
            </div>
            <div>
              ${
                !s.undone && s.records.length > 0
                  ? `<button class="btn btn-outline btn-undo-session" data-id="${escapeHtml(s.id)}" style="height:32px;">Undo Session</button>`
                  : ""
              }
            </div>
          </div>
          <div class="history-items">
            ${s.records
              .slice(0, 40)
              .map(
                (r) => `
              <div class="history-item-row">
                <span>${escapeHtml(r.name)} <span class="meta-text">→ ${escapeHtml(r.category)}/</span></span>
                <button class="row-icon-btn" data-reveal="${escapeHtml(s.undone ? r.from : r.to)}" title="Reveal in Explorer">
                  <span class="btn-icon" data-icon="external-link"></span>
                </button>
              </div>`
              )
              .join("")}
            ${s.records.length > 40 ? `<div class="meta-text">…and ${s.records.length - 40} more item(s)</div>` : ""}
          </div>
        </div>`;
      })
      .join("");
    hydrateIcons(list);

    list.querySelectorAll(".btn-undo-session").forEach((btn) => {
      btn.addEventListener("click", () => handleUndo(btn.dataset.id));
    });
    list.querySelectorAll("[data-reveal]").forEach((btn) => {
      btn.addEventListener("click", () => {
        invoke("open_in_explorer", { path: btn.dataset.reveal }).catch((e) =>
          showToast(String(e), "warning")
        );
      });
    });
  } catch (err) {
    showToast(String(err), "error");
  }
}

// ── Settings & Watcher ───────────────────────────────────────────────────────
function renderSettings() {
  if (!state.config) return;
  $("input-target-folder").value = state.config.target_folder;
  $("set-auto-watch").checked = state.config.auto_watch;
  $("sidebar-watch-toggle").checked = state.config.auto_watch;
  $("set-debounce").value = state.config.watch_debounce_ms;
  $("debounce-label").textContent = `${(state.config.watch_debounce_ms / 1000).toFixed(1)}s`;
  $("set-minimize-tray").checked = state.config.minimize_to_tray;
  $("set-run-startup").checked = state.config.run_on_startup;
  $("set-startup-mode").value = state.config.startup_mode || "tray";
  applyTheme(state.config.theme || "system");
}

function renderWatcherStatus(status) {
  const dot = $("watcher-dot");
  const sub = $("watcher-subtext");
  dot.classList.toggle("active", status.active);
  $("sidebar-watch-toggle").checked = status.active;
  $("set-auto-watch").checked = status.active;
  sub.textContent = status.active ? "Watching in real time" : "Paused · Manual mode";
}

async function handleToggleWatcher(enable) {
  try {
    const status = await invoke("toggle_watcher", { enable });
    state.config.auto_watch = status.active;
    renderWatcherStatus(status);
    showToast(status.active ? "Auto-Watch enabled" : "Auto-Watch paused", "info");
  } catch (err) {
    showToast(String(err), "error");
    renderWatcherStatus({ active: false, path: null });
  }
}

// ── Bootstrap ────────────────────────────────────────────────────────────────
async function init() {
  hydrateIcons();

  // Navigation
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  // Dashboard controls
  $("btn-refresh").addEventListener("click", refreshScan);
  $("btn-organize").addEventListener("click", handleOrganize);
  $("btn-undo-last").addEventListener("click", () => {
    const id = $("btn-undo-last").dataset.sessionId;
    if (id) handleUndo(id);
  });

  $("btn-browse").addEventListener("click", async () => {
    const picked = await invoke("pick_folder", { current: state.config?.target_folder });
    if (picked) {
      $("input-target-folder").value = picked;
      if (await saveConfigPatch({ target_folder: picked })) refreshScan();
    }
  });

  $("btn-open-target").addEventListener("click", () => {
    if (state.config?.target_folder) {
      invoke("open_in_explorer", { path: state.config.target_folder }).catch((e) =>
        showToast(String(e), "error")
      );
    }
  });

  // Debounced manual folder path typing (never writes JSON on every keystroke!)
  let folderTimer = null;
  $("input-target-folder").addEventListener("input", (e) => {
    clearTimeout(folderTimer);
    folderTimer = setTimeout(async () => {
      if (await saveConfigPatch({ target_folder: e.target.value.trim() })) {
        refreshScan();
      }
    }, 550);
  });

  $("chk-select-all").addEventListener("change", (e) => {
    if (!state.preview) return;
    if (e.target.checked) {
      state.selectedPaths = new Set(state.preview.items.map((i) => i.source_path));
    } else {
      state.selectedPaths.clear();
    }
    renderDashboard();
  });

  $("input-search-preview").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    renderDashboard();
  });

  $("btn-clear-filter").addEventListener("click", () => {
    state.categoryFilter = null;
    renderDashboard();
  });

  $("btn-toggle-skipped").addEventListener("click", () => {
    $("skipped-drawer").classList.toggle("hidden");
  });

  // Rules controls
  $("btn-add-category").addEventListener("click", () => openCategoryModal(null));
  $("btn-modal-close").addEventListener("click", closeCategoryModal);
  $("btn-modal-cancel").addEventListener("click", closeCategoryModal);
  $("btn-modal-save").addEventListener("click", saveCategoryModal);
  $("modal-cat-color").addEventListener("input", (e) => {
    $("modal-cat-color-hex").textContent = e.target.value.toUpperCase();
  });

  $("btn-reset-rules").addEventListener("click", async () => {
    const defaults = await invoke("get_default_categories");
    if (await saveConfigPatch({ categories: defaults })) {
      showToast("Categories reset to defaults", "info");
      refreshScan();
    }
  });

  $("rule-move-folders").addEventListener("change", async (e) => {
    if (await saveConfigPatch({ move_folders: e.target.checked })) refreshScan();
  });
  $("rule-skip-hidden").addEventListener("change", async (e) => {
    if (await saveConfigPatch({ skip_hidden: e.target.checked })) refreshScan();
  });
  $("btn-save-ignored").addEventListener("click", async () => {
    const list = $("input-ignored-exts")
      .value.split(",")
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean)
      .map((s) => (s.startsWith(".") ? s : `.${s}`));
    if (await saveConfigPatch({ ignored_extensions: list })) {
      showToast("Ignored extensions saved", "success");
      refreshScan();
    }
  });

  // History controls
  $("btn-clear-history").addEventListener("click", async () => {
    await invoke("wipe_history");
    showToast("History cleared", "info");
    loadHistory();
  });

  // Settings & Watcher controls
  $("sidebar-watch-toggle").addEventListener("change", (e) => handleToggleWatcher(e.target.checked));
  $("set-auto-watch").addEventListener("change", (e) => handleToggleWatcher(e.target.checked));
  $("set-debounce").addEventListener("input", (e) => {
    $("debounce-label").textContent = `${(Number(e.target.value) / 1000).toFixed(1)}s`;
  });
  $("set-debounce").addEventListener("change", (e) => {
    saveConfigPatch({ watch_debounce_ms: Number(e.target.value) });
  });
  $("set-minimize-tray").addEventListener("change", (e) => {
    saveConfigPatch({ minimize_to_tray: e.target.checked });
  });
  $("set-run-startup").addEventListener("change", (e) => {
    saveConfigPatch({ run_on_startup: e.target.checked });
  });
  $("set-startup-mode").addEventListener("change", (e) => {
    saveConfigPatch({ startup_mode: e.target.value });
  });
  document.querySelectorAll("#theme-segmented button").forEach((btn) => {
    btn.addEventListener("click", () => {
      saveConfigPatch({ theme: btn.dataset.themeOpt });
    });
  });

  // Backend events
  await listen("organize-progress", (event) => {
    const { current, total, current_item } = event.payload;
    const pct = total > 0 ? Math.round((current / total) * 100) : 100;
    $("progress-fill").style.width = `${pct}%`;
    $("progress-text").textContent = `Moving: ${current_item}`;
    $("progress-count").textContent = `${current} / ${total}`;
  });

  await listen("watcher-status", (event) => renderWatcherStatus(event.payload));

  await listen("watcher-organized", (event) => {
    const count = event.payload?.records?.length || 0;
    if (count > 0) {
      showToast(`Auto-Watch organized ${count} new item(s)`, "success");
      loadHistory();
      refreshScan();
    }
  });

  // Load initial state
  state.config = await invoke("get_config");
  renderSettings();
  renderRules();
  const wStatus = await invoke("get_watcher_status");
  renderWatcherStatus(wStatus);
  await loadHistory();
  await refreshScan();
}

window.addEventListener("DOMContentLoaded", init);
