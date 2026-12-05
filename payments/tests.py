from decimal import Decimal
import json
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from internships.models import InternshipCourse
from .models import PaymentOrder
from student_enrollments.models import StudentEnrollment


@override_settings(
    CASHFREE_APP_ID='test-app-id',
    CASHFREE_SECRET_KEY='test-secret',
    CASHFREE_URL='https://sandbox.cashfree.com/pg',
)
class CreatePaymentOrderTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.course = InternshipCourse.objects.create(
            company_name='Example',
            internship_name='Backend Internship',
            amount='499.00',
            duration_value=4,
            duration_unit='weeks',
        )

    @patch('payments.cashfree.urlopen')
    def test_creates_order_using_active_course_price(self, urlopen):
        urlopen.return_value = BytesIO(
            b'{"payment_session_id":"session_test_123"}'
        )

        response = self.client.post(
            '/api/payments/orders/',
            {
                'course_id': self.course.pk,
                'customer_name': 'Test Student',
                'customer_email': 'student@example.com',
                'customer_phone': '9876543210',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['amount'], '499.00')
        self.assertEqual(
            PaymentOrder.objects.get(order_id=response.data['order_id']).amount,
            Decimal('499.00'),
        )
        sent_order = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(sent_order['order_amount'], 499.0)
        self.assertEqual(sent_order['customer_details']['customer_email'], 'student@example.com')

    @patch('payments.cashfree.urlopen')
    def test_rejects_inactive_course_without_contacting_cashfree(self, urlopen):
        self.course.is_active = False
        self.course.save(update_fields=['is_active'])

        response = self.client.post(
            '/api/payments/orders/',
            {
                'course_id': self.course.pk,
                'customer_name': 'Test Student',
                'customer_email': 'student@example.com',
                'customer_phone': '9876543210',
            },
            format='json',
        )

        self.assertEqual(response.status_code, 404)
        urlopen.assert_not_called()

    @patch('payments.cashfree.urlopen')
    def test_enrollment_order_uses_saved_student_and_course_details(self, urlopen):
        urlopen.return_value = BytesIO(
            b'{"payment_session_id":"session_enrollment_123"}'
        )
        enrollment = StudentEnrollment.objects.create(
            full_name='Test Student',
            date_of_birth='2000-01-02',
            course_name='BCA',
            course_year='Third year',
            semester='Sixth semester',
            city='Delhi',
            university_name='Example University',
            phone='+919876543210',
            email='student@example.com',
            internship_course=self.course,
        )

        response = self.client.post(
            '/api/payments/orders/',
            {'enrollment_id': str(enrollment.pk)},
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.payment_order_id, PaymentOrder.objects.get(
            order_id=response.data['order_id']
        ).pk)
        self.assertEqual(enrollment.payment_status, StudentEnrollment.Status.PENDING)
        sent_order = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(sent_order['customer_details']['customer_phone'], '+919876543210')


class StudentPaymentHistoryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username='STU0099',
            email='student@example.com',
            password='strong-test-password',
            role='student',
        )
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
            email=self.user.email,
            phone='9876543210',
            amount='499.00',
            order_id='it_history_order',
            transaction_id='12345678901234',
            payment_status=PaymentOrder.Status.PAID,
        )
        self.client.force_authenticate(user=self.user)

    def test_history_includes_cashfree_transaction_id_and_course_name(self):
        response = self.client.get('/api/payments/history/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        payment = response.data['payments'][0]
        self.assertEqual(payment['transaction_id'], '12345678901234')
        self.assertEqual(payment['course_id'], self.course.pk)
        self.assertEqual(payment['course_name'], 'Backend Internship')
        self.assertNotIn('course_title', payment)
