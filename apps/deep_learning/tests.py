import base64
import io
import json
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image, ImageDraw

from apps.accounts.models import User
from apps.deep_learning.services import (
    LOW_CONFIDENCE_THRESHOLD,
    MAX_UPLOAD_BYTES,
    get_letter_model,
    predict_handwritten_letter,
)


def _pil_to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()


def _pil_to_data_url(img: Image.Image) -> str:
    b64 = base64.b64encode(_pil_to_png_bytes(img)).decode('ascii')
    return f'data:image/png;base64,{b64}'


class DeepLearningHandwritingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            username='dl_student',
            email='dl_student@example.com',
            password='Password123!',
            role=User.Role.STUDENT,
        )
        cls.teacher = User.objects.create_user(
            username='dl_teacher',
            email='dl_teacher@example.com',
            password='Password123!',
            role=User.Role.TEACHER,
        )
        cls.predict_url = reverse('deep_learning:predict_letter')

    def test_model_cached_once(self):
        m1 = get_letter_model()
        m2 = get_letter_model()
        self.assertIs(m1, m2)

    def test_real_emnist_sample_letters_predicted_accurately(self):
        sample_dir = Path(settings.BASE_DIR) / 'data' / 'processed' / 'sample_letters'
        for expected_letter in ['A', 'B', 'C', 'D']:
            sample_path = sample_dir / f'sample_{expected_letter}.png'
            self.assertTrue(sample_path.exists(), f'Missing sample {sample_path}')
            with Image.open(sample_path) as img:
                result = predict_handwritten_letter(img)
            self.assertEqual(result['letter'], expected_letter)
            if expected_letter in ('A', 'B', 'C'):
                self.assertGreaterEqual(result['confidence'], LOW_CONFIDENCE_THRESHOLD)
                self.assertFalse(result['low_confidence'])

    def test_drawn_d_confident_and_ambiguous_flags_low_confidence(self):
        # Clear handwritten uppercase D on white paper should classify with high confidence
        img = Image.new('RGB', (240, 240), (248, 248, 248))
        draw = ImageDraw.Draw(img)
        draw.line([(70, 45), (70, 195)], fill=(20, 20, 20), width=22)
        draw.arc([40, 45, 190, 195], start=-90, end=90, fill=(20, 20, 20), width=22)
        result = predict_handwritten_letter(img)
        self.assertEqual(result['letter'], 'D')
        self.assertGreaterEqual(result['confidence'], LOW_CONFIDENCE_THRESHOLD)
        self.assertFalse(result['low_confidence'])

        # Ambiguous EMNIST sample_D flags low_confidence (< 65%) with retry prompt
        sample_d = Path(settings.BASE_DIR) / 'data' / 'processed' / 'sample_letters' / 'sample_D.png'
        with Image.open(sample_d) as messy:
            messy_res = predict_handwritten_letter(messy)
        self.assertEqual(messy_res['letter'], 'D')
        self.assertTrue(messy_res['low_confidence'])
        self.assertIn('retry', messy_res['message'].lower())

    def test_light_paper_photo_inversion_and_upload_endpoint(self):
        # Black "C" drawn on bright white paper (240x240) should invert polarity and classify as C.
        img = Image.new('RGB', (240, 240), (245, 245, 245))
        draw = ImageDraw.Draw(img)
        draw.arc([55, 45, 195, 195], start=45, end=315, fill=(15, 15, 15), width=22)

        upload = SimpleUploadedFile('letter_c.png', _pil_to_png_bytes(img), content_type='image/png')
        self.client.force_login(self.student)
        resp = self.client.post(self.predict_url, {'image': upload})
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertIn(payload['letter'], ['A', 'B', 'C', 'D'])
        self.assertEqual(payload['letter'], 'C')

    def test_canvas_data_url_prediction(self):
        # White "A" drawn on dark canvas background
        img = Image.new('RGB', (240, 240), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.line([(120, 40), (65, 200)], fill=(255, 255, 255), width=20)
        draw.line([(120, 40), (175, 200)], fill=(255, 255, 255), width=20)
        draw.line([(82, 140), (158, 140)], fill=(255, 255, 255), width=18)

        self.client.force_login(self.student)
        resp = self.client.post(self.predict_url, {'canvas_data': _pil_to_data_url(img)})
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertEqual(payload['letter'], 'A')

    def test_file_validation_rejects_bad_type_corrupt_oversized_and_blank(self):
        self.client.force_login(self.student)

        bad_ext = SimpleUploadedFile('notes.txt', b'not an image', content_type='text/plain')
        r1 = self.client.post(self.predict_url, {'image': bad_ext})
        self.assertEqual(r1.status_code, 400)

        corrupt_png = SimpleUploadedFile('bad.png', b'corrupted-bytes', content_type='image/png')
        r2 = self.client.post(self.predict_url, {'image': corrupt_png})
        self.assertEqual(r2.status_code, 400)

        oversized = SimpleUploadedFile('huge.png', b'x' * (MAX_UPLOAD_BYTES + 10), content_type='image/png')
        r3 = self.client.post(self.predict_url, {'image': oversized})
        self.assertEqual(r3.status_code, 400)

        blank = Image.new('RGB', (120, 120), (0, 0, 0))
        r4 = self.client.post(self.predict_url, {'canvas_data': _pil_to_data_url(blank)})
        self.assertEqual(r4.status_code, 400)

    def test_anonymous_redirected_and_teacher_ocr_page_loads(self):
        r_anon = self.client.post(self.predict_url, {})
        self.assertEqual(r_anon.status_code, 302)

        self.client.force_login(self.teacher)
        r_page = self.client.get(reverse('deep_learning:ocr_grading'))
        self.assertEqual(r_page.status_code, 200)
        self.assertContains(r_page, 'Handwritten Answer Recognition Model')
