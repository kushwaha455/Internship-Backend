from django.contrib.auth import get_user_model
from django.utils.crypto import get_random_string
from django.core.mail import send_mail
from django.conf import settings

User = get_user_model()


def create_student_account_and_send_mail(enrollment):
    if enrollment.user:
        return enrollment.user

    student_id = f"STU{enrollment.id:04d}"  # Example: STU0001
    raw_password = get_random_string(length=8)

    student_user = User.objects.create_user(
        username=student_id,
        email=enrollment.email,
        first_name=enrollment.full_name,
        password=raw_password,
        role='student'
    )

    enrollment.user = student_user
    enrollment.save()

    send_mail(
        subject='Internship Payment Confirmed - Your Login Credentials',
        message=(
            f"Hi {enrollment.full_name},\n\n"
            f"Your internship payment (Order ID: {enrollment.order_id}) is successful!\n\n"
            f"Login Credentials:\n"
            f"Student ID (Username): {student_id}\n"
            f"Password: {raw_password}\n\n"
            f"Please login and change your password."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[enrollment.email],
        fail_silently=False,
    )

    return student_user