const TAG_REGEX = /^[a-z0-9][a-z0-9-]{0,28}[a-z0-9]$|^[a-z0-9]{2}$/;

const savedToken = localStorage.getItem("kb_auth_token") || "";
const savedEmail = localStorage.getItem("kb_auth_email") || "";
const initialRole =
  localStorage.getItem("kb_role") === "editor" && savedToken ? "editor" : "reader";

const state = {
  role: initialRole,
  authToken: savedToken,
  authEmail: savedEmail,
  statusFilter: "published",
  searchQuery: "",
  selectedTag: "",
  articles: [],
  tags: [],
  selectedArticleId: null,
  editingArticleId: null,
};

// DOM Elements
const roleReaderBtn = document.getElementById("roleReaderBtn");
const roleEditorBtn = document.getElementById("roleEditorBtn");
const editorSessionBadge = document.getElementById("editorSessionBadge");
const signOutBtn = document.getElementById("signOutBtn");
const newArticleBtn = document.getElementById("newArticleBtn");
const resetSeedBtn = document.getElementById("resetSeedBtn");
const searchInput = document.getElementById("searchInput");
const clearSearchBtn = document.getElementById("clearSearchBtn");
const statusTabs = document.getElementById("statusTabs");
const readerBadge = document.getElementById("readerBadge");
const tagFiltersEl = document.getElementById("tagFilters");
const resultsHeading = document.getElementById("resultsHeading");
const resultsCount = document.getElementById("resultsCount");
const articleListEl = document.getElementById("articleList");
const articleDetailEl = document.getElementById("articleDetail");
const bannerAlert = document.getElementById("bannerAlert");
const toastEl = document.getElementById("toast");

// Article Modal Elements
const articleModal = document.getElementById("articleModal");
const modalTitle = document.getElementById("modalTitle");
const closeModalBtn = document.getElementById("closeModalBtn");
const cancelModalBtn = document.getElementById("cancelModalBtn");
const articleForm = document.getElementById("articleForm");
const formServerError = document.getElementById("formServerError");
const fieldTitle = document.getElementById("fieldTitle");
const fieldAuthor = document.getElementById("fieldAuthor");
const fieldStatus = document.getElementById("fieldStatus");
const fieldTags = document.getElementById("fieldTags");
const fieldSummary = document.getElementById("fieldSummary");
const fieldContent = document.getElementById("fieldContent");
const tagPreviewEl = document.getElementById("tagPreview");

// Login Modal Elements
const loginModal = document.getElementById("loginModal");
const loginForm = document.getElementById("loginForm");
const loginEmail = document.getElementById("loginEmail");
const loginPassword = document.getElementById("loginPassword");
const loginError = document.getElementById("loginError");
const closeLoginModalBtn = document.getElementById("closeLoginModalBtn");
const cancelLoginBtn = document.getElementById("cancelLoginBtn");

let searchTimer = null;
let toastTimer = null;

function showToast(message) {
  toastEl.textContent = message;
  toastEl.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toastEl.classList.add("hidden");
  }, 3000);
}

function showBanner(message) {
  bannerAlert.textContent = message;
  bannerAlert.className = "alert alert-error";
}

function clearBanner() {
  bannerAlert.className = "alert hidden";
  bannerAlert.textContent = "";
}

function clearAuthSession() {
  state.authToken = "";
  state.authEmail = "";
  state.role = "reader";
  localStorage.removeItem("kb_auth_token");
  localStorage.removeItem("kb_auth_email");
  localStorage.setItem("kb_role", "reader");
}

async function apiFetch(url, options = {}) {
  const headers = {
    "X-User-Role": state.role,
    ...(options.headers || {}),
  };
  if (state.authToken && !headers["Authorization"]) {
    headers["Authorization"] = `Bearer ${state.authToken}`;
  }
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(url, { ...options, headers });
  if (response.status === 204) {
    return null;
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    if (response.status === 401 && url !== "/api/auth/login") {
      clearAuthSession();
      syncRoleUI();
    }
    const err = new Error(
      typeof data?.detail === "string"
        ? data.detail
        : "Request failed. Please check your input."
    );
    err.status = response.status;
    err.data = data;
    throw err;
  }
  return data;
}

function syncRoleUI() {
  const isEditor = state.role === "editor" && Boolean(state.authToken);
  roleReaderBtn.classList.toggle("active", !isEditor);
  roleEditorBtn.classList.toggle("active", isEditor);

  newArticleBtn.classList.toggle("hidden", !isEditor);
  resetSeedBtn.classList.toggle("hidden", !isEditor);
  statusTabs.classList.toggle("hidden", !isEditor);
  readerBadge.classList.toggle("hidden", isEditor);
  signOutBtn.classList.toggle("hidden", !isEditor);
  editorSessionBadge.classList.toggle("hidden", !isEditor);
  if (isEditor) {
    editorSessionBadge.textContent = state.authEmail
      ? `Editor: ${state.authEmail}`
      : "Editor signed in";
  }

  if (!isEditor && state.statusFilter !== "published") {
    state.statusFilter = "published";
  }

  document.querySelectorAll(".status-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.status === state.statusFilter);
  });

  const headingMap = {
    published: "Published Articles",
    draft: "Draft Articles",
    all: "All Articles",
  };
  resultsHeading.textContent = headingMap[state.statusFilter] || "Articles";
}

async function loadTagsAndArticles() {
  clearBanner();
  try {
    const params = new URLSearchParams({
      status: state.statusFilter,
    });
    if (state.searchQuery.trim()) {
      params.set("q", state.searchQuery.trim());
    }
    if (state.selectedTag) {
      params.set("tag", state.selectedTag);
    }

    const [tags, articles] = await Promise.all([
      apiFetch(`/api/tags?status=${encodeURIComponent(state.statusFilter)}`),
      apiFetch(`/api/articles?${params.toString()}`),
    ]);

    state.tags = tags;
    state.articles = articles;

    if (
      state.selectedArticleId &&
      !articles.some((a) => a.id === state.selectedArticleId)
    ) {
      state.selectedArticleId = articles.length > 0 ? articles[0].id : null;
    } else if (!state.selectedArticleId && articles.length > 0) {
      state.selectedArticleId = articles[0].id;
    }

    renderTags();
    renderArticleList();
    renderArticleDetail();
  } catch (err) {
    showBanner(err.message);
    if (err.status === 401) {
      openLoginModal();
    }
  }
}

function renderTags() {
  tagFiltersEl.innerHTML = "";

  const allChip = document.createElement("button");
  allChip.type = "button";
  allChip.className = `tag-chip ${state.selectedTag === "" ? "active" : ""}`;
  allChip.textContent = "All tags";
  allChip.addEventListener("click", () => {
    state.selectedTag = "";
    loadTagsAndArticles();
  });
  tagFiltersEl.appendChild(allChip);

  state.tags.forEach((t) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = `tag-chip ${state.selectedTag === t.name ? "active" : ""}`;
    chip.textContent = `#${t.name} (${t.count})`;
    chip.addEventListener("click", () => {
      state.selectedTag = state.selectedTag === t.name ? "" : t.name;
      loadTagsAndArticles();
    });
    tagFiltersEl.appendChild(chip);
  });
}

function formatDate(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return iso;
  }
}

function renderArticleList() {
  resultsCount.textContent = String(state.articles.length);
  articleListEl.innerHTML = "";

  if (state.articles.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";

    const hasFilters = Boolean(state.searchQuery.trim() || state.selectedTag);
    const title = document.createElement("h3");
    title.textContent = hasFilters
      ? "No matching articles found"
      : "No articles in this view yet";

    const desc = document.createElement("p");
    desc.textContent = hasFilters
      ? "Try clearing your search query or selecting a different tag."
      : state.role === "editor"
      ? "Create a new tagged article or restore the sample dataset."
      : "No published articles are currently available.";

    empty.appendChild(title);
    empty.appendChild(desc);

    const actions = document.createElement("div");
    actions.className = "empty-state-actions";

    if (hasFilters) {
      const clearBtn = document.createElement("button");
      clearBtn.type = "button";
      clearBtn.className = "btn btn-secondary btn-sm";
      clearBtn.textContent = "Clear Filters";
      clearBtn.addEventListener("click", () => {
        state.searchQuery = "";
        state.selectedTag = "";
        searchInput.value = "";
        clearSearchBtn.classList.add("hidden");
        loadTagsAndArticles();
      });
      actions.appendChild(clearBtn);
    } else if (state.role === "editor") {
      const createBtn = document.createElement("button");
      createBtn.type = "button";
      createBtn.className = "btn btn-primary btn-sm";
      createBtn.textContent = "+ Create First Article";
      createBtn.addEventListener("click", () => openModal(null));
      actions.appendChild(createBtn);
    }

    if (actions.children.length > 0) {
      empty.appendChild(actions);
    }

    articleListEl.appendChild(empty);
    return;
  }

  state.articles.forEach((article) => {
    const card = document.createElement("article");
    card.className = `article-card ${
      article.id === state.selectedArticleId ? "selected" : ""
    }`;
    card.tabIndex = 0;
    card.addEventListener("click", () => {
      state.selectedArticleId = article.id;
      renderArticleList();
      renderArticleDetail();
    });
    card.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        state.selectedArticleId = article.id;
        renderArticleList();
        renderArticleDetail();
      }
    });

    const top = document.createElement("div");
    top.className = "card-top";

    const h3 = document.createElement("h3");
    h3.className = "card-title";
    h3.textContent = article.title;

    const badge = document.createElement("span");
    badge.className = `status-badge status-${article.status}`;
    badge.textContent = article.status;

    top.appendChild(h3);
    top.appendChild(badge);
    card.appendChild(top);

    const trimmedSummary = (article.summary || "").trim();
    if (trimmedSummary) {
      const summary = document.createElement("p");
      summary.className = "card-summary";
      summary.textContent = trimmedSummary;
      card.appendChild(summary);
    }

    const meta = document.createElement("div");
    meta.className = "card-meta";

    const tagsWrap = document.createElement("div");
    tagsWrap.className = "card-tags";
    (article.tags || []).forEach((tag) => {
      const pill = document.createElement("span");
      pill.className = "tag-pill";
      pill.textContent = `#${tag}`;
      tagsWrap.appendChild(pill);
    });

    const authorDate = document.createElement("span");
    const dateStr = formatDate(article.updated_at || article.created_at);
    authorDate.textContent = dateStr
      ? `${article.author_name} • ${dateStr}`
      : article.author_name;

    meta.appendChild(tagsWrap);
    meta.appendChild(authorDate);
    card.appendChild(meta);
    articleListEl.appendChild(card);
  });
}

function appendInlineFormattedText(parent, text) {
  const parts = text.split(/(`[^`]+`)/g);
  parts.forEach((part) => {
    if (part.startsWith("`") && part.endsWith("`") && part.length >= 2) {
      const code = document.createElement("code");
      code.textContent = part.slice(1, -1);
      parent.appendChild(code);
    } else {
      parent.appendChild(document.createTextNode(part));
    }
  });
}

function renderSafeContent(container, rawContent) {
  container.innerHTML = "";
  const lines = (rawContent || "").split(/\r?\n/);
  let currentList = null;

  const flushList = () => {
    if (currentList) {
      container.appendChild(currentList);
      currentList = null;
    }
  };

  lines.forEach((line) => {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
      return;
    }
    if (trimmed.startsWith("### ")) {
      flushList();
      const h3 = document.createElement("h3");
      appendInlineFormattedText(h3, trimmed.slice(4));
      container.appendChild(h3);
    } else if (trimmed.startsWith("## ")) {
      flushList();
      const h2 = document.createElement("h2");
      appendInlineFormattedText(h2, trimmed.slice(3));
      container.appendChild(h2);
    } else if (trimmed.startsWith("# ")) {
      flushList();
      const h1 = document.createElement("h1");
      appendInlineFormattedText(h1, trimmed.slice(2));
      container.appendChild(h1);
    } else if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
      if (!currentList) {
        currentList = document.createElement("ul");
      }
      const li = document.createElement("li");
      appendInlineFormattedText(li, trimmed.slice(2));
      currentList.appendChild(li);
    } else {
      flushList();
      const p = document.createElement("p");
      appendInlineFormattedText(p, trimmed);
      container.appendChild(p);
    }
  });
  flushList();
}

function renderArticleDetail() {
  const article = state.articles.find((a) => a.id === state.selectedArticleId);
  if (!article) {
    articleDetailEl.className = "article-detail empty-detail";
    articleDetailEl.innerHTML = `
      <div class="empty-detail-inner">
        <h3>No article selected</h3>
        <p>Select an article from the list or adjust your filters to view published content.</p>
      </div>
    `;
    return;
  }

  articleDetailEl.className = "article-detail";
  articleDetailEl.innerHTML = "";

  const header = document.createElement("div");
  header.className = "detail-header";

  const titleRow = document.createElement("div");
  titleRow.className = "detail-title-row";

  const h2 = document.createElement("h2");
  h2.textContent = article.title;

  const badge = document.createElement("span");
  badge.className = `status-badge status-${article.status}`;
  badge.textContent = article.status;

  titleRow.appendChild(h2);
  titleRow.appendChild(badge);
  header.appendChild(titleRow);

  const meta = document.createElement("div");
  meta.className = "detail-meta";
  meta.innerHTML = `
    <span>Author: <strong></strong></span>
    <span>Updated: ${formatDate(article.updated_at || article.created_at)}</span>
  `;
  meta.querySelector("strong").textContent = article.author_name;
  header.appendChild(meta);

  const tagsWrap = document.createElement("div");
  tagsWrap.className = "card-tags";
  tagsWrap.style.marginTop = "10px";
  (article.tags || []).forEach((tag) => {
    const pill = document.createElement("span");
    pill.className = "tag-pill";
    pill.textContent = `#${tag}`;
    tagsWrap.appendChild(pill);
  });
  header.appendChild(tagsWrap);

  if (state.role === "editor" && state.authToken) {
    const actions = document.createElement("div");
    actions.className = "detail-actions";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "btn btn-secondary btn-sm";
    editBtn.textContent = "Edit Article";
    editBtn.addEventListener("click", () => openModal(article));

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = "btn btn-secondary btn-sm";
    toggleBtn.textContent =
      article.status === "published" ? "Unpublish to Draft" : "Publish Article";
    toggleBtn.addEventListener("click", () => togglePublish(article));

    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "btn btn-danger btn-sm";
    deleteBtn.textContent = "Delete";
    deleteBtn.addEventListener("click", () => handleDelete(article));

    actions.appendChild(editBtn);
    actions.appendChild(toggleBtn);
    actions.appendChild(deleteBtn);
    header.appendChild(actions);
  }

  articleDetailEl.appendChild(header);

  const trimmedSummary = (article.summary || "").trim();
  if (trimmedSummary) {
    const summaryBox = document.createElement("div");
    summaryBox.className = "detail-summary";
    summaryBox.textContent = trimmedSummary;
    articleDetailEl.appendChild(summaryBox);
  }

  const contentBox = document.createElement("div");
  contentBox.className = "detail-content";
  renderSafeContent(contentBox, article.content);
  articleDetailEl.appendChild(contentBox);
}

function parseTagsInput(raw) {
  return raw
    .split(",")
    .map((t) => t.trim().toLowerCase())
    .filter((t) => t.length > 0);
}

function updateTagPreview() {
  tagPreviewEl.innerHTML = "";
  const tags = parseTagsInput(fieldTags.value);
  const unique = [...new Set(tags)];
  unique.forEach((tag) => {
    const pill = document.createElement("span");
    pill.className = "tag-pill";
    pill.textContent = `#${tag}`;
    tagPreviewEl.appendChild(pill);
  });
}

function clearFormErrors() {
  formServerError.classList.add("hidden");
  formServerError.textContent = "";
  ["errorTitle", "errorAuthor", "errorStatus", "errorTags", "errorSummary", "errorContent"].forEach(
    (id) => {
      document.getElementById(id).textContent = "";
    }
  );
}

function validateFormClient() {
  clearFormErrors();
  let valid = true;

  const title = fieldTitle.value.trim();
  const author = fieldAuthor.value.trim();
  const statusVal = fieldStatus.value;
  const tags = [...new Set(parseTagsInput(fieldTags.value))];
  const summary = fieldSummary.value.trim();
  const content = fieldContent.value.trim();

  if (title.length < 3 || title.length > 120) {
    document.getElementById("errorTitle").textContent =
      "Title must be between 3 and 120 characters.";
    valid = false;
  }

  if (author.length < 2 || author.length > 60) {
    document.getElementById("errorAuthor").textContent =
      "Author name must be between 2 and 60 characters.";
    valid = false;
  }

  if (statusVal !== "published" && statusVal !== "draft") {
    document.getElementById("errorStatus").textContent =
      "Status must be published or draft.";
    valid = false;
  }

  if (tags.length < 1 || tags.length > 8) {
    document.getElementById("errorTags").textContent =
      "Provide between 1 and 8 comma-separated tags.";
    valid = false;
  } else {
    const badTag = tags.find((t) => t.length < 2 || t.length > 30 || !TAG_REGEX.test(t));
    if (badTag) {
      document.getElementById("errorTags").textContent =
        `Invalid tag "${badTag}". Use 2–30 lowercase letters, numbers, or hyphens.`;
      valid = false;
    }
  }

  if (summary.length < 10 || summary.length > 300) {
    document.getElementById("errorSummary").textContent =
      "Summary must be between 10 and 300 characters.";
    valid = false;
  }

  if (content.length < 20 || content.length > 10000) {
    document.getElementById("errorContent").textContent =
      "Content must be between 20 and 10,000 characters.";
    valid = false;
  }

  return {
    valid,
    payload: {
      title,
      author_name: author,
      status: statusVal,
      tags,
      summary,
      content,
    },
  };
}

function openModal(article) {
  clearFormErrors();
  if (article) {
    state.editingArticleId = article.id;
    modalTitle.textContent = "Edit Article";
    fieldTitle.value = article.title;
    fieldAuthor.value = article.author_name;
    fieldStatus.value = article.status;
    fieldTags.value = (article.tags || []).join(", ");
    fieldSummary.value = article.summary || "";
    fieldContent.value = article.content;
  } else {
    state.editingArticleId = null;
    modalTitle.textContent = "Create New Article";
    articleForm.reset();
    fieldAuthor.value = state.authEmail || "Alex Rivera";
    fieldStatus.value = "published";
  }
  updateTagPreview();
  articleModal.classList.remove("hidden");
  fieldTitle.focus();
}

function closeModal() {
  articleModal.classList.add("hidden");
  state.editingArticleId = null;
}

function openLoginModal() {
  loginError.classList.add("hidden");
  loginError.textContent = "";
  loginForm.reset();
  loginModal.classList.remove("hidden");
  loginEmail.focus();
}

function closeLoginModal() {
  loginModal.classList.add("hidden");
}

async function togglePublish(article) {
  const nextStatus = article.status === "published" ? "draft" : "published";
  try {
    await apiFetch(`/api/articles/${article.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus }),
    });
    showToast(
      nextStatus === "published" ? "Article published." : "Article moved to drafts."
    );
    await loadTagsAndArticles();
  } catch (err) {
    showBanner(err.message);
  }
}

async function handleDelete(article) {
  if (!window.confirm(`Delete "${article.title}"? This cannot be undone.`)) {
    return;
  }
  try {
    await apiFetch(`/api/articles/${article.id}`, { method: "DELETE" });
    if (state.selectedArticleId === article.id) {
      state.selectedArticleId = null;
    }
    showToast("Article deleted.");
    await loadTagsAndArticles();
  } catch (err) {
    showBanner(err.message);
  }
}

// Event Listeners
roleReaderBtn.addEventListener("click", () => {
  state.role = "reader";
  localStorage.setItem("kb_role", "reader");
  syncRoleUI();
  loadTagsAndArticles();
});

roleEditorBtn.addEventListener("click", async () => {
  if (!state.authToken) {
    openLoginModal();
    return;
  }
  try {
    const session = await apiFetch("/api/auth/me");
    state.authEmail = session.email || state.authEmail;
    state.role = "editor";
    localStorage.setItem("kb_role", "editor");
    syncRoleUI();
    loadTagsAndArticles();
  } catch {
    openLoginModal();
  }
});

signOutBtn.addEventListener("click", () => {
  clearAuthSession();
  syncRoleUI();
  showToast("Signed out of Editor mode.");
  loadTagsAndArticles();
});

closeLoginModalBtn.addEventListener("click", closeLoginModal);
cancelLoginBtn.addEventListener("click", closeLoginModal);

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  loginError.classList.add("hidden");
  loginError.textContent = "";

  const email = loginEmail.value.trim();
  const password = loginPassword.value;
  if (!email || !password) {
    loginError.textContent = "Email and password are required.";
    loginError.classList.remove("hidden");
    return;
  }

  try {
    const res = await apiFetch("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    state.authToken = res.access_token;
    state.authEmail = res.user?.email || email;
    state.role = "editor";
    localStorage.setItem("kb_auth_token", state.authToken);
    localStorage.setItem("kb_auth_email", state.authEmail);
    localStorage.setItem("kb_role", "editor");

    closeLoginModal();
    syncRoleUI();
    showToast("Signed in as Editor.");
    await loadTagsAndArticles();
  } catch (err) {
    loginError.textContent = err.message;
    loginError.classList.remove("hidden");
  }
});

document.querySelectorAll(".status-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    state.statusFilter = tab.dataset.status;
    syncRoleUI();
    loadTagsAndArticles();
  });
});

searchInput.addEventListener("input", () => {
  state.searchQuery = searchInput.value;
  clearSearchBtn.classList.toggle("hidden", state.searchQuery.length === 0);
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => {
    loadTagsAndArticles();
  }, 180);
});

clearSearchBtn.addEventListener("click", () => {
  searchInput.value = "";
  state.searchQuery = "";
  clearSearchBtn.classList.add("hidden");
  loadTagsAndArticles();
});

newArticleBtn.addEventListener("click", () => openModal(null));
closeModalBtn.addEventListener("click", closeModal);
cancelModalBtn.addEventListener("click", closeModal);
fieldTags.addEventListener("input", updateTagPreview);

resetSeedBtn.addEventListener("click", async () => {
  if (!window.confirm("Reset knowledge base to the 6 sample synthetic articles?")) {
    return;
  }
  try {
    await apiFetch("/api/seed/reset", { method: "POST" });
    state.selectedTag = "";
    state.searchQuery = "";
    searchInput.value = "";
    clearSearchBtn.classList.add("hidden");
    showToast("Sample articles restored.");
    await loadTagsAndArticles();
  } catch (err) {
    showBanner(err.message);
  }
});

articleForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const { valid, payload } = validateFormClient();
  if (!valid) {
    return;
  }

  try {
    let saved;
    if (state.editingArticleId) {
      saved = await apiFetch(`/api/articles/${state.editingArticleId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      showToast("Article updated.");
    } else {
      saved = await apiFetch("/api/articles", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showToast("Article created.");
    }
    state.selectedArticleId = saved.id;
    if (saved.status !== state.statusFilter && state.statusFilter !== "all") {
      state.statusFilter = saved.status;
      syncRoleUI();
    }
    closeModal();
    await loadTagsAndArticles();
  } catch (err) {
    if (err.data && Array.isArray(err.data.detail)) {
      const msg = err.data.detail.map((d) => d.msg).join(" | ");
      formServerError.textContent = msg;
    } else {
      formServerError.textContent = err.message;
    }
    formServerError.classList.remove("hidden");
  }
});

// Initialize
syncRoleUI();
loadTagsAndArticles();
