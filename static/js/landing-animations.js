/**
 * EduMind AI — Landing Page Orchestration (GSAP, 3D Card Tilt & Lazy 3D Brain)
 * Respects prefers-reduced-motion for page/scroll motion, pauses 3D off-screen,
 * and falls back to static image only when WebGL is unavailable.
 */
(function () {
  'use strict';

  const reducedMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  const isCoarsePointer = window.matchMedia('(pointer: coarse)').matches;
  let brainController = null;
  let brainInitialized = false;

  function supportsWebGL() {
    try {
      const testCanvas = document.createElement('canvas');
      return Boolean(
        window.WebGLRenderingContext &&
          (testCanvas.getContext('webgl2') || testCanvas.getContext('webgl'))
      );
    } catch (_) {
      return false;
    }
  }

  function initHeroAndScrollAnimations() {
    if (typeof window.gsap === 'undefined') return;
    const gsap = window.gsap;

    if (typeof window.ScrollTrigger !== 'undefined') {
      gsap.registerPlugin(window.ScrollTrigger);
    }

    const heroItems = document.querySelectorAll('[data-hero-animate]');
    const floatCards = document.querySelectorAll('[data-float-card]');

    if (heroItems.length) {
      gsap.from(heroItems, {
        y: 24,
        opacity: 0,
        duration: 0.75,
        stagger: 0.075,
        ease: 'power3.out',
        clearProps: 'transform,opacity',
        onComplete: function () {
          startStatCardFloat(gsap, floatCards);
        },
      });
    } else {
      startStatCardFloat(gsap, floatCards);
    }

    // Scroll reveal animations for bento cards, timeline steps, benefits, and CTA
    const revealEls = gsap.utils.toArray('[data-reveal]');
    if (revealEls.length && typeof window.ScrollTrigger !== 'undefined') {
      window.ScrollTrigger.batch(revealEls, {
        start: 'top 86%',
        once: true,
        onEnter: function (batch) {
          gsap.fromTo(
            batch,
            { y: 28, opacity: 0 },
            {
              y: 0,
              opacity: 1,
              duration: 0.7,
              stagger: 0.09,
              ease: 'power2.out',
              clearProps: 'transform,opacity',
            }
          );
        },
      });
    }
  }

  function startStatCardFloat(gsap, floatCards) {
    if (!floatCards || !floatCards.length || reducedMotionQuery.matches) return;
    floatCards.forEach(function (card, index) {
      const floatY = parseFloat(card.dataset.floatY || '-9');
      const floatDelay = parseFloat(card.dataset.floatDelay || String(index * 0.45));
      gsap.to(card, {
        y: floatY,
        duration: 2.8 + (index % 3) * 0.45,
        delay: floatDelay,
        repeat: -1,
        yoyo: true,
        ease: 'sine.inOut',
      });
    });
  }

  function initFeatureCardTilt() {
    if (isCoarsePointer || reducedMotionQuery.matches) return;
    const cards = document.querySelectorAll('[data-tilt-card]');
    const maxTiltDeg = 5.5;

    cards.forEach(function (card) {
      let rafId = 0;

      card.addEventListener('mouseenter', function () {
        card.classList.add('is-tilting');
      });

      card.addEventListener('mousemove', function (e) {
        if (reducedMotionQuery.matches) return;
        const rect = card.getBoundingClientRect();
        const normX = (e.clientX - rect.left) / rect.width - 0.5;
        const normY = (e.clientY - rect.top) / rect.height - 0.5;
        const rotateX = (-normY * maxTiltDeg * 2).toFixed(2);
        const rotateY = (normX * maxTiltDeg * 2).toFixed(2);

        if (rafId) cancelAnimationFrame(rafId);
        rafId = requestAnimationFrame(function () {
          card.style.transform =
            'perspective(950px) rotateX(' +
            rotateX +
            'deg) rotateY(' +
            rotateY +
            'deg) translateY(-3px)';
        });
      });

      card.addEventListener('mouseleave', function () {
        if (rafId) cancelAnimationFrame(rafId);
        card.classList.remove('is-tilting');
        card.style.transform = '';
      });
    });
  }

  function initLazyBrainScene() {
    const stage = document.getElementById('hero-brain-stage');
    const canvas = document.getElementById('hero-brain-canvas');
    const fallbackImg = document.getElementById('hero-brain-fallback');
    if (!stage || !canvas || !fallbackImg) return;

    // Show static image only if WebGL is unavailable
    if (!supportsWebGL()) {
      canvas.style.display = 'none';
      fallbackImg.classList.remove('is-hidden');
      return;
    }

    const moduleUrl = stage.dataset.moduleUrl;
    const glbUrl = stage.dataset.glbUrl || '';
    if (!moduleUrl) return;

    function launchBrain() {
      if (brainInitialized) return;
      brainInitialized = true;

      import(moduleUrl)
        .then(function (mod) {
          return mod.initBrainScene({
            stage: stage,
            canvas: canvas,
            fallbackImg: fallbackImg,
            glbUrl: glbUrl,
            reducedMotion: reducedMotionQuery.matches,
          });
        })
        .then(function (controller) {
          if (controller) {
            brainController = controller;
            if (document.hidden) {
              brainController.setPaused(true);
            }
          }
        })
        .catch(function (err) {
          console.error('[EduMind 3D] Failed to initialize 3D brain scene:', err);
          canvas.style.display = 'none';
          fallbackImg.classList.remove('is-hidden');
        });
    }

    const observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting && !brainInitialized) {
            launchBrain();
          } else if (brainController) {
            brainController.setPaused(!entry.isIntersecting || document.hidden);
          }
        });
      },
      { rootMargin: '150px 0px', threshold: 0.01 }
    );

    observer.observe(stage);

    // Immediate trigger if hero stage is already in initial viewport
    const rect = stage.getBoundingClientRect();
    if (rect.top < window.innerHeight + 150 && rect.bottom > -150) {
      launchBrain();
    }

    document.addEventListener('visibilitychange', function () {
      if (brainController) {
        brainController.setPaused(document.hidden);
      }
    });

    reducedMotionQuery.addEventListener('change', function (e) {
      if (brainController && typeof brainController.setReducedMotion === 'function') {
        brainController.setReducedMotion(e.matches);
      }
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    if (!reducedMotionQuery.matches) {
      initHeroAndScrollAnimations();
      initFeatureCardTilt();
    }
    initLazyBrainScene();
  });
})();
