const searchForm = document.querySelector("#search-form");
const queryInput = document.querySelector("#query");
const showAllButton = document.querySelector("#show-all");
const resultsContainer = document.querySelector("#results");
const resultCount = document.querySelector("#result-count");
const message = document.querySelector("#message");

function createTextElement(tagName, className, text) {
  const element = document.createElement(tagName);
  element.className = className;
  element.textContent = text;
  return element;
}

function renderTitles(titles) {
  resultsContainer.replaceChildren();

  for (const title of titles) {
    const card = document.createElement("article");
    card.className = "title-card";
    card.append(
      createTextElement("h3", "", title.title),
      createTextElement("p", "title-meta", title.type + " | " + title.year),
      createTextElement("p", "genres", title.genres.join(" | ")),
      createTextElement("p", "overview", title.overview),
      createTextElement(
        "p",
        title.available ? "availability" : "availability unavailable",
        title.available ? "Available in this demo" : "Unavailable in this demo"
      )
    );
    resultsContainer.append(card);
  }

  resultCount.textContent = titles.length + (titles.length === 1 ? " title" : " titles");
}

async function searchTitles(query) {
  message.textContent = "Loading titles…";

  try {
    const response = await fetch("/api/search?q=" + encodeURIComponent(query));
    if (!response.ok) {
      throw new Error("The search request failed.");
    }

    const data = await response.json();
    renderTitles(data.results);
    message.textContent = data.results.length === 0
      ? "No text matches yet. Typo-tolerant and semantic search are planned next."
      : "";
  } catch {
    resultsContainer.replaceChildren();
    resultCount.textContent = "";
    message.textContent = "Could not load the catalog. Check that the app server is running.";
  }
}

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  searchTitles(queryInput.value);
});

showAllButton.addEventListener("click", () => {
  queryInput.value = "";
  searchTitles("");
});

searchTitles("");
