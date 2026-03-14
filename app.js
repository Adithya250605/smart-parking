const state = {
  refreshTimer: null,
  autoTimer: null,
};

const totalAvailableEl = document.getElementById("total-available");
const totalSlotsEl = document.getElementById("total-slots");
const lastUpdatedEl = document.getElementById("last-updated");
const randomizeBtn = document.getElementById("randomize-btn");
const resetBtn = document.getElementById("reset-btn");
const autoToggle = document.getElementById("auto-toggle");
const densityInput = document.getElementById("density");
const densityValue = document.getElementById("density-value");

const slotButtons = Array.from(document.querySelectorAll(".slot"));
const slotMap = new Map();
slotButtons.forEach((btn) => {
  const slotId = btn.dataset.slot;
  if (!slotMap.has(slotId)) {
    slotMap.set(slotId, []);
  }
  slotMap.get(slotId).push(btn);
});

const viewButtons = Array.from(document.querySelectorAll("[data-view-btn]"));
const viewSections = Array.from(document.querySelectorAll("[data-view-section]"));

function formatTime(epochSeconds) {
  if (!epochSeconds) {
    return "--";
  }
  const date = new Date(epochSeconds * 1000);
  return date.toLocaleTimeString();
}

function updateDensityLabel() {
  densityValue.textContent = `${densityInput.value}%`;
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
    const zoneEl = document.getElementById(`zone-${zone}-available`);
    if (zoneEl) {
      zoneEl.textContent = available;
    }
  });

  data.slots.forEach((slot) => {
    const buttons = slotMap.get(slot.slot_id) || [];
    buttons.forEach((btn) => {
      btn.classList.remove("available", "occupied", "unknown");
      btn.classList.add(slot.occupied ? "occupied" : "available");
      const statusEl = btn.querySelector(".slot-status");
      if (statusEl) {
        statusEl.textContent = slot.occupied ? "Occupied" : "Available";
      }
    });
  });
}

async function toggleSlot(slotId) {
  await fetch(`/api/toggle/${slotId}`, { method: "POST" });
  fetchState();
}

async function randomize() {
  const density = Number(densityInput.value) / 100;
  await fetch("/api/randomize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ density }),
  });
  fetchState();
}

async function reset() {
  await fetch("/api/reset", { method: "POST" });
  fetchState();
}

function startAuto() {
  stopAuto();
  state.autoTimer = setInterval(() => {
    randomize();
  }, 4000);
}

function stopAuto() {
  if (state.autoTimer) {
    clearInterval(state.autoTimer);
    state.autoTimer = null;
  }
}

slotButtons.forEach((btn) => {
  btn.addEventListener("click", () => toggleSlot(btn.dataset.slot));
});

viewButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    const view = btn.dataset.viewBtn;
    viewSections.forEach((section) => {
      section.classList.toggle("hidden", section.dataset.viewSection !== view);
    });
    viewButtons.forEach((button) => {
      button.classList.toggle("active", button.dataset.viewBtn === view);
    });
  });
});

randomizeBtn.addEventListener("click", () => randomize());
resetBtn.addEventListener("click", () => reset());

autoToggle.addEventListener("change", (event) => {
  if (event.target.checked) {
    startAuto();
  } else {
    stopAuto();
  }
});

densityInput.addEventListener("input", updateDensityLabel);

updateDensityLabel();
fetchState();
state.refreshTimer = setInterval(fetchState, 1000);
