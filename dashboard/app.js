/**
 * app.js — Dashboard logic for the Tamil Nadu Business Leads viewer.
 *
 * Features:
 *  - Load JSON via drag-and-drop or file picker
 *  - Stats bar: total, no-website, has-website, cities, categories
 *  - Filter by text search, city, category, website status
 *  - Sortable columns (click header to toggle asc/desc)
 *  - Paginated table (50 rows/page)
 *  - CSV export of filtered results
 *
 * v2: Fixed sticky header, sort icons, website cell rendering
 */

"use strict";

// ── State ─────────────────────────────────────────────────────────────────
let allRecords = [];
let filtered = [];
let currentPage = 1;
const PAGE_SIZE = 50;
let sortCol = "";
let sortDir = "asc";  // "asc" | "desc"

// ── DOM refs ──────────────────────────────────────────────────────────────
const dropZone = document.getElementById("drop-zone");
const tableWrap = document.getElementById("table-wrap");
const statsBar = document.getElementById("stats-bar");
const toolbar = document.getElementById("toolbar");
const tableBody = document.getElementById("table-body");
const pagination = document.getElementById("pagination");
const searchInput = document.getElementById("search-input");
const filterStatus = document.getElementById("filter-status");
const filterCity = document.getElementById("filter-city");
const filterCategory = document.getElementById("filter-category");
const recordsCount = document.getElementById("records-count");
const fileInput = document.getElementById("file-input");
const fileTrigger = document.getElementById("file-trigger");
const btnLoadFile = document.getElementById("btn-load-file");
const btnExportCsv = document.getElementById("btn-export-csv");

// ── Entry: load file ──────────────────────────────────────────────────────
btnLoadFile.addEventListener("click", () => fileTrigger.click());
fileInput.addEventListener("change", e => readFile(e.target.files[0]));
fileTrigger.addEventListener("change", e => readFile(e.target.files[0]));

// Drag-and-drop
dropZone.addEventListener("dragover", e => {
  e.preventDefault();
  dropZone.classList.add("dragover");
});
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
dropZone.addEventListener("drop", e => {
  e.preventDefault();
  dropZone.classList.remove("dragover");
  readFile(e.dataTransfer.files[0]);
});
dropZone.addEventListener("click", () => fileInput.click());

function readFile(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = e => {
    try {
      const data = JSON.parse(e.target.result);
      if (!Array.isArray(data)) throw new Error("Expected a JSON array.");
      loadData(data);
    } catch (err) {
      alert("❌ Could not parse file:\n" + err.message);
    }
  };
  reader.readAsText(file);
}

// ── Load data & initialise ────────────────────────────────────────────────
function loadData(records) {
  allRecords = records;

  // Show UI sections
  dropZone.hidden = true;
  statsBar.hidden = false;
  toolbar.hidden = false;
  tableWrap.hidden = false;

  // Populate filter dropdowns
  populateDropdowns(records);

  // Render
  applyFiltersAndRender();
}

function populateDropdowns(records) {
  const cities = [...new Set(records.map(r => r.City).filter(Boolean))].sort();
  const cats = [...new Set(records.map(r => r.Category).filter(Boolean))].sort();

  filterCity.innerHTML = '<option value="">All Cities</option>' +
    cities.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join("");

  filterCategory.innerHTML = '<option value="">All Categories</option>' +
    cats.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join("");
}

// ── Filters ───────────────────────────────────────────────────────────────
[searchInput, filterStatus, filterCity, filterCategory].forEach(el =>
  el.addEventListener("input", () => { currentPage = 1; applyFiltersAndRender(); })
);

function applyFiltersAndRender() {
  const q = searchInput.value.toLowerCase().trim();
  const status = filterStatus.value;
  const city = filterCity.value;
  const cat = filterCategory.value;

  filtered = allRecords.filter(r => {
    if (status && r.Website_Status !== status) return false;
    if (city && r.City !== city) return false;
    if (cat && r.Category !== cat) return false;
    if (q) {
      const haystack = [
        r.Business_Name, r.Category, r.City,
        r.Address, r.Phone_Number, r.Website
      ].join(" ").toLowerCase();
      if (!haystack.includes(q)) return false;
    }
    return true;
  });

  // Sort
  if (sortCol) {
    filtered.sort((a, b) => {
      const av = (a[sortCol] ?? "").toString().toLowerCase();
      const bv = (b[sortCol] ?? "").toString().toLowerCase();
      const num_a = parseFloat(av), num_b = parseFloat(bv);
      const cmp = (!isNaN(num_a) && !isNaN(num_b))
        ? num_a - num_b
        : av.localeCompare(bv);
      return sortDir === "asc" ? cmp : -cmp;
    });
  }

  updateStats();
  renderTable();
  renderPagination();
}

// ── Stats ─────────────────────────────────────────────────────────────────
function updateStats() {
  const total = allRecords.length;
  const noWebsite = allRecords.filter(r => r.Website_Status === "No Website").length;
  const hasWebsite = total - noWebsite;
  const cities = new Set(allRecords.map(r => r.City).filter(Boolean)).size;
  const cats = new Set(allRecords.map(r => r.Category).filter(Boolean)).size;

  document.getElementById("stat-total").textContent = total.toLocaleString();
  document.getElementById("stat-no-website").textContent = noWebsite.toLocaleString();
  document.getElementById("stat-has-website").textContent = hasWebsite.toLocaleString();
  document.getElementById("stat-cities").textContent = cities;
  document.getElementById("stat-categories").textContent = cats;

  recordsCount.textContent = `${filtered.length.toLocaleString()} records`;
}

// ── Table rendering ────────────────────────────────────────────────────────
function renderTable() {
  const start = (currentPage - 1) * PAGE_SIZE;
  const page = filtered.slice(start, start + PAGE_SIZE);

  if (page.length === 0) {
    tableBody.innerHTML = `
      <tr>
        <td colspan="9" class="empty-state">No records match the current filters.</td>
      </tr>`;
    return;
  }

  tableBody.innerHTML = page.map(r => {
    const noWeb = r.Website_Status === "No Website" ||
      !r.Website ||
      r.Website === "No Website" ||
      r.Website === "";
    const stars = ratingStars(r.Rating);
    const website = (r.Website && r.Website !== "No Website") ? r.Website : "";
    const webCell = !noWeb && website
      ? `<a class="link-web" href="${esc(website)}" target="_blank" rel="noopener">${esc(domainOnly(website))}</a>`
      : `<span class="no-website-text">—</span>`;
    const mapCell = r.Google_Maps_Link
      ? `<a class="link-map" href="${esc(r.Google_Maps_Link)}" target="_blank" rel="noopener" title="Open in Google Maps">🗺️</a>`
      : "—";
    const phone = r.Phone_Number || "—";
    const rating = r.Rating || "";
    const reviews = r.Number_of_Reviews
      ? Number(r.Number_of_Reviews).toLocaleString()
      : "—";

    return `
      <tr class="${noWeb ? "no-website-row" : ""}">
        <td class="cell-name">
          ${esc(r.Business_Name || "Unknown")}
          <small>${esc(r.Address || "")}</small>
        </td>
        <td><span class="badge badge-cat">${esc(r.Category || "")}</span></td>
        <td>${esc(r.City || "")}</td>
        <td style="white-space:nowrap">${esc(phone)}</td>
        <td>
          <span class="stars">${stars}</span>
          <span style="color:var(--text-dim);font-size:0.75rem;margin-left:2px">${rating}</span>
        </td>
        <td style="color:var(--text-dim);text-align:right;padding-right:20px">${reviews}</td>
        <td>
          <span class="badge ${noWeb ? "badge-red" : "badge-green"}">
            ${noWeb ? "⚠ No Website" : "✓ Has Website"}
          </span>
        </td>
        <td>${webCell}</td>
        <td style="text-align:center">${mapCell}</td>
      </tr>`;
  }).join("");
}

function ratingStars(rating) {
  if (!rating) return "—";
  const n = Math.round(parseFloat(rating));
  return "★".repeat(Math.min(n, 5)) + "☆".repeat(Math.max(0, 5 - n));
}

function domainOnly(url) {
  try { return new URL(url).hostname.replace("www.", ""); }
  catch { return url; }
}

// ── Sorting ────────────────────────────────────────────────────────────────
document.querySelectorAll("th.sortable").forEach(th => {
  th.addEventListener("click", () => {
    const col = th.dataset.col;
    if (sortCol === col) {
      sortDir = sortDir === "asc" ? "desc" : "asc";
    } else {
      sortCol = col;
      sortDir = "asc";
    }
    // Update all headers — reset icons then set active
    document.querySelectorAll("th.sortable").forEach(h => {
      h.classList.remove("asc", "desc");
      const icon = h.querySelector(".sort-icon");
      if (icon) icon.textContent = " ↕";
    });
    th.classList.add(sortDir);
    const activeIcon = th.querySelector(".sort-icon");
    if (activeIcon) activeIcon.textContent = sortDir === "asc" ? " ▲" : " ▼";
    currentPage = 1;
    applyFiltersAndRender();
  });
});

// ── Pagination ────────────────────────────────────────────────────────────
function renderPagination() {
  const totalPages = Math.ceil(filtered.length / PAGE_SIZE);
  if (totalPages <= 1) { pagination.innerHTML = ""; return; }

  let html = "";

  // Prev button
  html += `<button class="page-btn" ${currentPage === 1 ? "disabled" : ""}
             onclick="goPage(${currentPage - 1})">‹ Prev</button>`;

  // Page numbers (show up to 7 around current)
  const range = pageRange(currentPage, totalPages);
  range.forEach(p => {
    if (p === "…") {
      html += `<span style="padding:7px 6px;color:var(--text-dim)">…</span>`;
    } else {
      html += `<button class="page-btn ${p === currentPage ? "active" : ""}"
                 onclick="goPage(${p})">${p}</button>`;
    }
  });

  // Next button
  html += `<button class="page-btn" ${currentPage === totalPages ? "disabled" : ""}
             onclick="goPage(${currentPage + 1})">Next ›</button>`;

  pagination.innerHTML = html;
}

function pageRange(current, total) {
  // Always show first, last, and pages around current
  const delta = 2;
  const range = new Set([1, total]);
  for (let i = Math.max(2, current - delta); i <= Math.min(total - 1, current + delta); i++) {
    range.add(i);
  }
  const sorted = [...range].sort((a, b) => a - b);
  const result = [];
  let prev = 0;
  for (const p of sorted) {
    if (p - prev > 1) result.push("…");
    result.push(p);
    prev = p;
  }
  return result;
}

function goPage(n) {
  const totalPages = Math.ceil(filtered.length / PAGE_SIZE);
  currentPage = Math.max(1, Math.min(n, totalPages));
  renderTable();
  renderPagination();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

// ── CSV export ────────────────────────────────────────────────────────────
btnExportCsv.addEventListener("click", () => {
  if (!filtered.length) return alert("No data to export.");
  const fields = [
    "Business_Name", "Category", "City", "Address",
    "Phone_Number", "Rating", "Number_of_Reviews",
    "Website", "Website_Status", "Google_Maps_Link"
  ];
  const lines = [
    fields.join(","),
    ...filtered.map(r =>
      fields.map(f => `"${(r[f] ?? "").toString().replace(/"/g, '""')}"`).join(",")
    )
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "tamilnadu_business_leads_filtered.csv";
  a.click();
});

// ── Helpers ───────────────────────────────────────────────────────────────
function esc(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
