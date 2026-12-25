(function () {
  document.addEventListener('DOMContentLoaded', function () {
    const root = document.getElementById('agent-runner-root');
    if (!root) return;

    const runUrl = root.getAttribute('data-run-url');
    const detailTemplate = root.getAttribute('data-run-detail-template');
    const csrfToken = root.querySelector('input[name="csrfmiddlewaretoken"]')?.value || '';

    const runBtn = document.getElementById('agent-run-btn');
    const runLabel = document.getElementById('agent-run-label');
    const fallbackBtn = document.getElementById('agent-fallback-btn');
    const goalInput = document.getElementById('agent-goal-input');
    const studentSelect = document.getElementById('agent-student-select');

    const statusBadge = document.getElementById('agent-status-badge');
    const stepsContainer = document.getElementById('agent-steps-container');
    const emptyMsg = document.getElementById('agent-steps-empty');
    const errorBanner = document.getElementById('agent-error-banner');
    const errorText = document.getElementById('agent-error-text');
    const fallbackBanner = document.getElementById('agent-fallback-banner');
    const summaryBox = document.getElementById('agent-summary-box');
    const summaryText = document.getElementById('agent-summary-text');
    const roadmapAction = document.getElementById('agent-roadmap-link');

    function setRunning(isRunning) {
      if (runBtn) runBtn.disabled = isRunning;
      if (fallbackBtn) fallbackBtn.disabled = isRunning;
      if (runLabel) runLabel.textContent = isRunning ? 'Running Agent...' : 'Run AI Diagnostic Agent';
      if (statusBadge) {
        statusBadge.textContent = isRunning ? 'Streaming Live Steps' : statusBadge.textContent;
      }
    }

    function clearDisplay() {
      if (stepsContainer) stepsContainer.innerHTML = '';
      if (errorBanner) errorBanner.classList.add('hidden');
      if (fallbackBanner) fallbackBanner.classList.add('hidden');
      if (summaryBox) summaryBox.classList.add('hidden');
      if (roadmapAction) roadmapAction.classList.add('hidden');
    }

    function formatPreview(obj) {
      if (obj === undefined || obj === null) return '{}';
      const txt = JSON.stringify(obj);
      return txt.length > 260 ? txt.slice(0, 260) + '...' : txt;
    }

    function upsertStepCard(ev) {
      if (!stepsContainer) return;
      if (emptyMsg) emptyMsg.remove();

      const cardId = `agent-step-${ev.step_number}`;
      let card = document.getElementById(cardId);
      const isDone = ev.type === 'step_completed' || ev.status === 'success' || ev.status === 'error';
      const isErr = ev.status === 'error';

      if (!card) {
        card = document.createElement('div');
        card.id = cardId;
        stepsContainer.appendChild(card);
      }

      card.className = `rounded-lg p-gutter-md flex flex-col gap-gutter-xs border ${
        isErr
          ? 'bg-error-container/20 border-error/60'
          : isDone
            ? 'bg-surface-dim/90 border-success/50'
            : 'bg-primary-container/15 border-tertiary/60'
      }`;

      card.innerHTML = '';

      const top = document.createElement('div');
      top.className = 'flex items-center justify-between gap-gutter-sm';

      const left = document.createElement('div');
      left.className = 'flex items-center gap-gutter-sm';

      const num = document.createElement('span');
      num.className = `px-2 py-0.5 rounded-full font-label text-label-sm tabular-nums ${
        isErr ? 'bg-error text-on-error' : isDone ? 'bg-success text-on-success' : 'bg-tertiary-container text-on-tertiary-container'
      }`;
      num.textContent = `Step ${ev.step_number}`;

      const name = document.createElement('span');
      name.className = 'font-mono text-body-sm text-on-surface font-semibold';
      name.textContent = ev.tool_name || '';

      left.appendChild(num);
      left.appendChild(name);

      const meta = document.createElement('span');
      meta.className = 'font-label text-label-sm tabular-nums ' + (isErr ? 'text-error' : isDone ? 'text-success' : 'text-tertiary');
      meta.textContent = isDone ? `${ev.status.toUpperCase()} · ${ev.duration_ms || 0} ms` : 'Executing...';

      top.appendChild(left);
      top.appendChild(meta);
      card.appendChild(top);

      const ioWrap = document.createElement('div');
      ioWrap.className = 'grid grid-cols-1 sm:grid-cols-2 gap-gutter-xs pt-gutter-xs text-body-sm font-body';

      const inBox = document.createElement('div');
      inBox.className = 'rounded bg-surface-container-low/80 p-gutter-xs text-on-surface-variant break-all';
      inBox.textContent = `Input: ${formatPreview(ev.input)}`;

      ioWrap.appendChild(inBox);

      if (isDone) {
        const outBox = document.createElement('div');
        outBox.className = 'rounded bg-surface-container-low/80 p-gutter-xs text-on-surface-variant break-all';
        outBox.textContent = `Output: ${formatPreview(ev.output)}`;
        ioWrap.appendChild(outBox);
      }
      card.appendChild(ioWrap);
    }

    function renderCompletedSummary(ev) {
      if (summaryBox && summaryText) {
        summaryBox.classList.remove('hidden');
        summaryText.textContent = ev.summary || ev.summary_text || '';
      }
      if (roadmapAction) {
        roadmapAction.classList.remove('hidden');
      }
      if (statusBadge) {
        statusBadge.textContent = ev.is_fallback ? 'Completed (Rule-Based Fallback)' : `Completed (${ev.step_count} Steps)`;
      }
      if (ev.is_fallback && fallbackBanner) {
        fallbackBanner.classList.remove('hidden');
        fallbackBanner.textContent = `Rule-Based Fallback Used: ${ev.fallback_reason || 'Gemini API unavailable.'}`;
      }
    }

    async function runAgent(allowFallback) {
      clearDisplay();
      setRunning(true);

      try {
        const body = {
          goal_prompt: goalInput ? goalInput.value : '',
          allow_fallback: Boolean(allowFallback),
        };
        if (studentSelect) {
          body.student_id = studentSelect.value;
        }

        const resp = await fetch(runUrl, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken,
          },
          credentials: 'same-origin',
          body: JSON.stringify(body),
        });

        if (!resp.ok && resp.headers.get('content-type')?.includes('application/json')) {
          const errJson = await resp.json();
          if (errorBanner && errorText) {
            errorText.textContent = errJson.error || 'Failed to start agent run.';
            errorBanner.classList.remove('hidden');
          }
          setRunning(false);
          return;
        }

        const reader = resp.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buffer = '';

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';
          for (const line of lines) {
            const trimmed = line.trim();
            if (!trimmed) continue;
            const ev = JSON.parse(trimmed);
            handleEvent(ev);
          }
        }
        if (buffer.trim()) {
          handleEvent(JSON.parse(buffer.trim()));
        }
      } catch (err) {
        if (errorBanner && errorText) {
          errorText.textContent = 'Network or streaming error while running the AI agent.';
          errorBanner.classList.remove('hidden');
        }
      } finally {
        setRunning(false);
      }
    }

    function handleEvent(ev) {
      if (ev.type === 'step_started' || ev.type === 'step_completed') {
        upsertStepCard(ev);
      } else if (ev.type === 'fallback_notice' && fallbackBanner) {
        fallbackBanner.classList.remove('hidden');
        fallbackBanner.textContent = ev.message || 'Rule-Based Fallback active.';
      } else if (ev.type === 'error' && errorBanner && errorText) {
        errorText.textContent = ev.error || 'Gemini API failed.';
        errorBanner.classList.remove('hidden');
        if (statusBadge) statusBadge.textContent = 'Error';
      } else if (ev.type === 'completed') {
        renderCompletedSummary(ev);
      }
    }

    if (runBtn) runBtn.addEventListener('click', () => runAgent(false));
    if (fallbackBtn) fallbackBtn.addEventListener('click', () => runAgent(true));

    // Hydrate most recent historical run if present
    const initialRunEl = document.getElementById('initial-agent-run');
    if (initialRunEl) {
      try {
        const prev = JSON.parse(initialRunEl.textContent || 'null');
        if (prev && Array.isArray(prev.steps) && prev.steps.length) {
          prev.steps.forEach((s) => upsertStepCard({ ...s, type: 'step_completed' }));
          if (prev.status === 'completed') {
            renderCompletedSummary(prev);
          }
        }
      } catch (e) {
        // Ignore empty history
      }
    }

    document.querySelectorAll('[data-load-run]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const runId = btn.getAttribute('data-load-run');
        if (!runId || !detailTemplate) return;
        clearDisplay();
        const resp = await fetch(detailTemplate.replace('__ID__', runId), { credentials: 'same-origin' });
        const data = await resp.json();
        if (resp.ok && data.run) {
          (data.run.steps || []).forEach((s) => upsertStepCard({ ...s, type: 'step_completed' }));
          if (data.run.status === 'completed') renderCompletedSummary(data.run);
        }
      });
    });
  });
})();
