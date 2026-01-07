async function loadState() {
  const res = await fetch("/api/state");
  const data = await res.json();

  const monthLabel = document.getElementById("monthLabel");
  monthLabel.textContent = `Current month: ${data.month}`;

  // Apply state to buttons
  document.querySelectorAll(".cell").forEach((btn) => {
    const idx = Number(btn.dataset.index);
    const done = data.state[idx] === 1;
    btn.classList.toggle("done", done);
  });
}

async function saveToggle(idx, done) {
  await fetch("/api/toggle", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ idx, done }),
  });
}

function wireClicks() {
  document.querySelectorAll(".cell").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idx = Number(btn.dataset.index);
      const nowDone = !btn.classList.contains("done");

      // Update UI instantly
      btn.classList.toggle("done", nowDone);

      // Save to backend
      try {
        await saveToggle(idx, nowDone);
      } catch (e) {
        // If save fails, revert UI
        btn.classList.toggle("done", !nowDone);
        alert("Could not save. Is the server running?");
      }
    });
  });
}

wireClicks();
loadState();
