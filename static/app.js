const cards = [...document.querySelectorAll("[data-route]")];

async function runRequest(card) {
  const button = card.querySelector("button");
  if (button.disabled) return;
  const result = card.querySelector(".result");
  const payload = card.querySelector("pre");
  button.disabled = true;
  result.className = "result";
  result.textContent = "Requesting…";
  payload.textContent = "";
  const start = performance.now();

  try {
    const response = await fetch(card.dataset.route);
    const data = await response.json();
    const latency = Math.round(performance.now() - start);
    const source = response.headers.get("X-Served-By") || "Gateway";
    result.classList.add(!response.ok ? "failed" : source === "Legacy Monolith" ? "legacy" : "modern");
    result.textContent = `HTTP ${response.status} · ${source} · ${latency} ms`;
    payload.textContent = JSON.stringify(data, null, 2);
  } catch {
    result.classList.add("failed");
    result.textContent = "Request failed. Check that the gateway is running.";
  } finally {
    button.disabled = false;
  }
}

for (const card of cards) {
  card.querySelector("button").addEventListener("click", () => runRequest(card));
}
document.querySelector("#run-all").addEventListener("click", () => cards.forEach(runRequest));
