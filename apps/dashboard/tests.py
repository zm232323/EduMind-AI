import re
from pathlib import Path
from django.conf import settings
from django.test import TestCase
from django.urls import reverse


class LandingPageTests(TestCase):
    def test_landing_page_renders_offline_with_required_hooks(self):
        response = self.client.get(reverse('dashboard:home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'dashboard/landing.html')

        html = response.content.decode('utf-8')

        # Ensure zero external CDN dependencies remain in the rendered HTML
        external_urls = re.findall(r'https?://[^\s"\'<>]+', html)
        self.assertEqual(external_urls, [])

        # Verify all referenced /static/ files exist locally
        static_refs = set(re.findall(r'/static/[^\s"\'<>]+', html))
        self.assertIn('/static/css/tailwind.css', static_refs)
        self.assertIn('/static/css/fonts.css', static_refs)
        self.assertIn('/static/css/theme.css', static_refs)
        self.assertIn('/static/js/gsap.min.js', static_refs)
        self.assertIn('/static/js/ScrollTrigger.min.js', static_refs)
        self.assertIn('/static/js/three/three.module.min.js', static_refs)
        self.assertIn('/static/js/landing-animations.js', static_refs)
        self.assertIn('/static/js/landing-brain.js', static_refs)
        self.assertIn('/static/images/hero-brain-fallback.png', static_refs)

        for ref in static_refs:
            rel = ref.removeprefix('/static/')
            self.assertTrue((Path(settings.BASE_DIR) / 'static' / rel).exists(), f'Missing static file: {ref}')

        # Verify 3D brain, fallback, floating cards, GSAP reveals, and 3D tilt hooks
        self.assertIn('id="hero-brain-stage"', html)
        self.assertIn('id="hero-brain-canvas"', html)
        self.assertIn('id="hero-brain-fallback"', html)
        self.assertIn('data-float-card', html)
        self.assertIn('data-tilt-card', html)
        self.assertIn('data-reveal', html)
