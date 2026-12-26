// Global helper behaviors for MedCare Outpatient Queue Management System
document.addEventListener("DOMContentLoaded", function () {
  // Auto-dismiss non-error alerts after 5 seconds
  document.querySelectorAll(".alert.auto-dismiss").forEach(function (alertEl) {
    setTimeout(function () {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(alertEl);
      bsAlert.close();
    }, 5000);
  });

  // Confirmation prompt for sensitive action forms
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      const msg = form.getAttribute("data-confirm") || "Are you sure?";
      if (!window.confirm(msg)) {
        e.preventDefault();
      }
    });
  });
});
