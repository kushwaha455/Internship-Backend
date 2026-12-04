from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from PIL import Image
from rest_framework.test import APIClient

from .models import InternshipCourse


class InternshipCourseLogoTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        media_settings = override_settings(MEDIA_ROOT=Path(self.media_dir.name))
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.addCleanup(self.media_dir.cleanup)
        self.client = APIClient()

    def create_logo_file(self):
        image_buffer = BytesIO()
        Image.new('RGB', (1, 1), color='purple').save(image_buffer, format='PNG')
        return SimpleUploadedFile(
            'company-logo.png',
            image_buffer.getvalue(),
            content_type='image/png',
        )

    def test_admin_can_upload_logo_with_course(self):
        self.client.force_authenticate(
            user=SimpleNamespace(
                is_authenticated=True,
                is_superuser=False,
                role='admin',
            )
        )
        response = self.client.post(
            reverse('internship-courses-list'),
            {
                'company_name': 'Example Company',
                'internship_name': 'Software Intern',
                'amount': '100.00',
                'duration_value': 8,
                'duration_unit': 'weeks',
                'logo': self.create_logo_file(),
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, 201)
        course = InternshipCourse.objects.get()
        self.assertTrue(course.logo.storage.exists(course.logo.name))
        self.assertIn('/media/internship_logos/', response.data['logo'])
