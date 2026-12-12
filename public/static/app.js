const REVIEW_STATES = ["Needs review", "Investigating", "Fraud confirmed", "Legitimate", "Escalate"];
const state = { offset: 0, limit: 50, total: 0, selectedId: null, request: 0, config: { browser_reviews: false } };
const elements = Object.fromEntries([
  "type-filter", "status-filter", "capacity-filter", "search", "queue-body", "queue-count",
  "queue-caption", "page-label", "previous", "next", "metric-total", "metric-queue",
  "metric-scope", "metric-reviewed", "detail-title", "detail-status", "detail-placeholder",
  "detail-content", "detail-score", "detail-amount", "detail-time", "detail-type",
  "detail-direction", "detail-category", "detail-channel", "detail-state", "detail-customer",
  "review-status", "review-notes", "review-form", "save-message", "score-form",
].map(id => [id, document.getElementById(id)]));

function amount(value) {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(value);
}
function statusClass(value) { return value.toLowerCase().replaceAll(" ", "-"); }
function showQueueMessage(message) {
  const row = document.createElement("tr");
  const cell = document.createElement("td");
  cell.colSpan = 6;
  cell.className = "empty-cell";
  cell.textContent = String(message ?? "Something went wrong.");
  row.append(cell);
  elements["queue-body"].replaceChildren(row);
}
function makeCell(text, className = "") {
  const cell = document.createElement("td");
  cell.textContent = String(text ?? "");
  if (className) cell.className = className;
  return cell;
}

async function loadScoreOptions() {
  const response = await fetch("/api/options");
  const options = await response.json();
  if (!response.ok) throw new Error(options.error || "Could not load transaction choices.");
  Object.entries(options).forEach(([name, values]) => {
    const select = elements["score-form"].elements.namedItem(name);
    select.replaceChildren();
    values.forEach(value => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value;
      select.append(option);
    });
  });
}

async function loadTypes() {
  const response = await fetch("/api/queue?limit=1");
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not load the review queue.");
  elements["type-filter"].replaceChildren();
  data.type_options.forEach(type => {
    const option = document.createElement("option");
    option.value = type;
    option.textContent = type;
    elements["type-filter"].append(option);
  });
  await loadQueue();
}

function readBrowserReviews() {
  try {
    const value = JSON.parse(localStorage.getItem("fraud-demo-reviews") || "{}");
    return value && typeof value === "object" && !Array.isArray(value) ? value : {};
  } catch { return {}; }
}

function queueReviewIndex() {
  return Object.fromEntries(Object.entries(readBrowserReviews()).map(([id, review]) => [id, {
    review_status: review.review_status,
    updated_at: review.updated_at,
  }]));
}

async function loadConfig() {
  const response = await fetch("/api/config");
  const config = await response.json();
  if (!response.ok) throw new Error("Could not load app settings.");
  state.config = config;
  const label = document.getElementById("review-storage-label");
  if (label) label.textContent = config.browser_reviews ? "Saved in this browser" : "Saved on this computer";
}

async function loadQueue() {
  const requestNumber = ++state.request;
  elements["queue-body"].innerHTML = '<tr><td colspan="6" class="empty-cell">Updating queue…</td></tr>';
  const params = new URLSearchParams({
    type: elements["type-filter"].value || "All types",
    status: elements["status-filter"].value || "All statuses",
    capacity: elements["capacity-filter"].value || "1",
    q: elements.search.value.trim(),
    offset: String(state.offset),
    limit: String(state.limit),
  });
  if (state.config.browser_reviews) params.set("reviews", JSON.stringify(queueReviewIndex()));
  try {
    const response = await fetch(`/api/queue?${params}`);
    const data = await response.json();
    if (requestNumber !== state.request) return;
    if (!response.ok) throw new Error(data.error || "Could not load the review queue.");
    state.total = data.total_rows;
    elements["metric-total"].textContent = data.demo_transactions.toLocaleString("en-IN");
    elements["metric-queue"].textContent = data.total_rows.toLocaleString("en-IN");
    elements["metric-reviewed"].textContent = data.reviewed_cases.toLocaleString("en-IN");
    elements["metric-scope"].textContent = data.search_active ? "Matching transactions" : `${data.capacity}% review capacity · ${data.scope_count.toLocaleString("en-IN")} in scope`;
    elements["queue-count"].textContent = `${data.total_rows.toLocaleString("en-IN")} ${data.total_rows === 1 ? "item" : "items"}`;
    elements["queue-caption"].textContent = data.search_active ? "Search results across the selected payment type" : `Highest-ranked ${data.capacity}% in the selected type`;
    renderRows(data.rows);
    updatePagination(data);
    if (state.selectedId && !data.rows.some(row => row.transaction_id === state.selectedId)) {
      state.selectedId = null;
      showPlaceholder();
    }
  } catch (error) {
    showQueueMessage(error.message);
  }
}

function renderRows(rows) {
  const body = elements["queue-body"];
  body.replaceChildren();
  if (!rows.length) {
    const row = document.createElement("tr");
    const cell = makeCell("No transactions match these filters.", "empty-cell");
    cell.colSpan = 6;
    row.append(cell);
    body.append(row);
    return;
  }
  rows.forEach(item => {
    const row = document.createElement("tr");
    if (item.transaction_id === state.selectedId) row.classList.add("selected");
    const idCell = document.createElement("td");
    const button = document.createElement("button");
    button.className = "id-button";
    button.textContent = item.transaction_id;
    button.type = "button";
    button.addEventListener("click", () => loadCase(item.transaction_id));
    idCell.append(button);
    row.append(idCell);
    row.append(makeCell(item.transaction_type));
    row.append(makeCell(amount(item.transaction_amount), "amount-cell"));
    row.append(makeCell(item.transaction_timestamp));
    row.append(makeCell(Number(item.experimental_score).toFixed(4), "score-cell"));
    const statusCell = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `status-badge ${statusClass(item.review_status)}`;
    badge.textContent = item.review_status;
    statusCell.append(badge);
    row.append(statusCell);
    row.addEventListener("click", event => {
      if (event.target !== button) loadCase(item.transaction_id);
    });
    body.append(row);
  });
}

function updatePagination(data) {
  const start = data.total_rows ? data.offset + 1 : 0;
  const end = Math.min(data.offset + data.rows.length, data.total_rows);
  elements["page-label"].textContent = `${start}–${end} of ${data.total_rows.toLocaleString("en-IN")}`;
  elements.previous.disabled = data.offset === 0;
  elements.next.disabled = data.offset + data.limit >= data.total_rows;
}

async function loadCase(transactionId) {
  state.selectedId = transactionId;
  document.querySelectorAll("#queue-body tr").forEach(row => row.classList.remove("selected"));
  try {
    const response = await fetch(`/api/cases/${encodeURIComponent(transactionId)}`);
    const item = await response.json();
    if (!response.ok) throw new Error(item.error || "Could not load case details.");
    elements["detail-placeholder"].classList.add("hidden");
    elements["detail-content"].classList.remove("hidden");
    elements["detail-title"].textContent = item.transaction_id;
    elements["detail-status"].textContent = item.review_status;
    elements["detail-score"].textContent = Number(item.experimental_score).toFixed(4);
    elements["detail-amount"].textContent = amount(item.transaction_amount);
    elements["detail-time"].textContent = item.transaction_timestamp;
    elements["detail-type"].textContent = item.transaction_type;
    elements["detail-direction"].textContent = item.transaction_direction;
    elements["detail-category"].textContent = item.merchant_category;
    elements["detail-channel"].textContent = item.channel;
    elements["detail-state"].textContent = item.state;
    elements["detail-customer"].textContent = item.customer_id;
    const browserReview = state.config.browser_reviews ? readBrowserReviews()[transactionId] : null;
    elements["review-status"].value = browserReview?.review_status || item.review_status;
    elements["review-notes"].value = browserReview?.notes || item.notes || "";
    elements["save-message"].textContent = "";
  } catch (error) {
    elements["save-message"].textContent = error.message;
    elements["save-message"].classList.add("error");
  }
}

function showPlaceholder() {
  elements["detail-placeholder"].classList.remove("hidden");
  elements["detail-content"].classList.add("hidden");
  elements["detail-title"].textContent = "Select a transaction";
  elements["detail-status"].textContent = "—";
}

let searchTimer;
["type-filter", "status-filter", "capacity-filter"].forEach(id => {
  elements[id].addEventListener("change", () => { state.offset = 0; loadQueue(); });
});
elements.search.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => { state.offset = 0; loadQueue(); }, 250);
});
elements.previous.addEventListener("click", () => { state.offset = Math.max(0, state.offset - state.limit); loadQueue(); });
elements.next.addEventListener("click", () => { state.offset += state.limit; loadQueue(); });
elements["review-form"].addEventListener("submit", async event => {
  event.preventDefault();
  if (!state.selectedId) return;
  const button = elements["review-form"].querySelector("button[type='submit']");
  button.disabled = true;
  const message = elements["save-message"];
  message.textContent = "Saving…";
  message.classList.remove("error");
  try {
    if (state.config.browser_reviews) {
      const reviews = readBrowserReviews();
      reviews[state.selectedId] = {
        review_status: elements["review-status"].value,
        notes: elements["review-notes"].value.slice(0, 800),
        updated_at: new Date().toISOString(),
      };
      const entries = Object.entries(reviews).slice(-1000);
      localStorage.setItem("fraud-demo-reviews", JSON.stringify(Object.fromEntries(entries)));
      message.textContent = "Review saved in this browser.";
      elements["detail-status"].textContent = elements["review-status"].value;
      await loadQueue();
      return;
    }
    const response = await fetch("/api/reviews", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        transaction_id: state.selectedId,
        review_status: elements["review-status"].value,
        notes: elements["review-notes"].value,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Review could not be saved.");
    message.textContent = "Review saved on this computer.";
    elements["detail-status"].textContent = data.review_status;
    await loadQueue();
  } catch (error) {
    message.textContent = error.message;
    message.classList.add("error");
  } finally {
    button.disabled = false;
  }
});

elements["score-form"].addEventListener("submit", async event => {
  event.preventDefault();
  const form = elements["score-form"];
  const button = form.querySelector("button[type='submit']");
  const message = document.getElementById("score-message");
  const result = document.getElementById("score-result");
  button.disabled = true;
  message.textContent = "Checking…";
  result.classList.add("hidden");
  try {
    const payload = Object.fromEntries(new FormData(form).entries());
    const response = await fetch("/api/score", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not compare this transaction.");
    document.getElementById("result-type").textContent = `Payment type: ${data.transaction_type}`;
    document.getElementById("result-percentile").textContent = `Priority rank: ${data.queue_percentile} percentile`;
    document.getElementById("result-note").textContent = `${data.comparison} ${data.note}`;
    result.classList.remove("hidden");
    message.textContent = "";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

loadConfig().then(() => Promise.all([loadTypes(), loadScoreOptions()])).catch(error => {
  showQueueMessage(error.message);
});
