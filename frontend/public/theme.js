// Before the page is drawn, so that it does not flash. A file, and not inline, because of the security policy.
try {
  const theme = localStorage.getItem("theme");
  if (theme) document.documentElement.dataset.theme = theme;
} catch {}
