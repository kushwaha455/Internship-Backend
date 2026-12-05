from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import get_random_string
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from auth.permissions import IsAdminRole

from .models import EmailVerification, StudentEnrollment
from .serializers import (
    EmailSerializer,
    StudentEnrollmentSerializer,
    StudentPurchasedCourseSerializer,
    VerifyEmailOTPSerializer,
)


class RequestEmailOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        now = timezone.now()

        with transaction.atomic():
            verification = (
                EmailVerification.objects.select_for_update()
                .filter(email=email)
                .first()
            )
            if verification and now - verification.last_sent_at < timedelta(seconds=60):
                return Response(
                    {'error': 'Wait before requesting another verification code.'},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            code = get_random_string(length=6, allowed_chars='0123456789')
            if verification is None:
                verification = EmailVerification(email=email)
            verification.code_hash = make_password(code)
            verification.expires_at = now + timedelta(minutes=10)
            verification.last_sent_at = now
            verification.attempts = 0
            verification.verified_at = None
            verification.consumed_at = None
            verification.save()
            subject = f'{code} is your Internship Portal verification code'
            plain_message = (
                'Hello,\n\n'
                'Thank you for applying to the Internship Portal.\n'
                f'Your 6-digit email verification code is: {code}\n\n'
                'This code is valid for 10 minutes. Please do not share it with anyone.\n\n'
                'Best regards,\n'
                'Internship Portal Team'
            )
            html_message = f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
</head>
<body style="margin:0; padding:0; background-color:#f4f6f9; font-family:'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background-color:#f4f6f9; padding:32px 16px;">
    <tr>
      <td align="center">
        <table width="100%" cellpadding="0" cellspacing="0" style="max-width:520px; background-color:#ffffff; border-radius:12px; overflow:hidden; box-shadow:0 4px 16px rgba(15,23,42,0.08);">
          <tr>
            <td style="background:linear-gradient(135deg, #1e293b 0%, #0f172a 100%); padding:24px 32px; text-align:center;">
              <span style="display:inline-block; font-size:11px; letter-spacing:2px; text-transform:uppercase; color:#38bdf8; font-weight:700; margin-bottom:6px;">
                Student Enrollment Verification
              </span>
              <h1 style="margin:0; color:#ffffff; font-size:22px; font-weight:700;">
                Internship Portal
              </h1>
            </td>
          </tr>
          <tr>
            <td style="padding:32px;">
              <p style="margin:0 0 16px; color:#334155; font-size:15px; line-height:1.6;">
                Hi there,
              </p>
              <p style="margin:0 0 24px; color:#475569; font-size:15px; line-height:1.6;">
                Please use the verification code below to confirm your email address and continue with your internship enrollment:
              </p>
              <div style="background-color:#f8fafc; border:1px dashed #94a3b8; border-radius:10px; padding:20px; text-align:center; margin-bottom:24px;">
                <span style="display:block; font-size:11px; text-transform:uppercase; letter-spacing:1.5px; color:#64748b; margin-bottom:8px; font-weight:600;">
                  Your One-Time Password
                </span>
                <span style="font-family:'Courier New', monospace; font-size:32px; font-weight:800; letter-spacing:8px; color:#0f172a;">
                  {code}
                </span>
              </div>
              <p style="margin:0 0 12px; color:#64748b; font-size:13px; line-height:1.5;">
                &#9203; This code will expire in <strong>10 minutes</strong>. For your security, never share this code with anyone.
              </p>
              <p style="margin:0; color:#94a3b8; font-size:12px; line-height:1.5;">
                If you did not request this verification, you can safely ignore this email.
              </p>
            </td>
          </tr>
          <tr>
            <td style="background-color:#f8fafc; padding:18px 32px; border-top:1px solid #e2e8f0; text-align:center;">
              <p style="margin:0; color:#94a3b8; font-size:12px;">
                &copy; 2026 Internship Portal. All rights reserved.
              </p>
            </td>
          </tr>
        </table>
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
                recipient_list=[email],
                html_message=html_message,
                fail_silently=False,
            )

        return Response(
            {'message': 'Verification code sent.'},
            status=status.HTTP_200_OK,
        )


class VerifyEmailOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyEmailOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        now = timezone.now()

        with transaction.atomic():
            verification = (
                EmailVerification.objects.select_for_update()
                .filter(email=serializer.validated_data['email'])
                .first()
            )
            if (
                verification is None
                or verification.consumed_at is not None
                or verification.expires_at <= now
            ):
                return Response(
                    {'error': 'Verification code is invalid or expired.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if verification.attempts >= 5:
                return Response(
                    {'error': 'Too many verification attempts. Request a new code.'},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            if not check_password(serializer.validated_data['code'], verification.code_hash):
                verification.attempts += 1
                verification.save(update_fields=['attempts', 'updated_at'])
                return Response(
                    {'error': 'Verification code is invalid or expired.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            verification.verified_at = now
            verification.save(update_fields=['verified_at', 'updated_at'])

        return Response({'message': 'Email verified.'}, status=status.HTTP_200_OK)


class StudentEnrollmentViewSet(viewsets.ModelViewSet):
    serializer_class = StudentEnrollmentSerializer
    queryset = StudentEnrollment.objects.select_related(
        'internship_course',
        'payment_order',
    )

    def get_permissions(self):
        if self.action == 'create':
            return [AllowAny()]
        if self.action == 'destroy':
            return [IsAdminRole()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return self.queryset.none()
        if user.is_superuser or user.role == 'admin':
            return self.queryset
        return self.queryset.filter(payment_order__user=user)

    def get_serializer(self, *args, **kwargs):
        serializer = super().get_serializer(*args, **kwargs)
        if self.action in {'update', 'partial_update'}:
            serializer.fields['email'].read_only = True
            serializer.fields['internship_course_id'].read_only = True
        return serializer

    def perform_create(self, serializer):
        email = serializer.validated_data['email']
        with transaction.atomic():
            verification = (
                EmailVerification.objects.select_for_update()
                .filter(email=email)
                .first()
            )
            if (
                verification is None
                or verification.verified_at is None
                or verification.consumed_at is not None
                or verification.expires_at <= timezone.now()
            ):
                raise ValidationError({
                    'email': 'Verify this email address before creating an enrollment.'
                })

            serializer.save()
            verification.consumed_at = timezone.now()
            verification.save(update_fields=['consumed_at', 'updated_at'])
            
class MyPurchasedCoursesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        enrollments = (
            StudentEnrollment.objects.select_related('internship_course', 'payment_order')
            .filter(
                Q(payment_order__user=user) | Q(email__iexact=user.email),
                payment_status=StudentEnrollment.Status.PAID,
            )
            .distinct()
            .order_by('-created_at')
        )

        serializer = StudentPurchasedCourseSerializer(
            enrollments,
            many=True,
            context={'request': request},
        )
        return Response(
            {
                'count': enrollments.count(),
                'courses': serializer.data,
            },
            status=status.HTTP_200_OK,
        )
