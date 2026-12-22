/* Dependent building -> location selector, photo preview, and live duplicate detection */

(function () {
  "use strict";

  const buildingSelect = document.getElementById("building_id");
  const locationSelect = document.getElementById("location_id");
  const categorySelect = document.getElementById("category_id");
  const titleInput = document.getElementById("title");
  const hintBox = document.getElementById("duplicate-hint-box");
  const hintList = document.getElementById("duplicate-hint-list");
  const photoInput = document.getElementById("photo");
  const photoPreview = document.getElementById("photo-preview");

  if (!buildingSelect || !locationSelect) return;

  // Store original location options for client-side filtering
  const allOptions = Array.from(locationSelect.options).slice(1).map((opt) => ({
    value: opt.value,
    text: opt.textContent,
    building: opt.dataset.building,
  }));

  function filterLocations() {
    const selectedBuilding = buildingSelect.value;
    const currentValue = locationSelect.value;

    locationSelect.innerHTML = '<option value="">Select specific room / location</option>';
    const filtered = selectedBuilding
      ? allOptions.filter((opt) => opt.building === selectedBuilding)
      : allOptions;

    filtered.forEach((opt) => {
      const el = document.createElement("option");
      el.value = opt.value;
      el.textContent = opt.text;
      el.dataset.building = opt.building;
      if (opt.value === currentValue) el.selected = true;
      locationSelect.appendChild(el);
    });
  }

  buildingSelect.addEventListener("change", () => {
    filterLocations();
    scheduleDuplicateCheck();
  });

  // Live photo preview
  if (photoInput && photoPreview) {
    photoInput.addEventListener("change", () => {
      const file = photoInput.files && photoInput.files[0];
      if (!file) {
        photoPreview.style.display = "none";
        return;
      }
      const reader = new FileReader();
      reader.onload = (e) => {
        photoPreview.src = e.target.result;
        photoPreview.style.display = "block";
      };
      reader.readAsDataURL(file);
    });
  }

  // Debounced live duplicate check
  let timer = null;
  function scheduleDuplicateCheck() {
    if (!hintBox || !hintList) return;
    clearTimeout(timer);
    timer = setTimeout(runDuplicateCheck, 350);
  }

  async function runDuplicateCheck() {
    const locId = locationSelect.value;
    const catId = categorySelect ? categorySelect.value : "";
    const title = titleInput ? titleInput.value.trim() : "";

    if (!locId || !catId) {
      hintBox.style.display = "none";
      return;
    }

    try {
      const params = new URLSearchParams({ location_id: locId, category_id: catId, title });
      const data = await window.CampusFix.fetchJson(`/api/v1/reports/check-duplicates?${params.toString()}`);
      const matches = (data.matches || []).filter((m) => m.similarity_score >= 55);
      if (!matches.length) {
        hintBox.style.display = "none";
        return;
      }

      hintList.innerHTML = matches
        .map(
          (m) =>
            `<li><a href="/reports/${encodeURIComponent(m.report_code)}" target="_blank" rel="noopener"><strong>${window.CampusFix.escapeHtml(
              m.report_code
            )}</strong></a> — ${window.CampusFix.escapeHtml(m.title)} (${Math.round(
              m.similarity_score
            )}% match, ${window.CampusFix.escapeHtml(m.status.replace("_", " "))})</li>`
        )
        .join("");
      hintBox.style.display = "block";
    } catch (_err) {
      hintBox.style.display = "none";
    }
  }

  locationSelect.addEventListener("change", scheduleDuplicateCheck);
  if (categorySelect) categorySelect.addEventListener("change", scheduleDuplicateCheck);
  if (titleInput) titleInput.addEventListener("input", scheduleDuplicateCheck);

  if (buildingSelect.value) {
    filterLocations();
  }
})();
