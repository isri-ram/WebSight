// Finds images without alt text and fills in a description.

const MIN_SIZE = 48; // pixels; smaller images are usually icons or tracking pixels

const described = new WeakMap(); // image element -> URL its description belongs to
const counts = { described: 0, pending: 0, failed: 0 };

function needsDescription(image) {
  const url = image.currentSrc;
  if (!/^(https?|data):/.test(url) || described.get(image) === url) return false;
  // An existing alt is the author's choice. An empty one marks the image as decorative.
  if (image.hasAttribute('alt') && !described.has(image)) return false;
  if (image.hasAttribute('aria-label') || image.hasAttribute('aria-labelledby')) return false;
  if (['none', 'presentation'].includes(image.getAttribute('role'))) return false;
  if (image.closest('[aria-hidden="true"]')) return false;
  return image.naturalWidth >= MIN_SIZE && image.naturalHeight >= MIN_SIZE;
}

async function describe(image) {
  if (!needsDescription(image)) return;
  const url = image.currentSrc;
  described.set(image, url);
  counts.pending += 1;
  // Sending fails if the extension was updated while this page was open.
  const reply = await chrome.runtime.sendMessage({ type: 'describe', url }).catch(() => null);
  counts.pending -= 1;
  if (!reply?.text) {
    described.delete(image); // allow another try later
    counts.failed += 1;
  } else if (image.currentSrc === url) {
    image.alt = reply.text;
    image.dataset.websight = 'generated';
    counts.described += 1;
  }
}

function scan() {
  counts.failed = 0;
  for (const image of document.images) {
    if (image.complete) describe(image);
  }
}

// Images that finish loading later: lazy loading, infinite scroll, carousels.
document.addEventListener(
  'load',
  (event) => {
    if (event.target instanceof HTMLImageElement) describe(event.target);
  },
  true,
);

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'scan') scan();
  sendResponse(counts);
});

scan();
