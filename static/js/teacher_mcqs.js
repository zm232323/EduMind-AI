(function () {
  document.addEventListener('DOMContentLoaded', function () {
    const root = document.getElementById('teacher-mcq-root');
    if (!root) return;

    const generateUrl = root.getAttribute('data-generate-url');
    const saveUrl = root.getAttribute('data-save-url');
    const csrfToken = root.querySelector('input[name="csrfmiddlewaretoken"]')?.value || '';

    const genForm = document.getElementById('teacher-generate-form');
    const subjectSelect = document.getElementById('tmcq-subject');
    const topicSelect = document.getElementById('tmcq-topic-select');
    const topicInput = document.getElementById('tmcq-topic-text');
    const countSelect = document.getElementById('tmcq-count');
    const diffSelect = document.getElementById('tmcq-difficulty');
    const genBtn = document.getElementById('tmcq-gen-btn');
    const genLabel = document.getElementById('tmcq-gen-label');
    const loadingBox = document.getElementById('tmcq-loading');
    const errorBox = document.getElementById('tmcq-error');

    const draftIdInput = document.getElementById('tmcq-draft-id');
    const cardsContainer = document.getElementById('tmcq-cards-container');
    const emptyState = document.getElementById('tmcq-empty-state');
    const addBlankBtn = document.getElementById('tmcq-add-blank');

    const saveModeRadios = document.querySelectorAll('input[name="tmcq_save_mode"]');
    const newFields = document.getElementById('tmcq-new-quiz-fields');
    const existingFields = document.getElementById('tmcq-existing-quiz-fields');
    const saveBtn = document.getElementById('tmcq-save-btn');
    const saveSuccessBox = document.getElementById('tmcq-save-success');
    const saveSuccessMsg = document.getElementById('tmcq-save-success-msg');
    const manageLink = document.getElementById('tmcq-manage-link');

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

    function setGenerating(isLoading) {
      if (loadingBox) loadingBox.classList.toggle('hidden', !isLoading);
      if (genBtn) genBtn.disabled = isLoading;
      if (genLabel) genLabel.textContent = isLoading ? 'Generating...' : 'Generate Draft MCQs';
    }

    if (topicSelect && topicInput) {
      topicSelect.addEventListener('change', () => {
        const opt = topicSelect.options[topicSelect.selectedIndex];
        const tName = opt ? opt.getAttribute('data-topic-name') : '';
        if (tName && !topicInput.value.trim()) {
          topicInput.value = tName;
        }
      });
    }

    saveModeRadios.forEach((radio) => {
      radio.addEventListener('change', () => {
        const isNew = radio.value === 'new' && radio.checked;
        if (newFields) newFields.classList.toggle('hidden', !isNew);
        if (existingFields) existingFields.classList.toggle('hidden', isNew);
      });
    });

    function createQuestionCard(qData, idx) {
      const card = document.createElement('div');
      card.setAttribute('data-mcq-card', '1');
      card.className = 'rounded-lg bg-surface-dim/85 border border-outline-variant/70 p-gutter-md flex flex-col gap-gutter-sm';

      const header = document.createElement('div');
      header.className = 'flex items-center justify-between gap-gutter-sm';

      const title = document.createElement('span');
      title.className = 'font-label text-label-md text-tertiary';
      title.textContent = `Question ${idx + 1}`;

      const rightControls = document.createElement('div');
      rightControls.className = 'flex items-center gap-gutter-xs';

      const diffSel = document.createElement('select');
      diffSel.setAttribute('data-field', 'difficulty');
      diffSel.className = 'rounded bg-surface-container-high border border-outline-variant px-gutter-sm py-1 font-label text-label-sm text-on-surface';
      ['easy', 'medium', 'hard'].forEach((d) => {
        const o = document.createElement('option');
        o.value = d;
        o.textContent = d.charAt(0).toUpperCase() + d.slice(1);
        if ((qData.difficulty || 'medium') === d) o.selected = true;
        diffSel.appendChild(o);
      });

      const removeBtn = document.createElement('button');
      removeBtn.type = 'button';
      removeBtn.className = 'px-gutter-sm py-1 rounded bg-error-container text-on-error-container font-label text-label-sm';
      removeBtn.textContent = 'Remove';
      removeBtn.addEventListener('click', () => {
        card.remove();
        renumberCards();
      });

      rightControls.appendChild(diffSel);
      rightControls.appendChild(removeBtn);
      header.appendChild(title);
      header.appendChild(rightControls);
      card.appendChild(header);

      const promptArea = document.createElement('textarea');
      promptArea.setAttribute('data-field', 'prompt');
      promptArea.rows = 2;
      promptArea.required = true;
      promptArea.placeholder = 'Question prompt...';
      promptArea.className = 'w-full rounded bg-surface-container-high border border-outline-variant px-gutter-md py-gutter-xs font-body text-body-sm text-on-surface';
      promptArea.value = qData.prompt || '';
      card.appendChild(promptArea);

      const optsGrid = document.createElement('div');
      optsGrid.className = 'grid grid-cols-1 sm:grid-cols-2 gap-gutter-xs';
      const radioGroupName = `correct_card_${Date.now()}_${idx}_${Math.random().toString(36).slice(2, 6)}`;
      const opts = Array.isArray(qData.options) && qData.options.length === 4 ? qData.options : ['', '', '', ''];
      const correctIdx = Number.isInteger(qData.correct_index) ? qData.correct_index : 0;

      ['A', 'B', 'C', 'D'].forEach((letter, oIdx) => {
        const lbl = document.createElement('label');
        lbl.className = 'flex items-center gap-gutter-xs rounded bg-surface-container-low border border-outline-variant/60 px-gutter-sm py-gutter-xs';

        const r = document.createElement('input');
        r.type = 'radio';
        r.name = radioGroupName;
        r.value = String(oIdx);
        r.checked = oIdx === correctIdx;
        r.className = 'text-success';

        const badge = document.createElement('span');
        badge.className = 'font-label text-label-sm text-tertiary';
        badge.textContent = letter;

        const inp = document.createElement('input');
        inp.type = 'text';
        inp.setAttribute('data-option-index', String(oIdx));
        inp.required = true;
        inp.placeholder = `Option ${letter}`;
        inp.className = 'w-full bg-transparent border-0 font-body text-body-sm text-on-surface focus:ring-0 p-0';
        inp.value = opts[oIdx] || '';

        lbl.appendChild(r);
        lbl.appendChild(badge);
        lbl.appendChild(inp);
        optsGrid.appendChild(lbl);
      });
      card.appendChild(optsGrid);

      const explInput = document.createElement('input');
      explInput.type = 'text';
      explInput.setAttribute('data-field', 'explanation');
      explInput.placeholder = 'Explanation for the correct answer...';
      explInput.className = 'w-full rounded bg-surface-container-high border border-outline-variant px-gutter-md py-gutter-xs font-body text-body-sm text-on-surface';
      explInput.value = qData.explanation || '';
      card.appendChild(explInput);

      return card;
    }

    function renumberCards() {
      const cards = cardsContainer.querySelectorAll('[data-mcq-card]');
      cards.forEach((c, i) => {
        const lbl = c.querySelector('span');
        if (lbl) lbl.textContent = `Question ${i + 1}`;
      });
      if (emptyState) emptyState.classList.toggle('hidden', cards.length > 0);
    }

    function renderCards(questions) {
      if (!cardsContainer) return;
      cardsContainer.querySelectorAll('[data-mcq-card]').forEach((c) => c.remove());
      (questions || []).forEach((q, idx) => {
        cardsContainer.appendChild(createQuestionCard(q, idx));
      });
      renumberCards();
    }

    function collectEditedQuestions() {
      const cards = cardsContainer.querySelectorAll('[data-mcq-card]');
      const out = [];
      cards.forEach((card) => {
        const prompt = card.querySelector('[data-field="prompt"]')?.value.trim() || '';
        const difficulty = card.querySelector('[data-field="difficulty"]')?.value || 'medium';
        const explanation = card.querySelector('[data-field="explanation"]')?.value.trim() || '';
        const checkedRadio = card.querySelector('input[type="radio"]:checked');
        const correct_index = checkedRadio ? parseInt(checkedRadio.value, 10) : 0;
        const options = [0, 1, 2, 3].map(
          (i) => card.querySelector(`[data-option-index="${i}"]`)?.value.trim() || ''
        );
        out.push({ prompt, options, correct_index, difficulty, explanation });
      });
      return out;
    }

    const initialEl = document.getElementById('initial-teacher-mcqs');
    if (initialEl) {
      try {
        const initialQs = JSON.parse(initialEl.textContent || '[]');
        if (Array.isArray(initialQs) && initialQs.length) {
          renderCards(initialQs);
        }
      } catch (e) {
        // Ignore empty initial JSON
      }
    }

    if (addBlankBtn) {
      addBlankBtn.addEventListener('click', () => {
        const count = cardsContainer.querySelectorAll('[data-mcq-card]').length;
        cardsContainer.appendChild(
          createQuestionCard({ prompt: '', options: ['', '', '', ''], correct_index: 0, difficulty: 'medium', explanation: '' }, count)
        );
        renumberCards();
      });
    }

    if (genForm) {
      genForm.addEventListener('submit', async (evt) => {
        evt.preventDefault();
        showError('');
        if (saveSuccessBox) saveSuccessBox.classList.add('hidden');
        setGenerating(true);
        try {
          const resp = await fetch(generateUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            credentials: 'same-origin',
            body: JSON.stringify({
              subject_id: subjectSelect ? subjectSelect.value : '',
              topic_id: topicSelect ? topicSelect.value : '',
              topic_text: topicInput ? topicInput.value : '',
              count: countSelect ? countSelect.value : 4,
              difficulty: diffSelect ? diffSelect.value : 'medium',
            }),
          });
          const data = await resp.json();
          if (!resp.ok) {
            showError(data.error || 'Could not generate MCQs.');
            return;
          }
          if (draftIdInput) draftIdInput.value = String(data.draft_id || '');
          const quizTitleEl = document.getElementById('tmcq-quiz-title');
          if (quizTitleEl && !quizTitleEl.value.trim() && data.topic_label) {
            quizTitleEl.value = `${data.topic_label} Quiz`;
          }
          renderCards(data.questions || []);
        } catch (err) {
          showError('Network error while generating MCQs.');
        } finally {
          setGenerating(false);
        }
      });
    }

    if (saveBtn) {
      saveBtn.addEventListener('click', async () => {
        showError('');
        if (saveSuccessBox) saveSuccessBox.classList.add('hidden');
        const editedQuestions = collectEditedQuestions();
        if (!editedQuestions.length) {
          showError('Generate or add at least one MCQ before saving to a quiz.');
          return;
        }
        const checkedMode = document.querySelector('input[name="tmcq_save_mode"]:checked');
        const saveMode = checkedMode ? checkedMode.value : 'new';

        const payload = {
          draft_id: draftIdInput ? draftIdInput.value : '',
          save_mode: saveMode,
          subject_id: subjectSelect ? subjectSelect.value : '',
          topic_id: topicSelect ? topicSelect.value : '',
          questions: editedQuestions,
        };

        if (saveMode === 'existing') {
          payload.existing_quiz_id = document.getElementById('tmcq-existing-quiz')?.value || '';
          payload.points_per_question = document.getElementById('tmcq-existing-points')?.value || 4;
        } else {
          payload.quiz_title = document.getElementById('tmcq-quiz-title')?.value || '';
          payload.time_limit_minutes = document.getElementById('tmcq-time-limit')?.value || 20;
          payload.points_per_question = document.getElementById('tmcq-points')?.value || 4;
          payload.is_published = Boolean(document.getElementById('tmcq-publish')?.checked);
        }

        saveBtn.disabled = true;
        try {
          const resp = await fetch(saveUrl, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            credentials: 'same-origin',
            body: JSON.stringify(payload),
          });
          const data = await resp.json();
          if (!resp.ok) {
            showError(data.error || 'Validation failed while saving MCQs.');
            return;
          }
          if (saveSuccessBox && saveSuccessMsg && manageLink) {
            saveSuccessMsg.textContent = `Saved ${data.questions_added} validated MCQs to "${data.quiz_title}".`;
            manageLink.href = data.manage_url;
            saveSuccessBox.classList.remove('hidden');
          }
        } catch (err) {
          showError('Network error while saving validated MCQs.');
        } finally {
          saveBtn.disabled = false;
        }
      });
    }
  });
})();
