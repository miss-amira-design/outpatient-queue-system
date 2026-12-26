// Dynamic AJAX available date & slot loader for the Appointment Booking page
document.addEventListener("DOMContentLoaded", function () {
  const doctorSelect = document.getElementById("id_doctor");
  const dateInput = document.getElementById("id_appointment_date");
  const slotSelect = document.getElementById("id_time_slot");
  const apiContainer = document.getElementById("booking-config");
  const datesBadgeList = document.getElementById("available-dates-badges");
  const slotHint = document.getElementById("slot-status-hint");

  if (!doctorSelect || !dateInput || !slotSelect || !apiContainer) {
    return;
  }

  const apiUrl = apiContainer.dataset.slotsUrl;

  function setHint(text, isError) {
    if (!slotHint) return;
    slotHint.textContent = text;
    slotHint.className = "form-text " + (isError ? "text-danger" : "text-muted");
  }

  async function loadSlots(preserveSelectedSlot) {
    const doctorId = doctorSelect.value;
    const dateVal = dateInput.value;
    const currentSlot = preserveSelectedSlot ? slotSelect.value : "";

    if (!doctorId) {
      slotSelect.innerHTML = '<option value="">Select a doctor first</option>';
      if (datesBadgeList) datesBadgeList.innerHTML = "";
      setHint("Choose a doctor to view available clinic dates.", false);
      return;
    }

    setHint("Loading available slots...", false);

    try {
      const params = new URLSearchParams({ doctor: doctorId });
      if (dateVal) params.append("date", dateVal);
      const response = await fetch(`${apiUrl}?${params.toString()}`, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });
      if (!response.ok) throw new Error("Failed to load slots");
      const data = await response.json();

      // Render quick-select date chips
      if (datesBadgeList) {
        datesBadgeList.innerHTML = "";
        if (data.dates && data.dates.length > 0) {
          const label = document.createElement("span");
          label.className = "small text-muted me-2";
          label.textContent = "Next available:";
          datesBadgeList.appendChild(label);

          data.dates.slice(0, 7).forEach(function (d) {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className =
              "btn btn-sm me-1 mb-1 " +
              (d === dateVal ? "btn-teal" : "btn-outline-secondary");
            btn.textContent = d;
            btn.addEventListener("click", function () {
              dateInput.value = d;
              loadSlots(false);
            });
            datesBadgeList.appendChild(btn);
          });
        } else {
          datesBadgeList.innerHTML =
            '<span class="small text-warning">No upcoming slots generated for this doctor yet.</span>';
        }
      }

      // Populate time slot dropdown
      slotSelect.innerHTML = "";
      if (!dateVal) {
        slotSelect.innerHTML = '<option value="">Select a date above</option>';
        setHint("Pick a date to see open time slots.", false);
        return;
      }

      if (data.slots && data.slots.length > 0) {
        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = "Select an available time slot";
        slotSelect.appendChild(placeholder);

        data.slots.forEach(function (s) {
          const opt = document.createElement("option");
          opt.value = s.id;
          opt.textContent = s.label;
          if (currentSlot && String(s.id) === String(currentSlot)) {
            opt.selected = true;
          }
          slotSelect.appendChild(opt);
        });
        setHint(`${data.slots.length} open slot(s) available in Room ${data.room}.`, false);
      } else {
        const emptyOpt = document.createElement("option");
        emptyOpt.value = "";
        emptyOpt.textContent = "No available slots for this date";
        slotSelect.appendChild(emptyOpt);
        setHint("Try clicking one of the available dates shown above.", true);
      }
    } catch (err) {
      setHint("Unable to load slots right now. Please try again.", true);
    }
  }

  doctorSelect.addEventListener("change", function () {
    loadSlots(false);
  });
  dateInput.addEventListener("change", function () {
    loadSlots(false);
  });

  // Initial hydrate if doctor or date is pre-selected via query string
  if (doctorSelect.value) {
    loadSlots(true);
  }
});
