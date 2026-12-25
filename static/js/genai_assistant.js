(function () {
  document.addEventListener('DOMContentLoaded', function () {
    const root = document.getElementById('genai-assistant-root');
    if (!root) return;

    const generateUrl = root.getAttribute('data-generate-url');
    const detailTemplate = root.getAttribute('data-saved-detail-template');
    const deleteTemplate = root.getAttribute('data-saved-delete-template');
    const csrfToken = root.querySelector('input[name="csrfmiddlewaretoken"]')?.value || '';

    const tabs = root.querySelectorAll('[data-genai-tab]');
    const form = document.getElementById('genai-study-form');
    const subjectSelect = document.getElementById('genai-subject');
    const topicSelect = document.getElementById('genai-topic-select');
    const mcqOptionsRow = document.getElementById('genai-mcq-options');
    const mcqCountSelect = document.getElementById('genai-mcq-count');
    const difficultySelect = document.getElementById('genai-difficulty');
    const promptInput = document.getElementById('genai-prompt-input');
    const inputLabel = document.getElementById('genai-input-label');
    const submitBtn = document.getElementById('genai-submit-btn');
    const submitLabel = document.getElementById('genai-submit-label');
    const loadingBox = document.getElementById('genai-loading');
    const errorBox = document.getElementById('genai-error');

    const outputBadge = document.getElementById('genai-output-badge');
    const outputTitle = document.getElementById('genai-output-title');
    const outputMeta = document.getElementById('genai-output-meta');
    const outputBody = document.getElementById('genai-output-body');
    const interactiveMcqs = document.getElementById('genai-interactive-mcqs');
    const savedList = document.getElementById('saved-history-list');
    const savedCountBadge = document.getElementById('saved-count-badge');

    const TAB_META = {
      notes: {
        label: 'Topic for Study Notes',
        placeholder: 'e.g. Cahn-Ingold-Prelog R/S configuration or Dynamic Programming...',
        button: 'Generate Study Notes',
        rows: 2,
      },
      mcqs: {
        label: 'Topic for Practice MCQs',
        placeholder: 'e.g. Gauss Law, Recursion Trees, or Stereoisomers...',
        button: 'Generate Practice MCQs',
        rows: 2,
      },
      explain: {
        label: 'Difficult Concept to Explain Simply',
        placeholder: 'e.g. Why does chirality matter or how does Bayes Theorem work?',
        button: 'Explain Simply',
        rows: 2,
      },
      summary: {
        label: 'Paste Lecture Notes or Textbook Passage to Summarize',
        placeholder: 'Paste at least a short paragraph of reading notes here...',
        button: 'Summarize Text',
        rows: 5,
      },
      qa: {
        label: 'Ask Any Academic Question',
        placeholder: 'e.g. How do I decide when to use integration by parts vs u-substitution?',
        button: 'Ask AI Tutor',
        rows: 3,
      },
    };

    let currentMode = 'notes';

    function showError(msg) {
      if (!errorBox) return;
      if (!msg) {
        errorBox.classList.add('hidden');
        errorBox.textContent = '';
        return;
      }
      errorBox.textContent = msg;
      errorBox.classList.remove('hidden');
    }

    function setLoading(isLoading) {
      if (loadingBox) loadingBox.classList.toggle('hidden', !isLoading);
      if (submitBtn) submitBtn.disabled = isLoading;
      if (submitLabel) {
        submitLabel.textContent = isLoading ? 'Generating...' : TAB_META[currentMode].button;
      }
    }

    function switchTab(mode) {
      if (!TAB_META[mode]) return;
      currentMode = mode;
      showError('');

      const activeCls = ['bg-primary-container', 'text-on-primary-container', 'border-primary/60'];
      const inactiveCls = ['bg-surface-container-high', 'text-on-surface-variant', 'border-outline-variant/60'];

      tabs.forEach((btn) => {
        const isCurrent = btn.getAttribute('data-genai-tab') === mode;
        btn.classList.toggle(activeCls[0], isCurrent);
        btn.classList.toggle(activeCls[1], isCurrent);
        btn.classList.toggle(activeCls[2], isCurrent);
        btn.classList.toggle(inactiveCls[0], !isCurrent);
        btn.classList.toggle(inactiveCls[1], !isCurrent);
        btn.classList.toggle(inactiveCls[2], !isCurrent);
      });

      const cfg = TAB_META[mode];
      if (inputLabel) inputLabel.textContent = cfg.label;
      if (promptInput) {
        promptInput.placeholder = cfg.placeholder;
        promptInput.rows = cfg.rows;
      }
      if (submitLabel) submitLabel.textContent = cfg.button;
      if (mcqOptionsRow) mcqOptionsRow.classList.toggle('hidden', mode !== 'mcqs');
    }

    tabs.forEach((btn) => {
      btn.addEventListener('click', () => switchTab(btn.getAttribute('data-genai-tab')));
    });

    if (topicSelect && promptInput) {
      topicSelect.addEventListener('change', () => {
        const selectedOpt = topicSelect.options[topicSelect.selectedIndex];
        const tName = selectedOpt ? selectedOpt.getAttribute('data-topic-name') : '';
        if (tName && currentMode !== 'summary' && !promptInput.value.trim()) {
          promptInput.value = tName;
        }
      });
    }

    function renderInteractiveMcqs(structured) {
      if (!interactiveMcqs) return;
      interactiveMcqs.innerHTML = '';
      const questions = structured && Array.isArray(structured.questions) ? structured.questions : [];
      if (!questions.length) {
        interactiveMcqs.classList.add('hidden');
        return;
      }
      interactiveMcqs.classList.remove('hidden');
      const letters = ['A', 'B', 'C', 'D'];

      questions.forEach((q, qIdx) => {
        const card = document.createElement('div');
        card.className = 'rounded-lg bg-surface-dim/85 border border-outline-variant/60 p-gutter-md flex flex-col gap-gutter-sm';

        const qTitle = document.createElement('p');
        qTitle.className = 'font-display text-title-md text-on-surface';
        qTitle.textContent = `Q${qIdx + 1}. ${q.prompt}`;
        card.appendChild(qTitle);

        const feedback = document.createElement('p');
        feedback.className = 'hidden font-body text-body-sm rounded p-gutter-sm';

        const optsWrap = document.createElement('div');
        optsWrap.className = 'grid grid-cols-1 sm:grid-cols-2 gap-gutter-xs';

        (q.options || []).forEach((optText, oIdx) => {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'text-left rounded-lg bg-surface-container-high border border-outline-variant/60 hover:border-tertiary/60 px-gutter-md py-gutter-xs font-body text-body-sm text-on-surface transition-colors';
          btn.textContent = `${letters[oIdx]}. ${optText}`;
          btn.addEventListener('click', () => {
            const isCorrect = oIdx === Number(q.correct_index);
            feedback.classList.remove('hidden', 'text-success', 'bg-success/10', 'text-error', 'bg-error-container/20');
            if (isCorrect) {
              feedback.classList.add('text-success', 'bg-success/10');
              feedback.textContent = `Correct (${letters[oIdx]})! ${q.explanation || ''}`;
            } else {
              feedback.classList.add('text-error', 'bg-error-container/20');
              feedback.textContent = `Not quite — correct answer is ${letters[q.correct_index]}. ${q.explanation || ''}`;
            }
          });
          optsWrap.appendChild(btn);
        });

        card.appendChild(optsWrap);
        card.appendChild(feedback);
        interactiveMcqs.appendChild(card);
      });
    }

    function renderItem(item) {
      if (!item) return;
      if (outputBadge) outputBadge.textContent = item.feature_label || 'AI Output';
      if (outputTitle) outputTitle.textContent = item.title || 'Generated Content';
      if (outputMeta) outputMeta.textContent = `${item.model_name || 'gemini'} · ${item.created_at || ''}`;

      if (item.feature_type === 'mcqs' && item.structured_json && Array.isArray(item.structured_json.questions)) {
        if (outputBody) {
          outputBody.innerHTML = '';
          const intro = document.createElement('p');
          intro.className = 'text-on-surface-variant';
          intro.textContent = 'Click an option below each question to test yourself and reveal the explanation:';
          outputBody.appendChild(intro);
        }
        renderInteractiveMcqs(item.structured_json);
      } else {
        if (interactiveMcqs) {
          interactiveMcqs.innerHTML = '';
          interactiveMcqs.classList.add('hidden');
        }
        if (outputBody) {
          // Server already scrubbed rendered_html through nh3 with strict safe tags & no attributes.
          outputBody.innerHTML = item.rendered_html || '';
        }
      }

      root.querySelectorAll('[data-saved-row]').forEach((row) => {
        const isActive = String(row.getAttribute('data-saved-row')) === String(item.id);
        row.classList.toggle('border-tertiary', isActive);
        row.classList.toggle('border-outline-variant/60', !isActive);
      });
    }

    function updateSavedCount() {
      if (!savedCountBadge || !savedList) return;
      savedCountBadge.textContent = String(savedList.querySelectorAll('[data-saved-row]').length);
    }

    function bindSavedRow(row) {
      const openBtn = row.querySelector('[data-open-saved]');
      const delBtn = row.querySelector('[data-delete-saved]');

      if (openBtn) {
        openBtn.addEventListener('click', async () => {
          const id = openBtn.getAttribute('data-open-saved');
          showError('');
          try {
            const resp = await fetch(detailTemplate.replace('__ID__', id), { credentials: 'same-origin' });
            const data = await resp.json();
            if (resp.ok && data.item) {
              renderItem(data.item);
            } else {
              showError(data.error || 'Could not reopen saved study item.');
            }
          } catch (err) {
            showError('Network error while loading saved study item.');
          }
        });
      }

      if (delBtn) {
        delBtn.addEventListener('click', async () => {
          const id = delBtn.getAttribute('data-delete-saved');
          try {
            const resp = await fetch(deleteTemplate.replace('__ID__', id), {
              method: 'POST',
              headers: { 'X-CSRFToken': csrfToken },
              credentials: 'same-origin',
            });
            if (resp.ok) {
              row.remove();
              updateSavedCount();
            }
          } catch (err) {
            showError('Failed to delete saved item.');
          }
        });
      }
    }

    function prependSavedRow(item) {
      if (!savedList || !item) return;
      const emptyMsg = document.getElementById('saved-empty-msg');
      if (emptyMsg) emptyMsg.remove();

      const row = document.createElement('div');
      row.setAttribute('data-saved-row', item.id);
      row.className = 'rounded-lg bg-surface-dim/85 border border-tertiary p-gutter-md flex items-start justify-between gap-gutter-sm';

      const openBtn = document.createElement('button');
      openBtn.type = 'button';
      openBtn.setAttribute('data-open-saved', item.id);
      openBtn.className = 'text-left min-w-0 flex-1 group';

      const tag = document.createElement('span');
      tag.className = 'font-label text-label-sm text-tertiary';
      tag.textContent = item.feature_label;

      const ttl = document.createElement('p');
      ttl.className = 'font-headline text-title-sm text-on-surface truncate group-hover:text-tertiary transition-colors';
      ttl.textContent = item.title;

      const dt = document.createElement('p');
      dt.className = 'font-body text-body-sm text-on-surface-variant mt-0.5';
      dt.textContent = item.created_at;

      openBtn.appendChild(tag);
      openBtn.appendChild(ttl);
      openBtn.appendChild(dt);

      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.setAttribute('data-delete-saved', item.id);
      delBtn.setAttribute('aria-label', 'Delete saved item');
      delBtn.className = 'p-gutter-xs rounded text-on-surface-variant hover:text-error shrink-0';
      delBtn.innerHTML = '<span class="material-symbols-outlined text-body-lg" aria-hidden="true">delete</span>';

      row.appendChild(openBtn);
      row.appendChild(delBtn);
      savedList.prepend(row);
      bindSavedRow(row);
      updateSavedCount();
    }

    root.querySelectorAll('[data-saved-row]').forEach(bindSavedRow);

    const initialScript = document.getElementById('initial-study-item');
    if (initialScript) {
      try {
        const parsed = JSON.parse(initialScript.textContent || 'null');
        if (parsed) renderItem(parsed);
      } catch (e) {
        // Ignore empty initial JSON
      }
    }

    if (form) {
      form.addEventListener('submit', async (evt) => {
        evt.preventDefault();
        showError('');
        setLoading(true);
        try {
          const resp = await fetch(generateUrl, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRFToken': csrfToken,
            },
            credentials: 'same-origin',
            body: JSON.stringify({
              feature_type: currentMode,
              subject_id: subjectSelect ? subjectSelect.value : '',
              topic_id: topicSelect ? topicSelect.value : '',
              prompt_input: promptInput ? promptInput.value : '',
              mcq_count: mcqCountSelect ? mcqCountSelect.value : 4,
              difficulty: difficultySelect ? difficultySelect.value : 'medium',
            }),
          });
          const data = await resp.json();
          if (!resp.ok) {
            showError(data.error || 'Could not complete AI generation.');
            return;
          }
          if (data.item) {
            prependSavedRow(data.item);
            renderItem(data.item);
          }
        } catch (err) {
          showError('Network error while contacting the AI Study Assistant.');
        } finally {
          setLoading(false);
        }
      });
    }
  });
})();
