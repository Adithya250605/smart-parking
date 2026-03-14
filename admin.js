const totalAvailableEl = document.getElementById("admin-total-available");
const totalSlotsEl = document.getElementById("admin-total-slots");
const lastUpdatedEl = document.getElementById("admin-last-updated");

const setAllAvailableBtn = document.getElementById("admin-set-all-available");
const setAllOccupiedBtn = document.getElementById("admin-set-all-occupied");
const randomizeBtn = document.getElementById("admin-randomize");
const resetBtn = document.getElementById("admin-reset");

const zoneActionButtons = Array.from(document.querySelectorAll("[data-zone-action]"));

function formatTime(epochSeconds) {
  if (!epochSeconds) {
    return "--";
  }
  const date = new Date(epochSeconds * 1000);
  return date.toLocaleTimeString();
}

async function fetchState() {
  const response = await fetch("/api/state");
  if (!response.ok) {
    return;
  }
  const data = await response.json();

  totalAvailableEl.textContent = data.total_available;
  totalSlotsEl.textContent = data.total_slots;
  lastUpdatedEl.textContent = formatTime(data.last_updated);

  Object.entries(data.zones).forEach(([zone, available]) => {
    const zoneEl = document.getElementById(`admin-zone-${zone}-available`);
    if (zoneEl) {
      zoneEl.textContent = available;
    }
  });
}

async function setAll(occupied) {
  await fetch("/api/set_all", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ occupied }),
  });
  fetchState();
}

async function setZone(zone, occupied) {
  await fetch(`/api/set_zone/${zone}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ occupied }),
  });
  fetchState();
}

async function randomize() {
  await fetch("/api/randomize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ density: 0.55 }),
  });
  fetchState();
}

async function reset() {
  await fetch("/api/reset", { method: "POST" });
  fetchState();
}

setAllAvailableBtn.addEventListener("click", () => setAll(false));
setAllOccupiedBtn.addEventListener("click", () => setAll(true));
randomizeBtn.addEventListener("click", () => randomize());
resetBtn.addEventListener("click", () => reset());

zoneActionButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    const zone = btn.dataset.zone;
    const action = btn.dataset.zoneAction;
    setZone(zone, action === "occupied");
  });
});

fetchState();
setInterval(fetchState, 1500);
