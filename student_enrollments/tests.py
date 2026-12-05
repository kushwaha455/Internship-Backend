from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from internships.models import InternshipCourse
from payments.models import PaymentOrder

from .models import EmailVerification, StudentEnrollment


class StudentEnrollmentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.course = InternshipCourse.objects.create(
            company_name='Example',
            internship_name='Backend Internship',
            amount='499.00',
            duration_value=4,
            duration_unit='weeks',
        )

    @patch('student_enrollments.views.send_mail')
    @patch('student_enrollments.views.get_random_string', return_value='123456')
    def test_email_otp_is_required_before_enrollment_creation(
        self,
        _get_random_string,
        send_mail,
    ):
        response = self.client.post(
            '/api/student-enrollments/email-otp/send/',
            {'email': 'student@example.com'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        send_mail.assert_called_once()
        mail = send_mail.call_args.kwargs
        self.assertEqual(
            mail['subject'],
            '123456 is your Internship Portal verification code',
        )
        self.assertIn('Your 6-digit email verification code is: 123456', mail['message'])
        self.assertIn('This code is valid for 10 minutes.', mail['message'])
        self.assertIn('123456', mail['html_message'])
        self.assertIn('This code will expire in <strong>10 minutes</strong>', mail['html_message'])

        response = self.client.post(
            '/api/student-enrollments/email-otp/verify/',
            {'email': 'student@example.com', 'code': '123456'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            '/api/student-enrollments/enrollments/',
            {
                'full_name': 'Test Student',
                'date_of_birth': '2000-01-02',
                'course_name': 'BCA',
                'course_year': 'Third year',
                'semester': 'Sixth semester',
                'city': 'Delhi',
                'university_name': 'Example University',
                'phone': '+919876543210',
                'email': 'student@example.com',
                'internship_course_id': self.course.pk,
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['payment_status'], StudentEnrollment.Status.PENDING)
        self.assertTrue(
            EmailVerification.objects.get(email='student@example.com').consumed_at
        )

    def test_rejects_bad_phone_and_unverified_email(self):
        response = self.client.post(
            '/api/student-enrollments/enrollments/',
            {
                'full_name': 'Test Student',
                'date_of_birth': '2000-01-02',
                'course_name': 'BCA',
                'course_year': 'Third year',
                'semester': 'Sixth semester',
                'city': 'Delhi',
                'university_name': 'Example University',
                'phone': 'not-a-number',
                'email': 'student@example.com',
                'internship_course_id': self.course.pk,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(StudentEnrollment.objects.count(), 0)

    def test_students_only_list_their_own_paid_enrollments(self):
        user_model = get_user_model()
        student = user_model.objects.create_user(
            username='STU0001',
            email='student@example.com',
            password='strong-test-password',
            role='student',
        )
        other_student = user_model.objects.create_user(
            username='STU0002',
            email='other@example.com',
            password='strong-test-password',
            role='student',
        )
        own_payment = PaymentOrder.objects.create(
            course=self.course,
            full_name='Test Student',
            email=student.email,
            phone='+919876543210',
            amount='499.00',
            order_id='it_own_order',
            payment_status=PaymentOrder.Status.PAID,
            user=student,
        )
        other_payment = PaymentOrder.objects.create(
            course=self.course,
            full_name='Other Student',
            email=other_student.email,
            phone='+919876543211',
            amount='499.00',
            order_id='it_other_order',
            payment_status=PaymentOrder.Status.PAID,
            user=other_student,
        )
        StudentEnrollment.objects.create(
            full_name='Test Student',
            date_of_birth='2000-01-02',
            course_name='BCA',
            course_year='Third year',
            semester='Sixth semester',
            city='Delhi',
            university_name='Example University',
            phone='+919876543210',
            email=student.email,
            internship_course=self.course,
            payment_order=own_payment,
            payment_status=StudentEnrollment.Status.PAID,
        )
        StudentEnrollment.objects.create(
            full_name='Other Student',
            date_of_birth='2001-02-03',
            course_name='BCom',
            course_year='Second year',
            semester='Fourth semester',
            city='Mumbai',
            university_name='Other University',
            phone='+919876543211',
            email=other_student.email,
            internship_course=self.course,
            payment_order=other_payment,
            payment_status=StudentEnrollment.Status.PAID,
        )
        self.client.force_authenticate(user=student)

        response = self.client.get('/api/student-enrollments/enrollments/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['email'], student.email)
