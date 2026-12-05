from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import transaction
from django.utils.html import escape
from django.utils.crypto import get_random_string

from .models import PaymentOrder


class StudentAccountProvisioningError(Exception):
    pass


def _send_payment_credentials_email(payment, student, raw_password):
    subject = 'Payment confirmed - your Internship Portal account details'
    plain_message = (
        f'Hello {payment.full_name},\n\n'
        'Your payment has been confirmed. Your internship enrollment is now paid.\n\n'
        'PAYMENT DETAILS\n'
        f'Order ID: {payment.order_id}\n'
        f'Internship: {payment.course.internship_name}\n'
        f'Company: {payment.course.company_name}\n'
        f'Amount paid: INR {payment.amount}\n'
        'Payment status: PAID\n\n'
        'YOUR LOGIN DETAILS\n'
        f'Student ID (Username): {student.username}\n'
        f'Temporary password: {raw_password}\n\n'
        'Sign in to the Internship Portal with these details and change your '
        'temporary password after logging in. Please do not share your password '
        'with anyone.\n\n'
        'Thank you,\n'
        'Internship Portal Team'
    )

    name = escape(payment.full_name)
    internship = escape(payment.course.internship_name)
    company = escape(payment.course.company_name)
    order_id = escape(payment.order_id)
    amount = escape(payment.amount)
    username = escape(student.username)
    password = escape(raw_password)
    html_message = f"""\
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
</head>
<body style="margin:0;padding:24px;background:#f1f5f9;font-family:Arial,Helvetica,sans-serif;color:#1e293b;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;">
    <tr>
      <td style="padding:28px 32px;background:#0f172a;color:#ffffff;">
        <p style="margin:0 0 8px;color:#7dd3fc;font-size:12px;font-weight:bold;letter-spacing:1.5px;text-transform:uppercase;">Internship Portal</p>
        <h1 style="margin:0;font-size:24px;">Payment confirmed</h1>
      </td>
    </tr>
    <tr>
      <td style="padding:30px 32px;">
        <p style="margin:0 0 16px;font-size:16px;">Hello {name},</p>
        <p style="margin:0 0 24px;color:#475569;line-height:1.6;">Your payment was successful. Your internship enrollment is now confirmed. Keep this email for your payment and account details.</p>
        <h2 style="margin:0 0 12px;font-size:16px;">Payment details</h2>
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;background:#f8fafc;border:1px solid #e2e8f0;">
          <tr><td style="padding:11px 14px;color:#64748b;">Order ID</td><td style="padding:11px 14px;text-align:right;font-weight:bold;">{order_id}</td></tr>
          <tr><td style="padding:11px 14px;color:#64748b;">Internship</td><td style="padding:11px 14px;text-align:right;">{internship}</td></tr>
          <tr><td style="padding:11px 14px;color:#64748b;">Company</td><td style="padding:11px 14px;text-align:right;">{company}</td></tr>
          <tr><td style="padding:11px 14px;color:#64748b;">Amount paid</td><td style="padding:11px 14px;text-align:right;font-weight:bold;">INR {amount}</td></tr>
          <tr><td style="padding:11px 14px;color:#64748b;">Status</td><td style="padding:11px 14px;text-align:right;color:#15803d;font-weight:bold;">PAID</td></tr>
        </table>
        <h2 style="margin:28px 0 12px;font-size:16px;">Your student login</h2>
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border:1px solid #bae6fd;border-radius:8px;background:#f0f9ff;">
          <tr><td style="padding:14px;color:#475569;">Student ID (Username)</td><td style="padding:14px;text-align:right;font-weight:bold;">{username}</td></tr>
          <tr><td style="padding:14px;color:#475569;">Temporary password</td><td style="padding:14px;text-align:right;font-family:monospace;font-weight:bold;">{password}</td></tr>
        </table>
        <p style="margin:20px 0 0;color:#475569;line-height:1.6;">Sign in to the Internship Portal using these details and change your temporary password after logging in. For your security, do not share your password.</p>
      </td>
    </tr>
    <tr>
      <td style="padding:18px 32px;background:#f8fafc;border-top:1px solid #e2e8f0;color:#64748b;font-size:12px;line-height:1.5;">
        This is an automated payment and account confirmation from the Internship Portal. If you did not make this payment, please contact the portal team.
      </td>
    </tr>
  </table>
</body>
</html>
"""

    send_mail(
        subject=subject,
        message=plain_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[payment.email],
        html_message=html_message,
        fail_silently=False,
    )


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
        raw_password = get_random_string(length=12)
        existing_user.set_password(raw_password)
        existing_user.save(update_fields=['password'])
        payment.user = existing_user
        payment.save(update_fields=['user', 'updated_at'])
        _send_payment_credentials_email(payment, existing_user, raw_password)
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

    _send_payment_credentials_email(payment, student, raw_password)
    return student


@transaction.atomic
def apply_cashfree_payment_status(order_id, gateway_status, transaction_id=None):
    payment = PaymentOrder.objects.select_for_update().get(order_id=order_id)
    normalized_status = gateway_status.upper()
    updated_fields = []

    if transaction_id and payment.transaction_id != transaction_id:
        payment.transaction_id = transaction_id
        updated_fields.append('transaction_id')

    if normalized_status == 'SUCCESS' and payment.payment_status != PaymentOrder.Status.PAID:
        payment.payment_status = PaymentOrder.Status.PAID
        updated_fields.append('payment_status')
        payment.save(update_fields=[*updated_fields, 'updated_at'])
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
        updated_fields.append('payment_status')
        payment.save(update_fields=[*updated_fields, 'updated_at'])
        from student_enrollments.models import StudentEnrollment

        StudentEnrollment.objects.filter(payment_order=payment).update(
            payment_status=StudentEnrollment.Status.FAILED,
            updated_at=payment.updated_at,
        )
    elif updated_fields:
        payment.save(update_fields=[*updated_fields, 'updated_at'])

    return payment
