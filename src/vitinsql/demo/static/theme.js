// Runs before the page is drawn, so the saved theme does not flash.
try {
  const saved = localStorage.getItem("vitinsql.theme");
  if (saved) document.documentElement.dataset.theme = saved;
} catch { /* storage is blocked: follow the system theme */ }
