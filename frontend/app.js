const app = document.getElementById("app");
const navPlan = document.getElementById("nav-plan");
const navHistory = document.getElementById("nav-history");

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
  [navPlan, navHistory].forEach((b) => b.classList.toggle("active", b === button));
}

function renderError(message) {
  app.innerHTML = "";
  const banner = document.createElement("div");
  banner.className = "banner error";
  banner.textContent = message;
  app.appendChild(banner);
  const retry = document.createElement("button");
  retry.className = "primary";
  retry.textContent = "Back to start";
  retry.onclick = renderPlanScreen;
  app.appendChild(retry);
}

async function ensureWardrobeLoaded() {
  if (state.wardrobeById.size === 0) {
    const items = await fetchJSON("/api/wardrobe");
    items.forEach((item) => state.wardrobeById.set(item.id, item));
  }
}

async function renderPlanScreen() {
  setActiveNav(navPlan);
  app.innerHTML = "";

  try {
    const settings = await fetchJSON("/api/settings");
    if (!settings) {
      renderHomeLocationForm();
      return;
    }
    renderScenarioForm();
  } catch (error) {
    renderError(error.message);
  }
}

function renderHomeLocationForm() {
  app.innerHTML = "";
  const heading = document.createElement("p");
  heading.textContent = "First, what's your home base? This is used for day-to-day weather.";
  const input = document.createElement("input");
  input.type = "text";
  input.placeholder = "City, State";
  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Save";
  button.onclick = async () => {
    try {
      await fetchJSON("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ home_location: input.value }),
      });
      renderScenarioForm();
    } catch (error) {
      renderError(error.message);
    }
  };
  app.append(heading, input, button);
}

function renderScenarioForm() {
  app.innerHTML = "";
  const label = document.createElement("label");
  label.textContent = "Describe the scenario";
  const textarea = document.createElement("textarea");
  textarea.rows = 3;
  textarea.placeholder = "e.g. a 3-day work trip to Chicago next week, or just a casual Tuesday at home";
  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Continue";
  button.onclick = async () => {
    state.scenario = textarea.value;
    button.disabled = true;
    button.textContent = "Thinking…";
    try {
      const result = await fetchJSON("/api/questions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scenario: state.scenario }),
      });
      state.questionsResult = result;
      if (result.questions.length === 0 && !result.needs_weather) {
        await submitOutfitsRequest([]);
      } else {
        renderQuestionsForm(result);
      }
    } catch (error) {
      renderError(error.message);
    }
  };
  app.append(label, textarea, button);
}

function renderQuestionsForm(result) {
  app.innerHTML = "";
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
    button.disabled = true;
    button.textContent = "Thinking…";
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
      await submitOutfitsRequest(qna, extra);
    } catch (error) {
      renderError(error.message);
    }
  };
  app.appendChild(button);
}

async function submitOutfitsRequest(qna, extra = { needs_weather: false }) {
  await ensureWardrobeLoaded();
  const result = await fetchJSON("/api/outfits", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario: state.scenario, qna, ...extra }),
  });
  state.outfitsResult = { ...result, qna };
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

function renderCarousel() {
  app.innerHTML = "";
  const { weather, options, qna } = state.outfitsResult;

  const weatherBanner = renderWeatherBanner(weather);
  if (weatherBanner) app.appendChild(weatherBanner);

  const option = options[state.carouselIndex];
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
    option.generic_items.forEach((text) => {
      const li = document.createElement("li");
      li.textContent = text;
      list.appendChild(li);
    });
    card.appendChild(list);
  }

  const rationale = document.createElement("p");
  rationale.textContent = option.rationale;
  card.appendChild(rationale);

  if (option.occasion_fit) {
    const occasion = document.createElement("p");
    occasion.textContent = `Occasion fit: ${option.occasion_fit}`;
    card.appendChild(occasion);
  }
  if (option.weather_fit) {
    const weatherFit = document.createElement("p");
    weatherFit.textContent = `Weather fit: ${option.weather_fit}`;
    card.appendChild(weatherFit);
  }

  const chooseButton = document.createElement("button");
  chooseButton.className = "primary";
  chooseButton.textContent = "Choose this outfit";
  chooseButton.onclick = () => selectOption(option.id, qna, weather, options);
  card.appendChild(chooseButton);

  const nav = document.createElement("div");
  nav.className = "carousel";
  const prev = document.createElement("button");
  prev.textContent = "← Prev";
  prev.disabled = state.carouselIndex === 0;
  prev.onclick = () => {
    state.carouselIndex -= 1;
    renderCarousel();
  };
  const next = document.createElement("button");
  next.textContent = "Next →";
  next.disabled = state.carouselIndex === options.length - 1;
  next.onclick = () => {
    state.carouselIndex += 1;
    renderCarousel();
  };
  nav.append(prev, card, next);
  app.appendChild(nav);

  const dots = document.createElement("div");
  dots.className = "carousel-dots";
  dots.textContent = options.map((_, i) => (i === state.carouselIndex ? "●" : "○")).join(" ");
  app.appendChild(dots);

  const noneButton = document.createElement("button");
  noneButton.textContent = "None of these fit";
  noneButton.onclick = () => renderRejectForm(qna, weather, options);
  app.appendChild(noneButton);
}

function renderRejectForm(qna, weather, options) {
  const wrapper = document.createElement("div");
  const label = document.createElement("label");
  label.textContent = "Optional: what didn't work?";
  const textarea = document.createElement("textarea");
  textarea.rows = 2;
  const button = document.createElement("button");
  button.className = "primary";
  button.textContent = "Submit";
  button.onclick = () => selectOption(null, qna, weather, options, textarea.value);
  wrapper.append(label, textarea, button);
  app.appendChild(wrapper);
}

async function selectOption(selectedOptionId, qna, weather, options, note) {
  try {
    await fetchJSON("/api/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        scenario: state.scenario,
        qna,
        weather,
        options,
        selected_option_id: selectedOptionId,
        note: note || null,
      }),
    });
    app.innerHTML = "";
    const confirmation = document.createElement("p");
    confirmation.textContent = "Saved. Ready for another scenario whenever you are.";
    const button = document.createElement("button");
    button.className = "primary";
    button.textContent = "Plan another outfit";
    button.onclick = renderPlanScreen;
    app.append(confirmation, button);
  } catch (error) {
    renderError(error.message);
  }
}

async function renderHistoryScreen() {
  setActiveNav(navHistory);
  app.innerHTML = "";
  try {
    const entries = await fetchJSON("/api/history");
    if (entries.length === 0) {
      app.textContent = "No history yet.";
      return;
    }
    entries.forEach((entry) => {
      const row = document.createElement("div");
      row.className = "history-entry";
      const chosen = entry.options.find((o) => o.id === entry.selected_option_id);

      const scenarioLine = document.createElement("strong");
      scenarioLine.textContent = entry.scenario;

      let resultText = chosen ? `Chose: ${chosen.rationale}` : "No option chosen";
      if (!chosen && entry.note) {
        resultText += ` — ${entry.note}`;
      }

      row.append(
        scenarioLine,
        document.createElement("br"),
        document.createTextNode(new Date(entry.timestamp).toLocaleString()),
        document.createElement("br"),
        document.createTextNode(resultText)
      );
      app.appendChild(row);
    });
  } catch (error) {
    renderError(error.message);
  }
}

navPlan.onclick = renderPlanScreen;
navHistory.onclick = renderHistoryScreen;

renderPlanScreen();
