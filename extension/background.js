// Downloads images and asks the local WebSight server to describe them.
// This runs here rather than in the page because pages may not call localhost.

const SERVER = 'http://127.0.0.1:5005'; // keep in step with PORT in server/app.py
const MAX_PARALLEL = 2;

const descriptions = new Map(); // image URL -> promise of its description
const waiting = [];
let running = 0;

// Runs a few tasks at a time, so a page with hundreds of images does not load them all at once.
function enqueue(task) {
  return new Promise((resolve, reject) => {
    waiting.push({ task, resolve, reject });
    runNext();
  });
}

function runNext() {
  while (running < MAX_PARALLEL && waiting.length > 0) {
    const { task, resolve, reject } = waiting.shift();
    running += 1;
    task()
      .then(resolve, reject)
      .finally(() => {
        running -= 1;
        runNext();
      });
  }
}

async function isServerRunning() {
  try {
    return (await fetch(`${SERVER}/health_check`)).ok;
  } catch {
    return false;
  }
}

async function requestDescription(url) {
  if (!(await isServerRunning())) throw new Error('The WebSight server is not running');
  // Cookies are needed for images on sites where the user is signed in.
  const image = await fetch(url, { credentials: 'include' });
  if (!image.ok) throw new Error(`The image could not be downloaded (${image.status})`);
  const blob = await image.blob();
  const reply = await fetch(`${SERVER}/process_image`, {
    method: 'POST',
    headers: { 'Content-Type': blob.type.startsWith('image/') ? blob.type : 'image/unknown' },
    body: blob,
  });
  const result = await reply.json();
  if (!reply.ok) throw new Error(result.error);
  return result.text;
}

function describe(url) {
  if (!descriptions.has(url)) {
    const description = enqueue(() => requestDescription(url));
    descriptions.set(url, description);
    description.catch(() => descriptions.delete(url)); // allow another try later
  }
  return descriptions.get(url);
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'describe') {
    describe(message.url).then(
      (text) => sendResponse({ text }),
      (error) => sendResponse({ error: error.message }),
    );
  } else if (message.type === 'server-status') {
    isServerRunning().then(sendResponse);
  }
  return true; // the response is sent later
});
