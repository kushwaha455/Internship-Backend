import base64
import hashlib
import hmac
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from internships.models import InternshipCourse
from payments.models import PaymentOrder
from student_enrollments.models import StudentEnrollment


@override_settings(CASHFREE_SECRET_KEY='test-webhook-secret')
class CashfreeWebhookTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.course = InternshipCourse.objects.create(
            company_name='Example',
            internship_name='Backend Internship',
            amount='499.00',
            duration_value=4,
            duration_unit='weeks',
        )
        self.payment = PaymentOrder.objects.create(
            course=self.course,
            full_name='Test Student',
            email='student@example.com',
            phone='9876543210',
            amount='499.00',
            order_id='it_test_order',
        )
        self.enrollment = StudentEnrollment.objects.create(
            full_name='Test Student',
            date_of_birth='2000-01-02',
            course_name='BCA',
            course_year='Third year',
            semester='Sixth semester',
            city='Delhi',
            university_name='Example University',
            phone='9876543210',
            email='student@example.com',
            internship_course=self.course,
            payment_order=self.payment,
        )
        self.timestamp = '1730000000000'
        self.payload = json.dumps({
            'data': {
                'order': {'order_id': self.payment.order_id},
                'payment': {
                    'cf_payment_id': 12345678901234,
                    'payment_status': 'SUCCESS',
                },
            },
        }).encode()

    def post_webhook(self, signature=None):
        signature = signature or base64.b64encode(
            hmac.new(
                b'test-webhook-secret',
                self.timestamp.encode() + self.payload,
                hashlib.sha256,
            ).digest()
        ).decode()
        return self.client.post(
            '/api/webhooks/cashfree/',
            data=self.payload,
            content_type='application/json',
            HTTP_X_WEBHOOK_TIMESTAMP=self.timestamp,
            HTTP_X_WEBHOOK_SIGNATURE=signature,
        )

    @patch('payments.services.send_mail')
    def test_valid_success_webhook_marks_paid_and_provisions_once(self, send_mail):
        first_response = self.post_webhook()
        second_response = self.post_webhook()

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.payment_status, PaymentOrder.Status.PAID)
        self.assertEqual(self.payment.transaction_id, '12345678901234')
        self.assertIsNotNone(self.payment.user_id)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.payment_status, StudentEnrollment.Status.PAID)
        send_mail.assert_called_once()

    @patch('payments.services.send_mail')
    def test_existing_student_receives_reissued_login_credentials(
        self,
        send_mail,
    ):
        user = get_user_model().objects.create_user(
            username='STU0007',
            email=self.payment.email,
            password='old-test-password',
            role='student',
        )

        with patch(
            'payments.services.get_random_string',
            return_value='TempPass1234',
        ):
            response = self.post_webhook()

        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(check_password('TempPass1234', user.password))
        self.assertFalse(check_password('old-test-password', user.password))
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.user_id, user.pk)
        send_mail.assert_called_once()
        mail = send_mail.call_args.kwargs
        self.assertEqual(mail['recipient_list'], [self.payment.email])
        self.assertIn('Payment confirmed', mail['subject'])
        message = mail['message']
        self.assertIn('STU0007', message)
        self.assertIn('TempPass1234', message)
        self.assertIn('Order ID: it_test_order', message)
        self.assertIn('Backend Internship', message)
        self.assertIn('Amount paid: INR 499.00', message)
        self.assertIn('Company: Example', message)
        self.assertIn('Payment confirmed', mail['html_message'])
        self.assertIn('TempPass1234', mail['html_message'])

    def test_invalid_signature_does_not_change_payment(self):
        response = self.post_webhook(signature='invalid-signature')

        self.assertEqual(response.status_code, 403)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.payment_status, PaymentOrder.Status.PENDING)
        self.enrollment.refresh_from_db()
        self.assertEqual(self.enrollment.payment_status, StudentEnrollment.Status.PENDING)
