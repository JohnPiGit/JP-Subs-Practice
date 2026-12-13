/**
 * Client-side logic for the episode practice page:
 * 1. Immediate click / Enter toggling of translation black bars.
 * 2. Strict tabindex lockdown so only translation boxes are Tab-focusable.
 * 3. Mounting llmer.js config and per-line submission boxes with response dropdowns.
 */

const CONFIG_STORAGE_KEY = 'subpractice_llmer_config';
const FOCUSABLE_SELECTOR = 'a[href], button, input, select, textarea, summary, [tabindex]';

/**
 * Remove all elements inside `root` (except translation cells) from Tab order.
 */
function disableTabbingInside(root) {
  if (!root) return;
  const targets = root.querySelectorAll(FOCUSABLE_SELECTOR);
  for (const el of targets) {
    if (!el.classList.contains('translation-cell')) {
      el.setAttribute('tabindex', '-1');
    }
  }
}

/**
 * Keep dynamically inserted llmer.js controls out of the Tab order.
 */
function enforceNonTabbableSubtree(container) {
  disableTabbingInside(container);
  const observer = new MutationObserver(() => disableTabbingInside(container));
  observer.observe(container, { childList: true, subtree: true });
}

/**
 * Immediately toggle a translation cell between hidden and revealed.
 */
function toggleTranslation(cell) {
  const revealed = cell.classList.toggle('revealed');
  cell.setAttribute('aria-expanded', revealed ? 'true' : 'false');
}

/**
 * Attach click and Enter key handlers to all translation cells.
 */
function setupTranslationSpoilers() {
  const cells = document.querySelectorAll('.translation-cell');
  for (const cell of cells) {
    cell.addEventListener('click', () => toggleTranslation(cell));
    cell.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        toggleTranslation(cell);
      }
    });
  }
}

/**
 * Format a single stanza with both Japanese text and English translation.
 */
function formatStanza(stanza) {
  return `Japanese: ${stanza.japanese}\nTranslation: ${stanza.translation}`;
}

/**
 * Build the system prompt with episode summary, +-5 surrounding stanzas,
 * and the target stanza.
 */
function buildLineSystemPrompt(episodeData, index) {
  const start = Math.max(0, index - 5);
  const end = index + 6; // +6 so index + 5 is included
  const surrounding = episodeData.translations
    .slice(start, end)
    .map((stanza, offset) => `[${start + offset + 1}]\n${formatStanza(stanza)}`)
    .join('\n\n');

  const currentStanza = formatStanza(episodeData.translations[index]);

  return [
    'The following is some context about a Japanese episode that has been translated to English. The user is practicing their reading comprehension in Japanese and will ask a question about the following stanza.',
    '',
    '## Episode Summary',
    episodeData.summary,
    '',
    '## Surrounding Stanzas',
    surrounding,
    '',
    '## Stanza in Question',
    currentStanza,
  ].join('\n');
}

/**
 * Wrap llmer's chat history inside a collapsible dropdown that opens on submission.
 */
function attachResponseDropdown(submissionEl) {
  const historyEl = submissionEl.querySelector('.chat-history');
  if (!historyEl) return;

  const dropdown = document.createElement('details');
  dropdown.className = 'llm-response-dropdown hidden';

  const summary = document.createElement('summary');
  summary.textContent = 'LLM Response';
  summary.setAttribute('tabindex', '-1');

  dropdown.appendChild(summary);
  dropdown.appendChild(historyEl);
  submissionEl.appendChild(dropdown);

  const openOnMessage = () => {
    if (historyEl.children.length > 0) {
      dropdown.classList.remove('hidden');
      dropdown.open = true;
    }
  };

  const historyObserver = new MutationObserver(openOnMessage);
  historyObserver.observe(historyEl, { childList: true });
}

/**
 * Mount the llmer config box at the top of the page.
 */
function mountConfigBox() {
  const mount = document.getElementById('config-mount');
  if (!mount) return;

  const savedConfig = JSON.parse(localStorage.getItem(CONFIG_STORAGE_KEY) || '{}');
  const configUI = window.llmer.createConfigDiv(savedConfig, (publicConfig) => {
    localStorage.setItem(CONFIG_STORAGE_KEY, JSON.stringify(publicConfig));
  });
  mount.appendChild(configUI.el);
  enforceNonTabbableSubtree(mount);
}

/**
 * Mount a submission box under each translation line.
 */
function mountLineSubmissionBoxes(episodeData) {
  const mounts = document.querySelectorAll('.llm-mount');
  for (const mount of mounts) {
    const index = Number(mount.dataset.lineIndex);
    const line = episodeData.translations[index];
    if (!line) continue;

    const systemPrompt = buildLineSystemPrompt(episodeData, index);
    const chatBox = window.llmer.createSubmissionDiv(systemPrompt, {
      placeholder: 'Ask about this line...',
    });

    attachResponseDropdown(chatBox.el);
    mount.appendChild(chatBox.el);
    enforceNonTabbableSubtree(mount);
  }
}

/**
 * Show a non-blocking notice if llmer.js is unavailable.
 */
function renderMissingLlmerNotice() {
  const mount = document.getElementById('config-mount');
  if (!mount) return;
  mount.innerHTML =
    '<div class="llmer-missing"><code>llmer.js</code> was not found. ' +
    'Place <code>llmer.js</code> in <code>subpractice/static/</code> or pass ' +
    '<code>--llmer-js /path/to/llmer.js</code> to enable LLM chat.</div>';
}

function initPracticePage() {
  setupTranslationSpoilers();

  if (!window.llmer) {
    renderMissingLlmerNotice();
    return;
  }

  const dataEl = document.getElementById('episode-data');
  if (!dataEl) return;

  const episodeData = JSON.parse(dataEl.textContent);
  mountConfigBox();
  mountLineSubmissionBoxes(episodeData);
}

document.addEventListener('DOMContentLoaded', initPracticePage);