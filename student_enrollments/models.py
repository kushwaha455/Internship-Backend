import uuid

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from internships.models import InternshipCourse


phone_number_validator = RegexValidator(
    regex=r'^\+?[1-9]\d{7,14}$',
    message='Enter a valid phone number in international format.',
)


class StudentEnrollment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PAID = 'paid', 'Paid'
        FAILED = 'failed', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    full_name = models.CharField(max_length=150)
    date_of_birth = models.DateField()
    course_name = models.CharField(max_length=150)
    course_year = models.CharField(max_length=30)
    semester = models.CharField(max_length=30)
    city = models.CharField(max_length=100)
    university_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=16, validators=[phone_number_validator])
    email = models.EmailField()
    internship_course = models.ForeignKey(
        InternshipCourse,
        on_delete=models.PROTECT,
        related_name='student_enrollments',
    )
    payment_order = models.OneToOneField(
        'payments.PaymentOrder',
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
        related_name='student_enrollment',
    )
    payment_status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.full_name} - {self.course_name}'


class EmailVerification(models.Model):
    email = models.EmailField(unique=True)
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    last_sent_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    verified_at = models.DateTimeField(blank=True, null=True)
    consumed_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)
