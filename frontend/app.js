const app = document.getElementById("app");
const navPlan = document.getElementById("nav-plan");
const navWardrobe = document.getElementById("nav-wardrobe");
const navHistory = document.getElementById("nav-history");
const profileSwitcher = document.getElementById("profile-switcher");

const state = {
  wardrobeById: new Map(),
  scenario: "",
  questionsResult: null,
  outfitsResult: null,
  carouselIndex: 0,
};

async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request to ${url} failed (${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

function setActiveNav(button) {
  [navPlan, navWardrobe, navHistory].forEach((b) => b.classList.toggle("active", b === button));
}

// Guards against overlapping renders: every user-initiated action (a nav
// click, a form submit, "Back to start") bumps this counter and captures
// its own value. Anything that mutates #app after an `await` checks its
// token first — if a newer action started in the meantime, the stale one
// silently bails instead of appending on top of (or racing) the current
// screen. Without this, clicking quickly (e.g. Back to start, then
// History, before the first request resolves) can leave two screens'
// content mixed together in the DOM.
let renderGeneration = 0;

function beginRender() {
  return ++renderGeneration;
}

function isCurrent(token) {
  return token === renderGeneration;
}

// Every render replaces #app's contents, then re-triggers the entrance
// animation so a screen change is always visually unmistakable — restarting
// a CSS animation requires forcing a reflow between removing and re-adding
// the class.
function animateIn() {
  app.classList.remove("enter");
  void app.offsetWidth;
  app.classList.add("enter");
}

// Marks a button as in-flight: disabled, spinner shown in place of its
// label (label kept via a data attribute so it can be restored exactly).
function setBusy(button, busyLabel) {
  if (button.dataset.label === undefined) {
    button.dataset.label = button.textContent;
  }
  button.disabled = true;
  button.classList.add("is-busy");
  if (busyLabel) button.textContent = busyLabel;
}

function clearBusy(button) {
  button.disabled = false;
  button.classList.remove("is-busy");
  if (button.dataset.label !== undefined) {
    button.textContent = button.dataset.label;
  }
}

function renderError(message) {
  app.innerHTML = "";
  const banner = document.createElement("div");
  banner.className = "banner error";
  banner.textContent = message;
  const retry = document.createElement("button");
  retry.className = "primary";
  retry.textContent = "Back to start";
  retry.onclick = renderPlanScreen;
  app.append(banner, retry);
  animateIn();
}

async function ensureWardrobeLoaded() {
  if (state.wardrobeById.size === 0) {
    const items = await fetchJSON("/api/wardrobe");
    items.forEach((item) => state.wardrobeById.set(item.id, item));
  }
}

async function renderPlanScreen() {
  const token = beginRender();
  setActiveNav(navPlan);
  app.innerHTML = "";

  try {
    const settings = await fetchJSON("/api/settings");
    if (!isCurrent(token)) return;
    if (!settings) {
      renderHomeLocationForm();
      return;
    }
    renderScenarioForm();
  } catch (error) {
    if (!isCurrent(token)) return;
    renderError(error.message);
  }
}

function renderHomeLocationForm() {
  app.innerHTML = "";

  const eyebrow = document.createElement("p");
  eyebrow.className = "eyebrow";
  eyebrow.textContent = "One-time setup";

  const heading = document.createElement("h2");
  heading.className = "section-title";
  heading.textContent = "What's your home base?";

  const helper = document.createElement("p");
  helper.className = "helper-text";
  helper.textContent = "We'll use this for day-to-day weather. Trips can always use a different place.";

  const wrapper = document.createElement("div");
  wrapper.className = "field onboard";
  const input = document.createElement("input");
  input.type = "text";
  input.placeholder = "City, State";
  wrapper.appendChild(input);

  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Save";
  button.onclick = async () => {
    const token = beginRender();
    setBusy(button);
    try {
      await fetchJSON("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ home_location: input.value }),
      });
      if (!isCurrent(token)) return;
      renderScenarioForm();
    } catch (error) {
      if (!isCurrent(token)) return;
      renderError(error.message);
    } finally {
      clearBusy(button);
    }
  };

  app.append(eyebrow, heading, helper, wrapper, button);
  animateIn();
  input.focus();
}

function renderScenarioForm() {
  app.innerHTML = "";

  const heading = document.createElement("h2");
  heading.className = "section-title";
  heading.textContent = "Describe the scenario";

  const label = document.createElement("label");
  label.className = "field-label";
  label.textContent = "A trip, an event, or just an ordinary day — however much detail you have.";

  const textarea = document.createElement("textarea");
  textarea.rows = 3;
  textarea.placeholder = "e.g. a 3-day work trip to Chicago next week, or just a casual Tuesday at home";

  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Continue";
  button.onclick = async () => {
    const token = beginRender();
    state.scenario = textarea.value;
    setBusy(button, "Thinking…");
    try {
      const result = await fetchJSON("/api/questions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario: state.scenario }),
      });
      if (!isCurrent(token)) return;
      state.questionsResult = result;
      if (result.questions.length === 0 && !result.needs_weather) {
        await submitOutfitsRequest([], { needs_weather: false }, token);
      } else {
        renderQuestionsForm(result);
      }
    } catch (error) {
      if (!isCurrent(token)) return;
      renderError(error.message);
    } finally {
      clearBusy(button);
    }
  };

  const quickButton = document.createElement("button");
  quickButton.className = "link";
  quickButton.textContent = "Just tell me what to wear today →";
  quickButton.onclick = async () => {
    const token = beginRender();
    setBusy(quickButton, "Thinking…");
    try {
      state.scenario = "A normal day today.";
      await submitOutfitsRequest([], { needs_weather: false }, token);
    } catch (error) {
      if (!isCurrent(token)) return;
      renderError(error.message);
    } finally {
      clearBusy(quickButton);
    }
  };

  app.append(heading, label, textarea, document.createElement("br"), button, quickButton);
  animateIn();
  textarea.focus();
}

function renderQuestionsForm(result) {
  app.innerHTML = "";

  const heading = document.createElement("h2");
  heading.className = "section-title";
  heading.textContent = "A couple more details";

  app.appendChild(heading);

  const fields = [];
  if (result.needs_weather) {
    fields.push({ key: "location", label: result.location_prompt || "Where?", type: "text" });
    fields.push({ key: "date_start", label: `${result.date_prompt || "Which dates?"} (start)`, type: "date" });
    fields.push({ key: "date_end", label: `${result.date_prompt || "Which dates?"} (end)`, type: "date" });
  }
  result.questions.forEach((question, index) => {
    fields.push({ key: `q${index}`, label: question, type: "text" });
  });

  const inputs = {};
  fields.forEach((field) => {
    const wrapper = document.createElement("div");
    wrapper.className = "field";
    const label = document.createElement("label");
    label.textContent = field.label;
    const input = document.createElement("input");
    input.type = field.type;
    wrapper.append(label, input);
    app.appendChild(wrapper);
    inputs[field.key] = input;
  });

  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Get outfit ideas";
  button.onclick = async () => {
    const token = beginRender();
    setBusy(button, "Thinking…");
    const qna = result.questions.map((question, index) => ({
      question,
      answer: inputs[`q${index}`].value,
    }));
    const extra = result.needs_weather
      ? {
          needs_weather: true,
          location: inputs.location.value,
          date_start: inputs.date_start.value,
          date_end: inputs.date_end.value,
        }
      : { needs_weather: false };
    try {
      await submitOutfitsRequest(qna, extra, token);
    } catch (error) {
      if (!isCurrent(token)) return;
      renderError(error.message);
    } finally {
      clearBusy(button);
    }
  };
  app.appendChild(button);
  animateIn();
}

async function submitOutfitsRequest(qna, extra = { needs_weather: false }, token = beginRender()) {
  await ensureWardrobeLoaded();
  const result = await fetchJSON("/api/outfits", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario: state.scenario, qna, ...extra }),
  });
  if (!isCurrent(token)) return;
  state.outfitsResult = { weather: result.weather, options: result.options, packingList: result.packing_list, qna };
  state.carouselIndex = 0;
  renderCarousel();
}

function renderWeatherBanner(weather) {
  if (!weather) return null;
  if (weather.error) {
    const banner = document.createElement("div");
    banner.className = "banner warning";
    banner.textContent = `Couldn't fetch weather: ${weather.error}. Suggestions below don't account for it.`;
    return banner;
  }
  const banner = document.createElement("div");
  banner.className = "banner";
  const label = weather.kind === "forecast" ? "Forecast" : "Typical (historical average)";
  const days = weather.days
    .map((day) => {
      const base = `${day.date}: ${Math.round(day.temp_max)}°/${Math.round(day.temp_min)}°F`;
      const precip = day.precipitation_probability;
      return precip === null || precip === undefined ? base : `${base}, ${precip}% precip`;
    })
    .join(" · ");
  banner.textContent = `${label} — ${days}`;
  return banner;
}

function buildCarouselCard(option) {
  const card = document.createElement("div");
  card.className = "carousel-card";

  const photos = document.createElement("div");
  photos.className = "carousel-photos";
  option.items.forEach((itemId) => {
    const item = state.wardrobeById.get(itemId);
    if (!item) return;
    const img = document.createElement("img");
    img.src = `/${item.images.worn || item.images.hang}`;
    img.alt = `${item.category} (${item.color || "unknown color"})`;
    photos.appendChild(img);
  });
  card.appendChild(photos);

  if (option.generic_items.length > 0) {
    const list = document.createElement("ul");
    list.className = "generic-items";
    option.generic_items.forEach((text) => {
      const li = document.createElement("li");
      li.textContent = text;
      list.appendChild(li);
    });
    card.appendChild(list);
  }

  const rationale = document.createElement("p");
  rationale.className = "rationale";
  rationale.textContent = `“${option.rationale}”`;
  card.appendChild(rationale);

  if (option.occasion_fit) {
    const occasion = document.createElement("p");
    occasion.className = "fit-note";
    occasion.innerHTML = "";
    const strong = document.createElement("strong");
    strong.textContent = "Occasion: ";
    occasion.append(strong, document.createTextNode(option.occasion_fit));
    card.appendChild(occasion);
  }
  if (option.weather_fit) {
    const weatherFit = document.createElement("p");
    weatherFit.className = "fit-note";
    const strong = document.createElement("strong");
    strong.textContent = "Weather: ";
    weatherFit.append(strong, document.createTextNode(option.weather_fit));
    card.appendChild(weatherFit);
  }

  return card;
}

function buildThumb(itemId) {
  const item = state.wardrobeById.get(itemId);
  if (!item) return null;
  const img = document.createElement("img");
  img.src = `/${item.images.hang || item.images.worn}`;
  img.alt = `${item.category} (${item.color || "unknown color"})`;
  return img;
}

function buildChecklist(items) {
  const list = document.createElement("ul");
  list.className = "checklist";
  items.forEach((text) => {
    const li = document.createElement("li");
    const label = document.createElement("label");
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.onchange = () => li.classList.toggle("checked", checkbox.checked);
    label.append(checkbox, document.createTextNode(text));
    li.appendChild(label);
    list.appendChild(li);
  });
  return list;
}

function renderPackingList(packingList) {
  const dayPlan = (packingList && packingList.day_plan) || [];
  const extras = (packingList && packingList.extras) || [];
  if (dayPlan.length === 0 && extras.length === 0) return null;

  const section = document.createElement("div");
  section.className = "packing-list";

  const heading = document.createElement("h2");
  heading.className = "section-title";
  heading.textContent = "Packing list";
  section.appendChild(heading);

  if (dayPlan.length > 0) {
    const uniqueItemIds = [...new Set(dayPlan.flatMap((day) => day.items))];

    const packEyebrow = document.createElement("p");
    packEyebrow.className = "eyebrow";
    packEyebrow.textContent = `Pack these ${uniqueItemIds.length} pieces`;
    section.appendChild(packEyebrow);

    const packGrid = document.createElement("div");
    packGrid.className = "wardrobe-grid";
    uniqueItemIds.forEach((itemId) => {
      const img = buildThumb(itemId);
      if (img) packGrid.appendChild(img);
    });
    section.appendChild(packGrid);

    const dayEyebrow = document.createElement("p");
    dayEyebrow.className = "eyebrow day-by-day-heading";
    dayEyebrow.textContent = "Day by day";
    section.appendChild(dayEyebrow);

    dayPlan.forEach((day) => {
      const dayRow = document.createElement("div");
      dayRow.className = "packing-day";

      const dayLabel = document.createElement("p");
      dayLabel.className = "packing-day-label";
      dayLabel.textContent = day.day;
      dayRow.appendChild(dayLabel);

      const photos = document.createElement("div");
      photos.className = "carousel-photos";
      day.items.forEach((itemId) => {
        const img = buildThumb(itemId);
        if (img) photos.appendChild(img);
      });
      dayRow.appendChild(photos);

      if (day.generic_items && day.generic_items.length > 0) {
        const list = document.createElement("ul");
        list.className = "generic-items";
        day.generic_items.forEach((text) => {
          const li = document.createElement("li");
          li.textContent = text;
          list.appendChild(li);
        });
        dayRow.appendChild(list);
      }

      section.appendChild(dayRow);
    });
  }

  if (extras.length > 0) {
    const extrasEyebrow = document.createElement("p");
    extrasEyebrow.className = "eyebrow day-by-day-heading";
    extrasEyebrow.textContent = "Also bring";
    section.appendChild(extrasEyebrow);
    section.appendChild(buildChecklist(extras));
  }

  return section;
}

function renderCarousel() {
  app.innerHTML = "";
  const { weather, options, qna, packingList } = state.outfitsResult;

  const weatherBanner = renderWeatherBanner(weather);
  if (weatherBanner) app.appendChild(weatherBanner);

  const wrap = document.createElement("div");
  wrap.className = "carousel-wrap";

  const nav = document.createElement("div");
  nav.className = "carousel";

  const prev = document.createElement("button");
  prev.className = "carousel-arrow";
  prev.setAttribute("aria-label", "Previous option");
  prev.textContent = "←";
  prev.disabled = state.carouselIndex === 0;
  prev.onclick = () => moveCarousel(-1);

  const card = buildCarouselCard(options[state.carouselIndex]);

  const chooseButton = document.createElement("button");
  chooseButton.className = "primary";
  chooseButton.textContent = "Choose this outfit";
  chooseButton.onclick = async () => {
    const token = beginRender();
    setBusy(chooseButton, "Saving…");
    try {
      await selectOption(options[state.carouselIndex].id, qna, weather, options, packingList, undefined, token);
    } finally {
      clearBusy(chooseButton);
    }
  };
  card.appendChild(chooseButton);

  const next = document.createElement("button");
  next.className = "carousel-arrow";
  next.setAttribute("aria-label", "Next option");
  next.textContent = "→";
  next.disabled = state.carouselIndex === options.length - 1;
  next.onclick = () => moveCarousel(1);

  nav.append(prev, card, next);
  wrap.appendChild(nav);

  const dots = document.createElement("div");
  dots.className = "carousel-dots";
  options.forEach((_, i) => {
    const dot = document.createElement("span");
    dot.className = "dot" + (i === state.carouselIndex ? " active" : "");
    dots.appendChild(dot);
  });
  wrap.appendChild(dots);

  const noneButton = document.createElement("button");
  noneButton.className = "link reject-link";
  noneButton.textContent = "None of these fit";
  noneButton.onclick = () => renderRejectForm(qna, weather, options, packingList);
  wrap.appendChild(noneButton);

  app.appendChild(wrap);

  const packingSection = renderPackingList(packingList);
  if (packingSection) app.appendChild(packingSection);

  animateIn();
}

// A short crossfade between cards makes Prev/Next feel responsive even
// though the underlying render is instant — without this, swapping to an
// identical layout at a different index can read as "nothing happened".
function moveCarousel(delta) {
  const token = beginRender();
  const card = app.querySelector(".carousel-card");
  if (card) {
    card.classList.add("card-swap");
    setTimeout(() => {
      if (!isCurrent(token)) return;
      state.carouselIndex += delta;
      renderCarousel();
    }, 90);
  } else {
    state.carouselIndex += delta;
    renderCarousel();
  }
}

function renderRejectForm(qna, weather, options, packingList) {
  app.innerHTML = "";

  const heading = document.createElement("h2");
  heading.className = "section-title";
  heading.textContent = "What didn't work?";

  const helper = document.createElement("p");
  helper.className = "helper-text";
  helper.textContent = "Optional — this helps future suggestions fit better.";

  const wrapper = document.createElement("div");
  wrapper.className = "reject-form";
  const textarea = document.createElement("textarea");
  textarea.rows = 2;
  textarea.placeholder = "e.g. too dressy, wrong colors, didn't have the right shoes…";

  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Submit";
  button.onclick = async () => {
    const token = beginRender();
    setBusy(button, "Saving…");
    try {
      await selectOption(null, qna, weather, options, packingList, textarea.value, token);
    } finally {
      clearBusy(button);
    }
  };

  wrapper.append(textarea, document.createElement("br"), button);
  app.append(heading, helper, wrapper);
  animateIn();
}

async function selectOption(selectedOptionId, qna, weather, options, packingList, note, token = beginRender()) {
  try {
    const result = await fetchJSON("/api/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        scenario: state.scenario,
        qna,
        weather,
        options,
        packing_list: packingList || { day_plan: [], extras: [] },
        selected_option_id: selectedOptionId,
        note: note || null,
      }),
    });
    if (!isCurrent(token)) return;
    renderSelectConfirmation(result.entry);
  } catch (error) {
    if (!isCurrent(token)) return;
    renderError(error.message);
  }
}

function renderSelectConfirmation(entry) {
  app.innerHTML = "";
  const wrapper = document.createElement("div");
  wrapper.className = "confirmation";
  const confirmation = document.createElement("p");
  confirmation.textContent = "Saved. Ready for another scenario whenever you are.";
  wrapper.appendChild(confirmation);

  if (entry && entry.selected_option_id !== null && entry.selected_option_id !== undefined) {
    const favoriteButton = document.createElement("button");
    favoriteButton.className = "ghost";
    favoriteButton.textContent = "☆ Save as favorite";
    favoriteButton.onclick = async () => {
      setBusy(favoriteButton, "Saving…");
      try {
        await fetchJSON(`/api/history/${entry.id}/favorite`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ favorite: true }),
        });
        favoriteButton.textContent = "★ Saved to favorites";
        favoriteButton.disabled = true;
        favoriteButton.classList.remove("is-busy");
      } catch (error) {
        clearBusy(favoriteButton);
      }
    };
    wrapper.appendChild(favoriteButton);
  }

  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Plan another outfit";
  button.onclick = renderPlanScreen;
  wrapper.appendChild(button);

  app.appendChild(wrapper);
  animateIn();
}

async function renderHistoryScreen(showFavoritesOnly = false) {
  const token = beginRender();
  setActiveNav(navHistory);
  app.innerHTML = "";
  try {
    const entries = await fetchJSON(showFavoritesOnly ? "/api/favorites" : "/api/history");
    if (!isCurrent(token)) return;

    const toggle = document.createElement("div");
    toggle.className = "segmented";
    const allButton = document.createElement("button");
    allButton.className = "segment" + (showFavoritesOnly ? "" : " active");
    allButton.textContent = "All";
    allButton.onclick = () => renderHistoryScreen(false);
    const favButton = document.createElement("button");
    favButton.className = "segment" + (showFavoritesOnly ? " active" : "");
    favButton.textContent = "Favorites";
    favButton.onclick = () => renderHistoryScreen(true);
    toggle.append(allButton, favButton);
    app.appendChild(toggle);

    if (entries.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = showFavoritesOnly
        ? "No favorites yet — star an outfit from your history to save it here."
        : "No history yet — plan your first outfit to start building it.";
      app.appendChild(empty);
      animateIn();
      return;
    }
    const list = document.createElement("div");
    list.className = "history-list";
    entries.forEach((entry) => {
      const row = document.createElement("div");
      row.className = "history-entry";
      const chosen = (entry.options || []).find((o) => o.id === entry.selected_option_id);

      const topLine = document.createElement("div");
      topLine.className = "history-top-line";
      const scenarioLine = document.createElement("span");
      scenarioLine.className = "history-scenario";
      scenarioLine.textContent = entry.scenario;
      topLine.appendChild(scenarioLine);

      if (entry.id) {
        const starButton = document.createElement("button");
        starButton.className = "star-toggle";
        starButton.textContent = entry.favorite ? "★" : "☆";
        starButton.setAttribute("aria-label", entry.favorite ? "Remove from favorites" : "Add to favorites");
        starButton.onclick = async () => {
          const nextFavorite = !entry.favorite;
          starButton.disabled = true;
          try {
            await fetchJSON(`/api/history/${entry.id}/favorite`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ favorite: nextFavorite }),
            });
            entry.favorite = nextFavorite;
            if (showFavoritesOnly && !nextFavorite) {
              renderHistoryScreen(true);
            } else {
              starButton.textContent = nextFavorite ? "★" : "☆";
              starButton.disabled = false;
            }
          } catch (error) {
            starButton.disabled = false;
          }
        };
        topLine.appendChild(starButton);
      }

      const meta = document.createElement("span");
      meta.className = "history-meta";
      meta.textContent = new Date(entry.timestamp).toLocaleString();

      let resultText = chosen ? `Chose: ${chosen.rationale}` : "No option chosen";
      if (!chosen && entry.note) {
        resultText += ` — ${entry.note}`;
      }
      const result = document.createElement("span");
      result.className = "history-result";
      result.textContent = resultText;

      row.append(topLine, meta, result);
      list.appendChild(row);
    });
    app.appendChild(list);
    animateIn();
  } catch (error) {
    if (!isCurrent(token)) return;
    renderError(error.message);
  }
}

// Fixed choices for fields that are a closed set rather than something that
// grows as the wardrobe grows.
const SIZE_OPTIONS = ["XS", "S", "M", "L", "XL", "0", "2", "4", "6", "8", "10", "12"];
const SEASON_OPTIONS = ["Spring", "Summer", "Fall", "Winter", "Holiday"];

const WARDROBE_EDIT_FIELDS = [
  { key: "category", label: "Category", type: "autocomplete" },
  { key: "brand", label: "Brand", type: "text" },
  { key: "color", label: "Color", type: "autocomplete" },
  { key: "size", label: "Size", type: "select-fixed", options: SIZE_OPTIONS },
  { key: "fabric", label: "Fabric", type: "textarea" },
  { key: "dry_clean_only", label: "Dry clean only", type: "checkbox" },
  { key: "fit_notes", label: "Fit", type: "text" },
  { key: "closure", label: "Closure", type: "text" },
  { key: "pockets", label: "Pockets", type: "text" },
  { key: "lining", label: "Lining", type: "text" },
  { key: "style_code", label: "Style code", type: "text" },
  { key: "season_code", label: "Season", type: "select-fixed", options: SEASON_OPTIONS },
  { key: "flags", label: "Notes", type: "textarea" },
];

// Distinct existing values for a field, for autocomplete suggestions -- e.g. every
// category or color already in the wardrobe, so editing converges on consistent
// spellings instead of drifting (typing a new value is still always allowed).
function uniqueFieldValues(key) {
  const values = new Set();
  state.wardrobeById.forEach((item) => {
    if (item[key]) values.add(item[key]);
  });
  return [...values].sort();
}

function buildEditField(item, field) {
  const wrapper = document.createElement("div");
  wrapper.className = field.type === "textarea" ? "field multiline" : "field";
  const label = document.createElement("label");
  label.textContent = field.label;
  wrapper.appendChild(label);

  let control;
  if (field.type === "checkbox") {
    control = document.createElement("input");
    control.type = "checkbox";
    control.checked = Boolean(item[field.key]);
  } else if (field.type === "textarea") {
    control = document.createElement("textarea");
    control.rows = 2;
    control.value = item[field.key] || "";
  } else if (field.type === "select-fixed") {
    control = document.createElement("select");
    const currentValue = item[field.key] || "";
    const options = [...field.options];
    if (currentValue && !options.includes(currentValue)) options.unshift(currentValue);
    options.unshift("");
    options.forEach((value) => {
      const optionEl = document.createElement("option");
      optionEl.value = value;
      optionEl.textContent = value || "—";
      control.appendChild(optionEl);
    });
    control.value = currentValue;
  } else if (field.type === "autocomplete") {
    control = document.createElement("input");
    control.type = "text";
    control.value = item[field.key] || "";
    const listId = `${field.key}-options`;
    control.setAttribute("list", listId);
    const datalist = document.createElement("datalist");
    datalist.id = listId;
    uniqueFieldValues(field.key).forEach((value) => {
      const optionEl = document.createElement("option");
      optionEl.value = value;
      datalist.appendChild(optionEl);
    });
    wrapper.appendChild(datalist);
  } else {
    control = document.createElement("input");
    control.type = "text";
    control.value = item[field.key] || "";
  }
  wrapper.appendChild(control);
  return { wrapper, control };
}

function readEditFieldValue(field, control) {
  if (field.type === "checkbox") return control.checked;
  const raw = control.value.trim();
  return raw === "" ? null : raw;
}

function openLightbox(src, alt) {
  const overlay = document.createElement("div");
  overlay.className = "lightbox-overlay";
  const img = document.createElement("img");
  img.src = src;
  img.alt = alt;
  overlay.appendChild(img);

  function close() {
    overlay.remove();
    document.removeEventListener("keydown", onKey);
  }
  function onKey(event) {
    if (event.key === "Escape") close();
  }

  overlay.onclick = close;
  document.addEventListener("keydown", onKey);
  document.body.appendChild(overlay);
}

async function renderWardrobeScreen() {
  const token = beginRender();
  setActiveNav(navWardrobe);
  app.innerHTML = "";
  try {
    await ensureWardrobeLoaded();
    if (!isCurrent(token)) return;
    renderWardrobeGrid();
  } catch (error) {
    if (!isCurrent(token)) return;
    renderError(error.message);
  }
}

function renderWardrobeGrid() {
  app.innerHTML = "";

  const heading = document.createElement("h2");
  heading.className = "section-title";
  heading.textContent = "Your wardrobe";
  app.appendChild(heading);

  const byCategory = new Map();
  state.wardrobeById.forEach((item) => {
    const list = byCategory.get(item.category) || [];
    list.push(item);
    byCategory.set(item.category, list);
  });

  [...byCategory.keys()].sort().forEach((category) => {
    const section = document.createElement("div");
    section.className = "wardrobe-section";

    const sectionTitle = document.createElement("p");
    sectionTitle.className = "eyebrow";
    sectionTitle.textContent = `${category} (${byCategory.get(category).length})`;
    section.appendChild(sectionTitle);

    const grid = document.createElement("div");
    grid.className = "wardrobe-grid";
    byCategory.get(category).forEach((item) => {
      const tile = document.createElement("button");
      tile.className = "wardrobe-tile";
      const img = document.createElement("img");
      img.src = `/${item.images.hang || item.images.worn}`;
      img.alt = `${item.category} (${item.color || "unknown color"})`;
      const caption = document.createElement("span");
      caption.textContent = item.color || item.category;
      caption.title = caption.textContent;
      tile.append(img, caption);
      tile.onclick = () => renderWardrobeItemDetail(item);
      grid.appendChild(tile);
    });
    section.appendChild(grid);
    app.appendChild(section);
  });

  animateIn();
}

function renderWardrobeItemDetail(item) {
  app.innerHTML = "";

  const back = document.createElement("button");
  back.className = "link";
  back.textContent = "← Back to wardrobe";
  back.onclick = renderWardrobeGrid;
  app.appendChild(back);

  const heading = document.createElement("h2");
  heading.className = "section-title";
  heading.textContent = `${item.category}${item.color ? ` — ${item.color}` : ""}`;
  app.appendChild(heading);

  const photos = document.createElement("div");
  photos.className = "carousel-photos";
  ["worn", "hang", "tag"].forEach((key) => {
    const path = item.images[key];
    if (!path) return;
    const img = document.createElement("img");
    img.className = "zoomable";
    img.src = `/${path}`;
    img.alt = `${item.category} — ${key}`;
    img.onclick = () => openLightbox(img.src, img.alt);
    photos.appendChild(img);
  });
  app.appendChild(photos);

  const form = document.createElement("div");
  form.className = "wardrobe-edit-form";
  const controls = {};
  WARDROBE_EDIT_FIELDS.forEach((field) => {
    const { wrapper, control } = buildEditField(item, field);
    form.appendChild(wrapper);
    controls[field.key] = control;
  });
  app.appendChild(form);

  const saveButton = document.createElement("button");
  saveButton.className = "primary";
  saveButton.textContent = "Save changes";
  saveButton.onclick = async () => {
    const token = beginRender();
    setBusy(saveButton, "Saving…");
    const updates = {};
    WARDROBE_EDIT_FIELDS.forEach((field) => {
      updates[field.key] = readEditFieldValue(field, controls[field.key]);
    });
    try {
      const updated = await fetchJSON(`/api/wardrobe/${item.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updates),
      });
      if (!isCurrent(token)) return;
      state.wardrobeById.set(updated.id, updated);
      renderWardrobeItemDetail(updated);
    } catch (error) {
      if (!isCurrent(token)) return;
      renderError(error.message);
    } finally {
      clearBusy(saveButton);
    }
  };
  app.appendChild(saveButton);

  animateIn();
}

navPlan.onclick = renderPlanScreen;
navWardrobe.onclick = renderWardrobeScreen;
navHistory.onclick = () => renderHistoryScreen(false);

// Switching profiles is a hard reset -- a different profile's wardrobe,
// settings, and history are entirely separate, so any cached state from
// the previous profile must not leak into the next screen.
function resetProfileState() {
  state.wardrobeById.clear();
  state.scenario = "";
  state.questionsResult = null;
  state.outfitsResult = null;
  state.carouselIndex = 0;
}

async function initProfileSwitcher() {
  try {
    const [profiles, current] = await Promise.all([fetchJSON("/api/profiles"), fetchJSON("/api/profile")]);
    profileSwitcher.innerHTML = "";
    profiles.forEach((profile) => {
      const option = document.createElement("option");
      option.value = profile.id;
      option.textContent = profile.name;
      profileSwitcher.appendChild(option);
    });
    profileSwitcher.value = current.profile;
    profileSwitcher.onchange = async () => {
      const token = beginRender();
      try {
        await fetchJSON("/api/profile", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ profile: profileSwitcher.value }),
        });
        if (!isCurrent(token)) return;
        resetProfileState();
        renderPlanScreen();
      } catch (error) {
        if (!isCurrent(token)) return;
        renderError(error.message);
      }
    };
  } catch (error) {
    // Non-fatal: the app still works for whichever profile is already
    // active server-side, just without a visible switcher.
    profileSwitcher.style.display = "none";
  }
}

initProfileSwitcher();
renderPlanScreen();
