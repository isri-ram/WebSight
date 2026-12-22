const status = document.getElementById('status');
const button = document.getElementById('scan');

function show(text) {
  if (status.textContent !== text) status.textContent = text; // screen readers announce changes
}

async function askPage(type) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return chrome.tabs.sendMessage(tab.id, { type }).catch(() => null);
}

async function refresh() {
  const [serverRunning, counts] = await Promise.all([
    chrome.runtime.sendMessage({ type: 'server-status' }),
    askPage('status'),
  ]);
  button.disabled = !serverRunning || !counts;
  if (!serverRunning) {
    show('The WebSight server is not running. Start it with: python server/app.py');
  } else if (!counts) {
    show('WebSight cannot read this page. Reload it, or try another page.');
  } else {
    const parts = [`${counts.described} described`];
    if (counts.pending) parts.push(`${counts.pending} in progress`);
    if (counts.failed) parts.push(`${counts.failed} failed`);
    show(`Images on this page: ${parts.join(', ')}.`);
  }
}

button.addEventListener('click', async () => {
  await askPage('scan');
  refresh();
});

refresh();
setInterval(refresh, 1000);
