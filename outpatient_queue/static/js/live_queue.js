// Live polling script for the public Queue Board and individual Digital Queue Ticket page
document.addEventListener("DOMContentLoaded", function () {
  // 1. Live Queue Board polling
  const boardContainer = document.getElementById("live-board-grid");
  if (boardContainer) {
    const apiUrl = boardContainer.dataset.apiUrl;
    const pollSeconds = Math.max(3, parseInt(boardContainer.dataset.pollSeconds || "5", 10));
    const lastUpdatedEl = document.getElementById("last-updated-time");
    const doctorFilter = boardContainer.dataset.doctorId || "";

    function escapeHtml(str) {
      const div = document.createElement("div");
      div.textContent = str == null ? "" : String(str);
      return div.innerHTML;
    }

    function renderBoardCard(board) {
      const servingHtml = board.serving
        ? `<div class="queue-number-display text-primary">${escapeHtml(board.serving.ticket_code)}</div>
           <div class="small text-muted mt-1">Now Serving: <strong>${escapeHtml(board.serving.patient_initials)}</strong></div>`
        : `<div class="queue-number-display text-muted">—</div>
           <div class="small text-muted mt-1">Waiting for next call</div>`;

      const waitingRows = board.waiting.length
        ? board.waiting
            .map(
              (item) => `
              <li class="list-group-item d-flex justify-content-between align-items-center px-0 py-2">
                <span class="fw-bold text-teal">${escapeHtml(item.ticket_code)}</span>
                <span class="text-muted small">${escapeHtml(item.patient_initials)}</span>
              </li>`
            )
            .join("")
        : '<li class="list-group-item text-muted small px-0 py-2">No patients waiting</li>';

      return `
        <div class="col-md-6 col-xl-4">
          <div class="med-card h-100 p-4 d-flex flex-column">
            <div class="d-flex justify-content-between align-items-start mb-3">
              <div>
                <span class="badge bg-teal-subtle mb-1">${escapeHtml(board.department)}</span>
                <h5 class="fw-bold mb-0">${escapeHtml(board.doctor_name)}</h5>
                <small class="text-muted">Room ${escapeHtml(board.room_number)}</small>
              </div>
              <span class="badge bg-light text-dark border">Waiting: ${board.waiting_count}</span>
            </div>

            <div class="text-center bg-light rounded-3 py-3 px-2 mb-3 border">
              <div class="text-uppercase small fw-semibold text-muted mb-1">Currently Serving</div>
              ${servingHtml}
            </div>

            <div class="mt-auto">
              <div class="small fw-semibold text-uppercase text-muted mb-1">Next in Line</div>
              <ul class="list-group list-group-flush mb-2">
                ${waitingRows}
              </ul>
              <div class="d-flex justify-content-between small text-muted pt-2 border-top">
                <span>Completed: <strong>${board.completed_count}</strong></span>
                <span>Skipped: <strong>${board.skipped_count}</strong></span>
              </div>
            </div>
          </div>
        </div>`;
    }

    async function pollLiveBoard() {
      try {
        const url = doctorFilter
          ? `${apiUrl}?doctor=${encodeURIComponent(doctorFilter)}`
          : apiUrl;
        const response = await fetch(url, { cache: "no-store" });
        if (!response.ok) return;
        const data = await response.json();
        if (lastUpdatedEl) {
          lastUpdatedEl.textContent = data.updated_at;
        }
        if (data.boards && data.boards.length > 0) {
          boardContainer.innerHTML = data.boards.map(renderBoardCard).join("");
        } else {
          boardContainer.innerHTML =
            '<div class="col-12"><div class="med-card p-5 text-center text-muted">No active outpatient queues to display right now.</div></div>';
        }
      } catch (err) {
        // Keep last good state silently on transient network hiccups
      }
    }

    setInterval(pollLiveBoard, pollSeconds * 1000);
  }

  // 2. Individual Digital Queue Ticket polling
  const ticketMonitor = document.getElementById("ticket-live-monitor");
  if (ticketMonitor) {
    const apiUrl = ticketMonitor.dataset.apiUrl;
    const pollSeconds = Math.max(3, parseInt(ticketMonitor.dataset.pollSeconds || "5", 10));
    const statusBadge = document.getElementById("ticket-status-badge");
    const posEl = document.getElementById("ticket-position");
    const aheadEl = document.getElementById("ticket-ahead");
    const servingEl = document.getElementById("ticket-now-serving");
    const updatedEl = document.getElementById("ticket-updated-at");

    async function pollTicket() {
      try {
        const response = await fetch(apiUrl, { cache: "no-store" });
        if (!response.ok) return;
        const data = await response.json();
        if (statusBadge) {
          statusBadge.className = `badge fs-6 px-3 py-2 ${data.badge_class}`;
          statusBadge.textContent = data.status_display;
        }
        if (posEl) posEl.textContent = data.position > 0 ? `#${data.position}` : "—";
        if (aheadEl) aheadEl.textContent = data.patients_ahead;
        if (servingEl) servingEl.textContent = data.now_serving_code;
        if (updatedEl) updatedEl.textContent = data.updated_at;
      } catch (err) {
        // Silent retry on next tick
      }
    }

    setInterval(pollTicket, pollSeconds * 1000);
  }
});
