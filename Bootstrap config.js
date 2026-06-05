// AgriGuard v2.1 Bootstrap Config
document.addEventListener('DOMContentLoaded', () => {
  // Init all Bootstrap tooltips
  document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach(el => {
    try { new bootstrap.Tooltip(el); } catch(e) {}
  });
  // Init all Bootstrap popovers
  document.querySelectorAll('[data-bs-toggle="popover"]').forEach(el => {
    try { new bootstrap.Popover(el); } catch(e) {}
  });
});