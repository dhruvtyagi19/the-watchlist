const $ = (selector) => document.querySelector(selector);
const state = {
  catalog: new Map(), saved: new Set(), busySaves: new Set(), busyActivity: new Set(),
  view: "discover", type: "", home: null, profile: {}, status: {}, results: [],
  collection: null, lastSearch: null,
  request: null, sequence: 0, guideRequest: null, detailRequest: null, detailTrigger: null,
};
let toastTimer;

function element(tag, className = "", text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.classList.add("icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#icon-${name}`);
  svg.append(use);
  return svg;
}

async function api(path, { method = "GET", body, signal } = {}) {
  const options = { method, signal, headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  let data;
  try { data = await response.json(); } catch { data = {}; }
  if (!response.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "This request could not be completed. Please try again.";
    throw new Error(detail);
  }
  return data;
}

function notify(text) {
  clearTimeout(toastTimer);
  $("#toast").textContent = text;
  $("#toast").classList.add("visible");
  toastTimer = setTimeout(() => $("#toast").classList.remove("visible"), 3800);
}

function showError(text, retry) {
  const box = $("#app-error");
  box.replaceChildren(element("span", "", text));
  if (retry) {
    const actions = element("div", "error-actions");
    const button = element("button", "button button-outline", "Try again");
    button.addEventListener("click", retry);
    actions.append(button);
    box.append(actions);
  }
  box.hidden = false;
}

function posterPath(title) {
  const candidate = title.poster || `/static/art/${title.id}.svg`;
  return candidate.startsWith("/static/art/") && !candidate.includes("..") ? candidate : "/static/art/last-signal.svg";
}

function metadata(title) {
  const values = [title.year, title.type];
  if (title.type === "Series" && title.seasons) values.push(`${title.seasons} ${title.seasons === 1 ? "season" : "seasons"}`);
  else if (title.runtime_minutes) values.push(`${title.runtime_minutes} min`);
  return values.filter(Boolean).join(" · ");
}

function refreshSavedButtons() {
  $("#watchlist-count").textContent = state.saved.size;
  document.querySelectorAll("[data-save-id]").forEach((button) => {
    const saved = state.saved.has(button.dataset.saveId);
    const title = state.catalog.get(button.dataset.saveId);
    const text = saved ? "In my list" : "My list";
    button.classList.toggle("is-saved", saved);
    button.setAttribute("aria-pressed", String(saved));
    button.setAttribute("aria-label", `${saved ? "Remove" : "Save"} ${title?.title || "story"}${saved ? " from" : " to"} my list`);
    button.title = saved ? "Remove from my list" : "Save to my list";
    button.disabled = state.busySaves.has(button.dataset.saveId);
    button.replaceChildren(icon(saved ? "check" : "plus"));
    if (!button.classList.contains("save-button")) button.append(element("span", "", text));
  });
}

function saveButton(title, compact = true) {
  const button = element("button", compact ? "save-button" : "button button-light");
  button.type = "button";
  button.dataset.saveId = title.id;
  button.addEventListener("click", () => toggleSaved(title.id));
  return button;
}

async function toggleSaved(id) {
  if (state.busySaves.has(id)) return;
  const next = !state.saved.has(id);
  state.busySaves.add(id);
  refreshSavedButtons();
  try {
    const data = await api(`/api/watchlist/${encodeURIComponent(id)}`, { method: "PUT", body: { saved: next } });
    if (data.saved) state.saved.add(id); else state.saved.delete(id);
    notify(data.saved ? "A good story, saved for later." : "Removed from your list.");
    if (state.view === "watchlist") await loadView("watchlist", false);
  } catch (error) { notify(error.message); }
  finally { state.busySaves.delete(id); refreshSavedButtons(); }
}

function createCard(title, showMatch = false) {
  const card = element("article", "title-card");
  const poster = element("div", "poster-wrap");
  const open = element("button", "poster-open");
  open.type = "button";
  open.setAttribute("aria-label", `Explore ${title.title}`);
  const image = element("img");
  image.src = posterPath(title);
  image.alt = `Illustrated poster for ${title.title}`;
  image.width = 640; image.height = 960; image.loading = "lazy";
  open.append(image, element("span", "poster-cta", "Explore the story ↗"));
  open.addEventListener("click", () => openTitle(title.id, open));
  poster.append(open, saveButton(title));
  if (title.rating !== undefined) {
    const score = element("span", "demo-score");
    score.title = "Fictional demo score";
    score.append(element("span", "score-star", "✦"), document.createTextNode(String(title.rating)));
    poster.append(score);
  }
  if (!title.available) poster.append(element("span", "unavailable-badge", "Not available"));
  const copy = element("div", "card-copy");
  const name = element("button", "card-title", title.title);
  name.type = "button";
  name.addEventListener("click", () => openTitle(title.id, name));
  copy.append(name, element("p", "card-meta", metadata(title)), element("p", "card-genre", (title.genres || []).join(" / ")));
  if (showMatch && title.match_reason) copy.append(element("p", "card-match", title.match_reason));
  card.append(poster, copy);
  return card;
}

function renderCards(titles, container = $("#results"), showMatch = false) {
  container.replaceChildren(...titles.map((title) => createCard(title, showMatch)));
  refreshSavedButtons();
}

function setFeatured(title) {
  if (!title) return;
  $("#hero-title").textContent = title.title;
  $("#hero-meta").textContent = `${metadata(title)}  ·  ${(title.genres || []).join(" / ")}`;
  $("#hero-overview").textContent = title.overview;
  $("#hero-image").src = title.id === "last-signal" ? "/static/art/last-signal-hero.svg" : posterPath(title);
  $("#hero-save").dataset.saveId = title.id;
  $("#hero-save").onclick = () => toggleSaved(title.id);
  $("#hero-details").onclick = () => openTitle(title.id, $("#hero-details"));
  refreshSavedButtons();
}

function setNavigation(view) {
  state.view = view;
  document.querySelectorAll("[data-view]").forEach((button) => {
    const active = button.dataset.view === (view === "collection" ? "discover" : view);
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page"); else button.removeAttribute("aria-current");
  });
}

function resetGuide() {
  state.guideRequest?.abort();
  state.guideRequest = null;
  state.lastSearch = null;
  $("#guide-answer").replaceChildren();
  $("#guide-citations").replaceChildren();
  $("#guide-warning").textContent = "";
  $("#guide-kind").textContent = state.status.llm?.configured ? "STORY GUIDE" : "CATALOG GUIDE";
  $("#explain-button").disabled = true;
  $("#explain-button").replaceChildren(document.createTextNode("Explain these picks"), icon("spark"));
}

function beginRequest() {
  state.request?.abort();
  state.request = new AbortController();
  state.sequence += 1;
  resetGuide();
  $("#app-error").hidden = true;
  $("#empty-state").hidden = true;
  $("#message").textContent = "Finding your next story…";
  return { signal: state.request.signal, sequence: state.sequence };
}

function skeletons() {
  $("#browse-content").replaceChildren();
  $("#results").hidden = false;
  $("#results").setAttribute("aria-busy", "true");
  $("#results").replaceChildren(...Array.from({ length: 6 }, () => {
    const node = element("div", "skeleton-card"); node.setAttribute("aria-hidden", "true"); return node;
  }));
}

function emptyState(title, copy) {
  $("#empty-title").textContent = title;
  $("#empty-copy").textContent = copy;
  $("#empty-state").hidden = false;
}

function renderTrace(data = {}) {
  $("#search-method").textContent = data.method ? `Retrieval method: ${String(data.method).replaceAll("_", " ")}` : "";
  const entries = Array.isArray(data.trace) ? data.trace : [];
  $("#trace-list").replaceChildren(...entries.map((entry) => element("li", "", `${entry.stage || "Step"}: ${entry.detail || entry.status || "complete"}`)));
}

function renderHome() {
  setNavigation("discover");
  $("#hero").hidden = false;
  $("#results").hidden = true;
  $("#results").setAttribute("aria-busy", "false");
  $("#browse-content").hidden = false;
  $("#guide").hidden = true;
  $("#message").textContent = "";
  $("#view-heading").textContent = "A world of stories";
  $("#view-eyebrow").textContent = "YOUR NEXT GOOD FIND";
  $("#view-description").textContent = "A few favorites from our fictional collection.";
  const visibleCount = [...state.catalog.values()].filter((title) => title.available || !state.profile.hide_unavailable).length;
  $("#result-count").textContent = `${visibleCount} stories to discover`;
  const sections = state.home?.sections || [
    { id: "collection", title: "Find your next favorite", description: "New worlds, familiar feelings.", results: [...state.catalog.values()].slice(0, 6) },
    { id: "more", title: "A little more to get lost in", description: "There is always another story.", results: [...state.catalog.values()].slice(6) },
  ];
  const rails = sections.filter((section) => section.results?.length).map((section) => {
    const rail = element("section", "rail-section");
    const heading = element("div", "rail-heading");
    const copy = element("div");
    copy.append(element("h3", "", section.title));
    if (section.description) copy.append(element("p", "", section.description));
    const all = element("button", "rail-link", "Explore all");
    all.append(icon("chevron"));
    all.addEventListener("click", () => {
      resetFilters();
      if (section.id === "for-you") loadView("recommendations");
      else { state.collection = section; loadView("collection"); }
    });
    heading.append(copy, all);
    const grid = element("div", "rail-grid");
    renderCards(section.results.slice(0, 6), grid);
    rail.append(heading, grid);
    return rail;
  });
  $("#browse-content").replaceChildren(...rails);
  setFeatured(state.home?.featured || state.catalog.get("last-signal") || [...state.catalog.values()][0]);
  renderTrace({ method: "Curated catalog collection", trace: [{ stage: "Catalog", detail: `${state.catalog.size} fictional records loaded locally.` }] });
  refreshSavedButtons();
}

function filters() {
  return { genre: $("#genre-filter").value, type: state.type, available: $("#available-filter").checked ? true : null };
}

function resetFilters() {
  $("#query").value = "";
  $("#genre-filter").value = "";
  $("#sort-filter").value = "relevance";
  $("#available-filter").checked = Boolean(state.profile.hide_unavailable);
  state.type = "";
  document.querySelectorAll("[data-type]").forEach((tab) => {
    const selected = tab.dataset.type === "";
    tab.classList.toggle("selected", selected);
    tab.setAttribute("aria-pressed", String(selected));
  });
}

function refreshCurrentView() {
  if (state.view === "discover") return performSearch();
  return loadView(state.view, false);
}

async function performSearch(forceList = false) {
  const query = $("#query").value.trim();
  const filter = filters();
  const sort = $("#sort-filter").value;
  const mode = $("#retrieval-mode").value;
  const defaultAvailability = state.profile.hide_unavailable ? true : null;
  const active = Boolean(query || filter.genre || filter.type || filter.available !== defaultAvailability || sort !== "relevance" || forceList);
  const { signal, sequence } = beginRequest();
  setNavigation("discover");
  if (!active) {
    try {
      const home = await api("/api/home", { signal });
      if (sequence === state.sequence) { state.home = home; renderHome(); }
    } catch (error) {
      if (error.name !== "AbortError" && sequence === state.sequence) showError(error.message, () => performSearch());
    }
    return;
  }
  $("#hero").hidden = true;
  $("#browse-content").hidden = true;
  $("#guide").hidden = !query;
  $("#view-eyebrow").textContent = query ? "FOLLOW YOUR CURIOSITY" : "THE COMPLETE COLLECTION";
  $("#view-heading").textContent = query ? `Stories for “${query}”` : "Explore every story";
  $("#view-description").textContent = "A collection of fictional films and series, matched to your search.";
  skeletons();
  const params = new URLSearchParams({ q: query, genre: filter.genre, type: filter.type, sort, mode, limit: "50" });
  if (filter.available !== null) params.set("available", "true");
  try {
    const data = await api(`/api/search?${params}`, { signal });
    if (sequence !== state.sequence) return;
    state.results = data.results || [];
    state.lastSearch = { query, ...filter, mode, sort };
    $("#explain-button").disabled = !query;
    renderCards(state.results, $("#results"), Boolean(query));
    $("#result-count").textContent = `${data.count ?? state.results.length} ${(data.count ?? state.results.length) === 1 ? "story" : "stories"}`;
    $("#message").textContent = (data.warnings || []).join(" ");
    if (!state.results.length) emptyState("Not quite the story you had in mind?", "Try a different theme, fewer filters, or another spelling. This is a small fictional collection.");
    renderTrace(data);
  } catch (error) {
    if (error.name === "AbortError" || sequence !== state.sequence) return;
    $("#results").replaceChildren();
    $("#message").textContent = "";
    showError(error.message, () => performSearch(forceList));
  } finally {
    if (sequence === state.sequence) $("#results").setAttribute("aria-busy", "false");
  }
}

async function loadView(view, scroll = true) {
  if (view === "discover") {
    resetFilters();
    await performSearch();
    return;
  }
  $("#query").value = "";
  const filter = filters();
  const sort = $("#sort-filter").value;
  const collection = view === "collection" ? state.collection : null;
  const { signal, sequence } = beginRequest();
  setNavigation(view);
  $("#hero").hidden = true;
  $("#browse-content").hidden = true;
  $("#guide").hidden = true;
  $("#view-eyebrow").textContent = collection ? "THE WATCHLIST COLLECTION" : view === "watchlist" ? "SAVED FOR ANOTHER NIGHT" : "FOLLOW YOUR TASTE";
  $("#view-heading").textContent = collection?.title || (view === "watchlist" ? "Your list. Your next escape." : "A few stories for you.");
  $("#view-description").textContent = collection?.description || (view === "watchlist" ? "The ones you want to come back to." : "Inspired by your favorite genres, saved stories, and recent activity.");
  skeletons();
  if (scroll) $("#catalog-section").scrollIntoView({ behavior: "smooth", block: "start" });
  try {
    const data = collection ? { results: collection.results } : await api(view === "watchlist" ? "/api/watchlist" : "/api/recommendations", { signal });
    if (sequence !== state.sequence) return;
    state.results = (data.results || []).filter((title) => (!filter.genre || title.genres.includes(filter.genre))
      && (!filter.type || title.type === filter.type) && (filter.available === null || title.available));
    if (sort === "year") state.results.sort((a, b) => b.year - a.year || b.rating - a.rating);
    if (sort === "rating") state.results.sort((a, b) => b.rating - a.rating || b.year - a.year);
    renderCards(state.results, $("#results"), view === "recommendations");
    $("#result-count").textContent = `${state.results.length} ${state.results.length === 1 ? "story" : "stories"}`;
    $("#message").textContent = "";
    if (!state.results.length) emptyState("No stories with these filters yet.", view === "watchlist" ? "Try fewer filters or save another story to your list." : "Try fewer filters or explore another part of the collection.");
    renderTrace({ method: collection ? "Curated catalog collection" : view === "watchlist" ? "Saved catalog entries" : "Local preference ranking", trace: data.trace || [] });
  } catch (error) {
    if (error.name === "AbortError" || sequence !== state.sequence) return;
    $("#results").replaceChildren();
    $("#message").textContent = "";
    showError(error.message, () => loadView(view, false));
  } finally { if (sequence === state.sequence) $("#results").setAttribute("aria-busy", "false"); }
}

async function explainPicks() {
  const search = state.lastSearch;
  if (!search?.query) { notify("Run a search for a theme or mood first."); $("#query").focus(); return; }
  state.guideRequest?.abort();
  const controller = new AbortController();
  state.guideRequest = controller;
  const button = $("#explain-button");
  button.disabled = true;
  button.textContent = "Finding the connection…";
  $("#guide-answer").textContent = "";
  $("#guide-citations").replaceChildren();
  $("#guide-warning").textContent = "";
  try {
    const data = await api("/api/ask", { method: "POST", body: { ...search, engine: $("#pipeline-engine").value }, signal: controller.signal });
    if (controller !== state.guideRequest) return;
    $("#guide-kind").textContent = ["openai", "openrouter"].includes(data.generated_by) ? "AI GUIDE · GROUNDED IN THE CATALOG" : "CATALOG GUIDE · FROM YOUR MATCHES";
    $("#guide-answer").textContent = data.answer || "No matching story was found in the current collection.";
    $("#guide-citations").replaceChildren(...(data.citations || []).filter((citation) => state.catalog.has(citation.id)).map((citation) => {
      const link = element("button", "citation", citation.title || state.catalog.get(citation.id).title);
      link.append(icon("arrow"));
      link.addEventListener("click", () => openTitle(citation.id, link));
      return link;
    }));
    $("#guide-warning").textContent = (data.warnings || []).join(" ");
    renderTrace(data);
  } catch (error) {
    if (error.name !== "AbortError" && controller === state.guideRequest) $("#guide-warning").textContent = error.message;
  } finally {
    if (controller === state.guideRequest) {
      button.disabled = false;
      button.replaceChildren(document.createTextNode("Explain these picks"), icon("spark"));
    }
  }
}

async function recordActivity(id, action, button) {
  const key = `${id}:${action}`;
  if (state.busyActivity.has(key)) return;
  state.busyActivity.add(key);
  if (button) button.disabled = true;
  try {
    await api("/api/activity", { method: "POST", body: { title_id: id, action } });
    if (action !== "view") notify(action === "like" ? "Noted. More stories like this." : action === "dislike" ? "Noted. We’ll look in another direction." : "Marked as watched. Onto the next story.");
    if (action !== "view" && state.view === "recommendations") await refreshCurrentView();
  } catch (error) { if (action !== "view") notify(error.message); }
  finally { state.busyActivity.delete(key); if (button) button.disabled = false; }
}

function detailFact(label, value) {
  const row = element("div");
  row.append(element("dt", "", label), element("dd", "", value));
  return row;
}

function renderDetail(data) {
  const title = data.title;
  const main = element("div", "detail-main");
  const image = element("img", "detail-poster"); image.src = posterPath(title); image.alt = `Illustrated poster for ${title.title}`;
  const body = element("div", "detail-body");
  const heading = element("h2", "", title.title); heading.id = "detail-title"; heading.tabIndex = -1;
  body.append(element("p", "eyebrow muted-eyebrow", "THE WATCHLIST COLLECTION"), heading, element("p", "detail-meta", metadata(title)), element("p", "detail-overview", title.overview));
  const genres = element("div", "detail-genres");
  genres.append(...(title.genres || []).map((genre) => element("span", "detail-chip", genre)));
  body.append(genres);
  const moods = element("div", "detail-moods"); moods.append(...(title.moods || []).map((mood) => element("span", "detail-chip", mood))); body.append(moods);
  const facts = element("dl", "detail-facts");
  if (title.director) facts.append(detailFact("Director", title.director));
  if (title.cast?.length) facts.append(detailFact("Cast", title.cast.join(", ")));
  if (title.rating !== undefined) facts.append(detailFact("Demo score", `${title.rating} / 10 · Fictional rating`));
  body.append(facts);
  const actions = element("div", "detail-actions"); actions.append(saveButton(title, false));
  [["like", "More like this", "heart"], ["watched", "Mark watched", "check"], ["dislike", "Less like this", null]].forEach(([action, text, symbol]) => {
    const button = element("button", "button button-outline");
    if (symbol) button.append(icon(symbol));
    button.append(document.createTextNode(text));
    button.addEventListener("click", () => recordActivity(title.id, action, button));
    actions.append(button);
  });
  body.append(actions, element("p", `detail-availability${title.available ? "" : " unavailable"}`, title.available ? "Available in this fictional demo catalog." : "Currently unavailable in this fictional demo catalog."));
  main.append(image, body);
  const content = $("#detail-content"); content.replaceChildren(main);
  if (data.related?.length) {
    const related = element("section", "related-area");
    related.append(element("h3", "", "Follow the connection."), element("p", "section-description", "Related through shared genres, people, or themes."));
    const grid = element("div", "related-grid"); renderCards(data.related.slice(0, 4), grid); related.append(grid); content.append(related);
  }
  refreshSavedButtons();
  heading.focus({ preventScroll: true });
}

async function openTitle(id, trigger) {
  state.detailRequest?.abort();
  const controller = new AbortController(); state.detailRequest = controller;
  const dialog = $("#title-dialog");
  if (!dialog.open) { state.detailTrigger = trigger || document.activeElement; dialog.showModal(); }
  $("#detail-content").replaceChildren(element("div", "dialog-loading", "Opening the story…"));
  try {
    const data = await api(`/api/titles/${encodeURIComponent(id)}`, { signal: controller.signal });
    if (controller !== state.detailRequest || !dialog.open) return;
    renderDetail(data);
    recordActivity(id, "view");
  } catch (error) {
    if (error.name !== "AbortError" && controller === state.detailRequest) $("#detail-content").replaceChildren(element("div", "dialog-loading", error.message));
  }
}

function updateProfile(profile) {
  state.profile = profile || {};
  const name = profile.name || "Movie lover";
  $("#profile-name").textContent = name;
  $("#avatar").textContent = name.slice(0, 1).toUpperCase();
}

function openProfile() {
  $("#display-name").value = state.profile.name || "Movie lover";
  $("#preferred-type").value = state.profile.preferred_type || "";
  $("#hide-unavailable").checked = Boolean(state.profile.hide_unavailable);
  const favorites = new Set(state.profile.favorite_genres || []);
  $("#genre-preferences").querySelectorAll("input").forEach((input) => { input.checked = favorites.has(input.value); });
  $("#profile-error").textContent = "";
  $("#profile-dialog").showModal();
}

async function saveProfile(event) {
  event.preventDefault();
  const button = $("#save-profile");
  if (button.disabled) return;
  button.disabled = true;
  $("#profile-error").textContent = "";
  try {
    const profile = await api("/api/profile", { method: "PUT", body: {
      name: $("#display-name").value.trim(),
      favorite_genres: [...$("#genre-preferences").querySelectorAll("input:checked")].map((input) => input.value),
      preferred_type: $("#preferred-type").value,
      hide_unavailable: $("#hide-unavailable").checked,
    } });
    updateProfile(profile);
    $("#available-filter").checked = Boolean(profile.hide_unavailable);
    $("#profile-dialog").close();
    notify("Your kind of stories, coming right up.");
    state.home = await api("/api/home");
    if (state.view === "collection") state.collection = state.home.sections.find((section) => section.id === state.collection?.id) || state.collection;
    await refreshCurrentView();
  } catch (error) { $("#profile-error").textContent = error.message; }
  finally { button.disabled = false; }
}

function renderServices() {
  const status = state.status;
  const entries = [["Local catalog", true], ["LLM", status.llm?.configured], ["Embeddings", status.embeddings?.configured], ["Pinecone", status.pinecone?.configured], ["Neo4j", status.neo4j?.configured], ["LangSmith", status.langsmith?.configured]];
  $("#service-status").replaceChildren(...entries.map(([name, connected]) => element("span", `service-pill${connected ? " connected" : ""}`, `${name}: ${connected ? (name === "Local catalog" ? "ready" : "configured") : "not configured"}`)));
  for (const engine of ["langchain", "langgraph"]) {
    const option = $(`#pipeline-engine option[value='${engine}']`);
    option.disabled = !status[engine]?.installed;
  }
  $("#retrieval-mode option[value='semantic']").disabled = !status.embeddings?.configured;
  $("#guide-kind").textContent = status.llm?.configured ? "STORY GUIDE" : "CATALOG GUIDE";
  $("#guide-intro").textContent = status.llm?.configured ? "Let your story guide explain the matches, using only the retrieved catalog entries." : "Get a catalog summary of the matches. Connect an LLM to add generated explanations.";
}

async function loadApp() {
  $("#app-error").hidden = true;
  skeletons();
  $("#message").textContent = "Opening the collection…";
  const responses = await Promise.allSettled([api("/api/catalog"), api("/api/home"), api("/api/watchlist"), api("/api/status")]);
  if (responses[0].status !== "fulfilled") {
    $("#results").replaceChildren(); $("#results").setAttribute("aria-busy", "false"); $("#message").textContent = "";
    showError("The collection could not be loaded. Make sure The Watchlist app server is running.", loadApp);
    return;
  }
  const catalog = responses[0].value;
  state.catalog = new Map((catalog.results || []).map((title) => [title.id, title]));
  state.home = responses[1].status === "fulfilled" ? responses[1].value : null;
  state.saved = new Set(responses[2].status === "fulfilled" ? responses[2].value.results.map((title) => title.id) : [...state.catalog.values()].filter((title) => title.saved).map((title) => title.id));
  state.status = responses[3].status === "fulfilled" ? responses[3].value : {};
  const genres = catalog.genres || [...new Set([...state.catalog.values()].flatMap((title) => title.genres || []))].sort();
  $("#genre-filter").replaceChildren(element("option", "", "Every genre")); $("#genre-filter").firstElementChild.value = "";
  $("#genre-preferences").replaceChildren();
  genres.forEach((genre) => {
    const option = element("option", "", genre); option.value = genre; $("#genre-filter").append(option);
    const label = element("label"); const input = element("input"); input.type = "checkbox"; input.value = genre;
    label.append(input, document.createTextNode(genre)); $("#genre-preferences").append(label);
  });
  updateProfile(state.home?.profile || {});
  $("#available-filter").checked = Boolean(state.profile.hide_unavailable);
  renderServices();
  const initialQuery = new URLSearchParams(window.location.search).get("q");
  if (initialQuery) { $("#query").value = initialQuery.slice(0, 500); await performSearch(); } else renderHome();
}

$("#search-form").addEventListener("submit", (event) => { event.preventDefault(); performSearch(); });
$("#query").addEventListener("search", () => { if (!$("#query").value) performSearch(); });
$("#genre-filter").addEventListener("change", refreshCurrentView);
$("#available-filter").addEventListener("change", refreshCurrentView);
$("#sort-filter").addEventListener("change", refreshCurrentView);
$("#retrieval-mode").addEventListener("change", refreshCurrentView);
document.querySelectorAll("[data-view]").forEach((button) => button.addEventListener("click", () => loadView(button.dataset.view)));
document.querySelectorAll("[data-query]").forEach((button) => button.addEventListener("click", () => { $("#query").value = button.dataset.query; performSearch(); }));
document.querySelectorAll("[data-type]").forEach((button) => button.addEventListener("click", () => {
  state.type = button.dataset.type;
  document.querySelectorAll("[data-type]").forEach((tab) => { const selected = tab === button; tab.classList.toggle("selected", selected); tab.setAttribute("aria-pressed", String(selected)); });
  refreshCurrentView();
}));
$("#reset-search").addEventListener("click", () => {
  resetFilters();
  performSearch();
});
$("#explain-button").addEventListener("click", explainPicks);
$("#profile-button").addEventListener("click", openProfile);
$("#profile-form").addEventListener("submit", saveProfile);
document.querySelectorAll("[data-close]").forEach((button) => button.addEventListener("click", () => document.getElementById(button.dataset.close).close()));
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("click", (event) => { if (event.target === dialog) { const bounds = dialog.getBoundingClientRect(); if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close(); } });
}
$("#title-dialog").addEventListener("close", () => { state.detailRequest?.abort(); if (state.detailTrigger?.isConnected) state.detailTrigger.focus({ preventScroll: true }); });
$("#profile-dialog").addEventListener("close", () => $("#profile-button").focus({ preventScroll: true }));
loadApp();
