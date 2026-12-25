(function () {
  function initHandwritingRecognizer(root) {
    if (!root) return;

    const predictUrl = root.getAttribute('data-predict-url');
    const csrfInput = root.querySelector('input[name="csrfmiddlewaretoken"]') || document.querySelector('#quiz-submit-form input[name="csrfmiddlewaretoken"]');
    const csrfToken = csrfInput ? csrfInput.value : '';

    const tabDraw = root.querySelector('[data-ocr-tab="draw"]');
    const tabUpload = root.querySelector('[data-ocr-tab="upload"]');
    const panelDraw = root.querySelector('[data-ocr-panel="draw"]');
    const panelUpload = root.querySelector('[data-ocr-panel="upload"]');

    const canvas = root.querySelector('[data-ocr-canvas]');
    const ctx = canvas ? canvas.getContext('2d') : null;
    const clearBtn = root.querySelector('[data-ocr-clear]');
    const fileInput = root.querySelector('[data-ocr-file]');
    const filePreviewWrap = root.querySelector('[data-ocr-preview-wrap]');
    const filePreviewImg = root.querySelector('[data-ocr-preview-img]');
    const fileNameEl = root.querySelector('[data-ocr-file-name]');

    const predictBtn = root.querySelector('[data-ocr-predict]');
    const predictLabel = root.querySelector('[data-ocr-predict-label]');
    const errorBox = root.querySelector('[data-ocr-error]');
    const resultBox = root.querySelector('[data-ocr-result]');
    const predLetterEl = root.querySelector('[data-ocr-pred-letter]');
    const predConfEl = root.querySelector('[data-ocr-pred-conf]');
    const predMsgEl = root.querySelector('[data-ocr-pred-msg]');
    const lowConfBanner = root.querySelector('[data-ocr-low-conf]');
    const probListEl = root.querySelector('[data-ocr-probs]');

    const questionSelect = root.querySelector('[data-ocr-question-select]');
    const confirmBtn = root.querySelector('[data-ocr-confirm]');
    const confirmTextEl = root.querySelector('[data-ocr-confirm-label]');
    const overrideButtons = root.querySelectorAll('[data-ocr-override]');
    const appliedNotice = root.querySelector('[data-ocr-applied]');

    const MAX_BYTES = 5 * 1024 * 1024;
    const ALLOWED_EXTS = ['.png', '.jpg', '.jpeg', '.webp'];

    let mode = 'draw';
    let hasStroke = false;
    let isDrawing = false;
    let selectedLetter = null;

    function clearCanvas() {
      if (!ctx || !canvas) return;
      ctx.fillStyle = '#000000';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.strokeStyle = '#FFFFFF';
      ctx.lineWidth = 18;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      hasStroke = false;
    }

    clearCanvas();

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

    function setAppliedNotice(msg) {
      if (!appliedNotice) return;
      if (!msg) {
        appliedNotice.classList.add('hidden');
        appliedNotice.textContent = '';
        return;
      }
      appliedNotice.textContent = msg;
      appliedNotice.classList.remove('hidden');
    }

    function switchMode(nextMode) {
      mode = nextMode;
      showError('');
      const activeClasses = ['bg-primary-container', 'text-on-primary-container', 'border-primary/60'];
      const inactiveClasses = ['bg-surface-container-high', 'text-on-surface-variant', 'border-outline-variant/60'];

      if (tabDraw && tabUpload && panelDraw && panelUpload) {
        if (nextMode === 'draw') {
          tabDraw.classList.add(...activeClasses);
          tabDraw.classList.remove(...inactiveClasses);
          tabUpload.classList.remove(...activeClasses);
          tabUpload.classList.add(...inactiveClasses);
          panelDraw.classList.remove('hidden');
          panelUpload.classList.add('hidden');
        } else {
          tabUpload.classList.add(...activeClasses);
          tabUpload.classList.remove(...inactiveClasses);
          tabDraw.classList.remove(...activeClasses);
          tabDraw.classList.add(...inactiveClasses);
          panelUpload.classList.remove('hidden');
          panelDraw.classList.add('hidden');
        }
      }
    }

    if (tabDraw) tabDraw.addEventListener('click', () => switchMode('draw'));
    if (tabUpload) tabUpload.addEventListener('click', () => switchMode('upload'));

    function getCanvasPoint(evt) {
      const rect = canvas.getBoundingClientRect();
      const scaleX = canvas.width / rect.width;
      const scaleY = canvas.height / rect.height;
      return {
        x: (evt.clientX - rect.left) * scaleX,
        y: (evt.clientY - rect.top) * scaleY,
      };
    }

    if (canvas && ctx) {
      canvas.addEventListener('pointerdown', (evt) => {
        evt.preventDefault();
        canvas.setPointerCapture(evt.pointerId);
        const pt = getCanvasPoint(evt);
        ctx.beginPath();
        ctx.moveTo(pt.x, pt.y);
        ctx.lineTo(pt.x + 0.01, pt.y + 0.01);
        ctx.stroke();
        isDrawing = true;
        hasStroke = true;
        showError('');
        setAppliedNotice('');
      });

      canvas.addEventListener('pointermove', (evt) => {
        if (!isDrawing) return;
        const pt = getCanvasPoint(evt);
        ctx.lineTo(pt.x, pt.y);
        ctx.stroke();
      });

      const stopDrawing = () => {
        if (!isDrawing) return;
        isDrawing = false;
        ctx.closePath();
      };
      canvas.addEventListener('pointerup', stopDrawing);
      canvas.addEventListener('pointercancel', stopDrawing);
    }

    if (clearBtn) {
      clearBtn.addEventListener('click', () => {
        clearCanvas();
        showError('');
        setAppliedNotice('');
        if (resultBox) resultBox.classList.add('hidden');
      });
    }

    if (fileInput) {
      fileInput.addEventListener('change', () => {
        showError('');
        setAppliedNotice('');
        const file = fileInput.files && fileInput.files[0];
        if (!file) {
          if (filePreviewWrap) filePreviewWrap.classList.add('hidden');
          return;
        }
        const lowerName = (file.name || '').toLowerCase();
        const validExt = ALLOWED_EXTS.some((ext) => lowerName.endsWith(ext));
        if (!validExt) {
          showError('Invalid file type. Allowed formats: PNG, JPG, JPEG, WEBP.');
          fileInput.value = '';
          if (filePreviewWrap) filePreviewWrap.classList.add('hidden');
          return;
        }
        if (file.size > MAX_BYTES) {
          showError('Image file is larger than 5 MB. Please upload a smaller image.');
          fileInput.value = '';
          if (filePreviewWrap) filePreviewWrap.classList.add('hidden');
          return;
        }
        if (fileNameEl) fileNameEl.textContent = file.name;
        if (filePreviewImg && filePreviewWrap) {
          const reader = new FileReader();
          reader.onload = (e) => {
            filePreviewImg.src = e.target.result;
            filePreviewWrap.classList.remove('hidden');
          };
          reader.readAsDataURL(file);
        }
      });
    }

    function updateSelectedLetter(letter) {
      selectedLetter = letter;
      if (predLetterEl) predLetterEl.textContent = letter;
      if (confirmTextEl && questionSelect) {
        const qLabel = questionSelect.options[questionSelect.selectedIndex]?.getAttribute('data-short-label') || 'Question';
        confirmTextEl.textContent = `Confirm "${letter}" for ${qLabel}`;
      } else if (confirmTextEl) {
        confirmTextEl.textContent = `Confirmed: ${letter}`;
      }
      overrideButtons.forEach((btn) => {
        const btnLetter = btn.getAttribute('data-ocr-override');
        if (btnLetter === letter) {
          btn.classList.add('bg-tertiary-container', 'text-on-tertiary-container', 'border-tertiary');
          btn.classList.remove('bg-surface-container-high', 'text-on-surface-variant', 'border-outline-variant/60');
        } else {
          btn.classList.remove('bg-tertiary-container', 'text-on-tertiary-container', 'border-tertiary');
          btn.classList.add('bg-surface-container-high', 'text-on-surface-variant', 'border-outline-variant/60');
        }
      });
    }

    function renderPrediction(data) {
      if (!resultBox) return;
      resultBox.classList.remove('hidden');
      updateSelectedLetter(data.letter);
      if (predConfEl) predConfEl.textContent = `${data.confidence_pct}%`;
      if (predMsgEl) predMsgEl.textContent = data.message || '';

      if (lowConfBanner) {
        if (data.low_confidence) {
          lowConfBanner.classList.remove('hidden');
        } else {
          lowConfBanner.classList.add('hidden');
        }
      }

      if (probListEl && data.probabilities) {
        probListEl.innerHTML = '';
        ['A', 'B', 'C', 'D'].forEach((cls) => {
          const prob = Number(data.probabilities[cls] || 0);
          const pct = Math.round(prob * 100);
          const row = document.createElement('div');
          row.className = 'flex items-center gap-gutter-xs text-label-sm font-label';
          row.innerHTML = `
            <span class="w-4 text-on-surface">${cls}</span>
            <div class="flex-1 h-2 rounded-full bg-surface-container-highest overflow-hidden">
              <div class="h-full rounded-full ${cls === data.letter ? 'bg-tertiary' : 'bg-primary/60'}" style="width: ${pct}%"></div>
            </div>
            <span class="w-10 text-right tabular-nums text-on-surface-variant">${pct}%</span>
          `;
          probListEl.appendChild(row);
        });
      }
    }

    overrideButtons.forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextLetter = btn.getAttribute('data-ocr-override');
        if (nextLetter) {
          updateSelectedLetter(nextLetter);
          setAppliedNotice('');
        }
      });
    });

    if (questionSelect) {
      questionSelect.addEventListener('change', () => {
        if (selectedLetter) updateSelectedLetter(selectedLetter);
        setAppliedNotice('');
      });
    }

    if (confirmBtn && questionSelect) {
      confirmBtn.addEventListener('click', () => {
        if (!selectedLetter) return;
        const qId = questionSelect.value;
        const targetRadio = document.querySelector(
          `.quiz-radio[data-question-id="${qId}"][data-option-letter="${selectedLetter}"]`
        );
        if (!targetRadio) {
          showError(`Option ${selectedLetter} is not available for this question. Please pick another option.`);
          return;
        }
        targetRadio.checked = true;
        targetRadio.dispatchEvent(new Event('change', { bubbles: true }));
        const qLabel = questionSelect.options[questionSelect.selectedIndex]?.getAttribute('data-short-label') || 'Question';
        showError('');
        setAppliedNotice(`Applied option "${selectedLetter}" to ${qLabel}. You can change it anytime before submitting.`);
      });
    }

    document.querySelectorAll('[data-select-ocr-question]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const qId = btn.getAttribute('data-select-ocr-question');
        if (questionSelect && qId) {
          questionSelect.value = qId;
          if (selectedLetter) updateSelectedLetter(selectedLetter);
          setAppliedNotice('');
          root.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
      });
    });

    if (predictBtn) {
      predictBtn.addEventListener('click', async () => {
        showError('');
        setAppliedNotice('');
        const formData = new FormData();
        if (csrfToken) formData.append('csrfmiddlewaretoken', csrfToken);

        if (mode === 'draw') {
          if (!hasStroke) {
            showError('Please draw A, B, C, or D on the dark pad first.');
            return;
          }
          formData.append('canvas_data', canvas.toDataURL('image/png'));
        } else {
          const file = fileInput && fileInput.files ? fileInput.files[0] : null;
          if (!file) {
            showError('Please choose a PNG, JPG, JPEG, or WEBP image file first.');
            return;
          }
          formData.append('image', file);
        }

        predictBtn.disabled = true;
        if (predictLabel) predictLabel.textContent = 'Analyzing...';
        try {
          const resp = await fetch(predictUrl, {
            method: 'POST',
            headers: csrfToken ? { 'X-CSRFToken': csrfToken } : {},
            body: formData,
            credentials: 'same-origin',
          });
          const data = await resp.json();
          if (!resp.ok) {
            showError(data.error || 'Could not recognize the handwritten letter.');
            if (resultBox) resultBox.classList.add('hidden');
            return;
          }
          renderPrediction(data);
        } catch (err) {
          showError('Network error while contacting the CNN recognition service.');
        } finally {
          predictBtn.disabled = false;
          if (predictLabel) predictLabel.textContent = 'Recognize Letter';
        }
      });
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-handwriting-ocr]').forEach(initHandwritingRecognizer);
  });
})();
