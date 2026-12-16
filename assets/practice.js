/**
 * Client-side logic for the episode practice page:
 * 1. Decompress the gzip+base64 episode payload.
 * 2. Populate the episode summary and translation rows dynamically.
 * 3. Immediate click / Enter toggling of translation black bars.
 * 4. Strict tabindex lockdown so only translation boxes are Tab-focusable.
 * 5. Mounting llmer.js config and lazy per-line submission boxes.
 */

const CONFIG_STORAGE_KEY = 'subpractice_llmer_config';
const FOCUSABLE_SELECTOR = 'a[href], button, input, select, textarea, summary, [tabindex]';

/**
 * Decode and decompress a base64-encoded gzip JSON payload.
 */
async function decompressEpisodeData(dataEl) {
  const b64 = dataEl.textContent.trim();
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  const jsonText = await new Response(stream).text();
  return JSON.parse(jsonText);
}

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
 * Replace known `{key}` placeholders in a single pass without touching other braces.
 */
function renderPlaceholders(template, values) {
  return template.replace(/\{([a-zA-Z0-9_]+)\}/g, (match, key) =>
    Object.prototype.hasOwnProperty.call(values, key) ? values[key] : match
  );
}

/**
 * Format a single stanza using stanzaTemplate from system_prompt.toml.
 */
function formatStanza(promptConfig, stanza, lineNumber) {
  return renderPlaceholders(promptConfig.stanzaTemplate, {
    line_number: String(lineNumber),
    japanese: stanza.japanese,
    translation: stanza.translation,
  });
}

/**
 * Format the +-window of stanzas around `index`.
 */
function buildSurroundingText(promptConfig, translations, index) {
  const start = Math.max(0, index - promptConfig.surroundingBefore);
  const end = index + promptConfig.surroundingAfter + 1;
  const slice = translations.slice(start, end);

  const parts = [];
  for (let offset = 0; offset < slice.length; offset += 1) {
    const pos = start + offset;
    if (pos === index && !promptConfig.includeCurrentInSurrounding) {
      continue;
    }
    parts.push(formatStanza(promptConfig, slice[offset], pos + 1));
  }
  return parts.join('\n\n');
}

/**
 * Build the system prompt lazily for a specific subtitle index.
 */
function buildLinePrompt(episodeData, index) {
  const { promptConfig, summary, translations } = episodeData;
  const current = translations[index];
  return renderPlaceholders(promptConfig.template, {
    summary,
    surrounding: buildSurroundingText(promptConfig, translations, index),
    current_stanza: formatStanza(promptConfig, current, index + 1),
    current_japanese: current.japanese,
    current_translation: current.translation,
    line_number: String(index + 1),
    total_lines: String(translations.length),
  });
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
 * Create a single translation row (spoiler toggle + optional LLM submission box).
 */
function createTranslationRow(line, index, episodeData, hasLlmer) {
  const section = document.createElement('section');
  section.className = 'line-item';
  section.dataset.lineIndex = String(index);

  const pair = document.createElement('div');
  pair.className = 'line-pair';

  const japaneseCell = document.createElement('div');
  japaneseCell.className = 'japanese-cell';
  japaneseCell.textContent = line.japanese;

  const translationCell = document.createElement('div');
  translationCell.className = 'translation-cell';
  translationCell.tabIndex = 0;
  translationCell.setAttribute('role', 'button');
  translationCell.setAttribute('aria-expanded', 'false');
  translationCell.setAttribute('aria-label', `Toggle translation ${index + 1}`);
  translationCell.textContent = line.translation;

  translationCell.addEventListener('click', () => toggleTranslation(translationCell));
  translationCell.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      toggleTranslation(translationCell);
    }
  });

  pair.appendChild(japaneseCell);
  pair.appendChild(translationCell);
  section.appendChild(pair);

  const llmMount = document.createElement('div');
  llmMount.className = 'llm-mount';
  llmMount.dataset.lineIndex = String(index);

  if (hasLlmer) {
    const chatBox = window.llmer.createSubmissionDiv(
      () => buildLinePrompt(episodeData, index),
      { placeholder: 'Ask about this line...' }
    );
    attachResponseDropdown(chatBox.el);
    llmMount.appendChild(chatBox.el);
    enforceNonTabbableSubtree(llmMount);
  }

  section.appendChild(llmMount);
  return section;
}

/**
 * Populate summary text and all translation rows into the DOM.
 */
function renderEpisodeContent(episodeData, hasLlmer) {
  const summaryEl = document.querySelector('.summary-text');
  if (summaryEl) {
    summaryEl.textContent = episodeData.summary;
  }

  const listEl = document.querySelector('.translations-list');
  if (!listEl) return;

  const fragment = document.createDocumentFragment();
  episodeData.translations.forEach((line, index) => {
    fragment.appendChild(createTranslationRow(line, index, episodeData, hasLlmer));
  });
  listEl.appendChild(fragment);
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

async function initPracticePage() {
  const dataEl = document.getElementById('episode-data');
  if (!dataEl) return;

  const hasLlmer = Boolean(window.llmer);
  if (hasLlmer) {
    mountConfigBox();
  } else {
    renderMissingLlmerNotice();
  }

  try {
    const episodeData = await decompressEpisodeData(dataEl);
    renderEpisodeContent(episodeData, hasLlmer);
  } catch (err) {
    const listEl = document.querySelector('.translations-list');
    if (listEl) {
      listEl.textContent = `Failed to load episode data: ${err.message}`;
    }
  }
}

document.addEventListener('DOMContentLoaded', initPracticePage);