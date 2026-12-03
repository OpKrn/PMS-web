const panels = [...document.querySelectorAll("[data-panel]")];
const navLinks = [...document.querySelectorAll("[data-view]")];
const crumb = document.querySelector("#crumb");
const sidebar = document.querySelector("#sidebar");
const menuButton = document.querySelector("#menu-button");
const searchInput = document.querySelector("#search-input");
const statusFilter = document.querySelector("#status-filter");
const requestDialog = document.querySelector("#request-dialog");
const requestForm = document.querySelector("#request-form");
const toast = document.querySelector("#toast");
let toastTimer;

function showView(name) {
  const selected = panels.find((panel) => panel.dataset.panel === name) || panels[0];
  for (const panel of panels) {
    const active = panel === selected;
    panel.hidden = !active;
    panel.classList.toggle("active", active);
  }
  for (const link of navLinks) {
    const active = link.dataset.view === selected.dataset.panel;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  crumb.textContent = selected.querySelector("h1").childNodes[0].textContent.trim();
  document.title = `${crumb.textContent} — CampusProcure`;
  applyFilters();
  sidebar.classList.remove("open");
  menuButton.setAttribute("aria-expanded", "false");
}

function applyFilters() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  const activePanel = panels.find((panel) => panel.classList.contains("active"));
  if (!activePanel) return;
  const status = activePanel.dataset.panel === "requisitions"
    ? statusFilter?.value.toLocaleLowerCase() || ""
    : "";
  for (const table of activePanel.querySelectorAll(".searchable")) {
    let visibleRows = 0;
    for (const row of table.rows) {
      const matchesText = row.textContent.toLocaleLowerCase().includes(query);
      const matchesStatus = !status || row.querySelector(".status")?.textContent.trim().toLocaleLowerCase() === status;
      row.hidden = !(matchesText && matchesStatus);
      if (!row.hidden) visibleRows += 1;
    }
    const emptyState = table.closest(".table-wrap")?.querySelector(".empty-state");
    if (emptyState) emptyState.hidden = visibleRows > 0;
  }
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("visible"), 4200);
}

for (const link of navLinks) {
  link.addEventListener("click", (event) => {
    event.preventDefault();
    const target = link.dataset.view;
    history.replaceState(null, "", `#${target}`);
    showView(target);
  });
}

document.querySelectorAll("[data-open-request]").forEach((button) => {
  button.addEventListener("click", () => requestDialog.showModal());
});
document.querySelectorAll("[data-close-request]").forEach((button) => {
  button.addEventListener("click", () => requestDialog.close());
});
requestDialog.addEventListener("click", (event) => {
  if (event.target === requestDialog) requestDialog.close();
});
requestForm.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!requestForm.reportValidity()) return;
  requestDialog.close();
  requestForm.reset();
  showToast("Preview only — this request was not saved or sent.");
});
searchInput.addEventListener("input", applyFilters);
searchInput.parentElement.addEventListener("click", () => {
  if (window.matchMedia("(max-width: 540px)").matches) {
    searchInput.parentElement.classList.add("expanded");
    searchInput.focus();
  }
});
searchInput.addEventListener("blur", () => {
  if (!searchInput.value) searchInput.parentElement.classList.remove("expanded");
});
statusFilter?.addEventListener("change", applyFilters);
menuButton.addEventListener("click", () => {
  const open = sidebar.classList.toggle("open");
  menuButton.setAttribute("aria-expanded", String(open));
});
document.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    searchInput.focus();
  }
});

showView(location.hash.slice(1) || "dashboard");
