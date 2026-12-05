from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from django.utils.crypto import get_random_string

from .models import PaymentOrder


class StudentAccountProvisioningError(Exception):
    pass


def provision_student_account(payment):
    if payment.user_id:
        return payment.user

    user_model = get_user_model()
    existing_user = user_model.objects.filter(email__iexact=payment.email).first()
    if existing_user:
        if existing_user.is_superuser or existing_user.role != 'student':
            raise StudentAccountProvisioningError(
                'The payment email is already assigned to a non-student account.'
            )
        payment.user = existing_user
        payment.save(update_fields=['user', 'updated_at'])
        send_mail(
            subject='Internship Payment Confirmed',
            message=f'Hi {payment.full_name}, your payment (Order ID: {payment.order_id}) is successful.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[payment.email],
            fail_silently=False,
        )
        return existing_user

    username = f'STU{payment.pk:04d}'
    base_username = username
    suffix = 1
    while user_model.objects.filter(username=username).exists():
        username = f'{base_username}_{suffix}'
        suffix += 1

    raw_password = get_random_string(length=12)
    student = user_model.objects.create_user(
        username=username,
        email=payment.email,
        first_name=payment.full_name,
        phone=payment.phone,
        password=raw_password,
        role='student',
    )
    payment.user = student
    payment.save(update_fields=['user', 'updated_at'])

    send_mail(
        subject='Internship Payment Confirmed - Your Login Credentials',
        message=(
            f'Hi {payment.full_name},\n\n'
            f'Your internship payment (Order ID: {payment.order_id}) is successful.\n\n'
            f'Student ID (Username): {username}\n'
            f'Password: {raw_password}\n\n'
            'Please login and change your password.'
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[payment.email],
        fail_silently=False,
    )
    return student


@transaction.atomic
def apply_cashfree_payment_status(order_id, gateway_status):
    payment = PaymentOrder.objects.select_for_update().get(order_id=order_id)
    normalized_status = gateway_status.upper()

    if normalized_status == 'SUCCESS' and payment.payment_status != PaymentOrder.Status.PAID:
        payment.payment_status = PaymentOrder.Status.PAID
        payment.save(update_fields=['payment_status', 'updated_at'])
        from student_enrollments.models import StudentEnrollment

        StudentEnrollment.objects.filter(payment_order=payment).update(
            payment_status=StudentEnrollment.Status.PAID,
            updated_at=payment.updated_at,
        )
        provision_student_account(payment)
    elif (
        normalized_status in {'FAILED', 'USER_DROPPED'}
        and payment.payment_status == PaymentOrder.Status.PENDING
    ):
        payment.payment_status = PaymentOrder.Status.FAILED
        payment.save(update_fields=['payment_status', 'updated_at'])
        from student_enrollments.models import StudentEnrollment

        StudentEnrollment.objects.filter(payment_order=payment).update(
            payment_status=StudentEnrollment.Status.FAILED,
            updated_at=payment.updated_at,
        )

    return payment
