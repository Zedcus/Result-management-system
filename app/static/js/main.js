document.addEventListener('DOMContentLoaded', function () {
  const sidebar = document.getElementById('appSidebar');
  const backdrop = document.getElementById('sidebarBackdrop');
  const toggle = document.getElementById('sidebarToggle');

  function closeSidebar() {
    if (sidebar) sidebar.classList.remove('open');
    if (backdrop) backdrop.classList.remove('show');
  }

  if (toggle && sidebar) {
    toggle.addEventListener('click', function () {
      sidebar.classList.toggle('open');
      if (backdrop) backdrop.classList.toggle('show');
    });
  }

  if (backdrop) {
    backdrop.addEventListener('click', closeSidebar);
  }

  document.querySelectorAll('[data-dropdown-toggle]').forEach(function (trigger) {
    trigger.addEventListener('click', function (event) {
      event.preventDefault();
      const dropdown = trigger.closest('.dropdown');
      document.querySelectorAll('.dropdown.open').forEach(function (openDropdown) {
        if (openDropdown !== dropdown) openDropdown.classList.remove('open');
      });
      if (dropdown) dropdown.classList.toggle('open');
    });
  });

  document.addEventListener('click', function (event) {
    if (!event.target.closest('.dropdown')) {
      document.querySelectorAll('.dropdown.open').forEach(function (dropdown) {
        dropdown.classList.remove('open');
      });
    }
  });

  document.querySelectorAll('[data-bs-toggle="modal"]').forEach(function (trigger) {
    trigger.addEventListener('click', function (event) {
      event.preventDefault();
      const target = document.querySelector(trigger.getAttribute('data-bs-target'));
      if (target) target.classList.add('show');
    });
  });

  document.querySelectorAll('.modal').forEach(function (modal) {
    modal.addEventListener('click', function (event) {
      if (event.target === modal || event.target.matches('[data-bs-dismiss="modal"], .btn-close')) {
        modal.classList.remove('show');
      }
    });
  });

  document.querySelectorAll('.btn-close').forEach(function (button) {
    button.addEventListener('click', function () {
      const alert = button.closest('.alert');
      if (alert) alert.remove();
    });
  });

  document.querySelectorAll('input[type=file]').forEach(function (input) {
    input.addEventListener('change', function () {
      const file = input.files[0];
      if (file && file.size > 2 * 1024 * 1024) {
        window.alert('CSV file must be 2MB or smaller.');
        input.value = '';
      }
    });
  });

  document.querySelectorAll('.alert:not(.alert-permanent)').forEach(function (alert) {
    window.setTimeout(function () {
      alert.remove();
    }, 6000);
  });

  document.querySelectorAll('.activity-bar[data-width]').forEach(function (bar) {
    const width = Math.max(0, Math.min(100, Number(bar.dataset.width) || 0));
    bar.style.width = width + '%';
  });
});
