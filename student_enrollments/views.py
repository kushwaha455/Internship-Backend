from datetime import timedelta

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
            send_mail(
                subject='Verify your student enrollment email',
                message=f'Your email verification code is {code}. It expires in 10 minutes.',
                from_email=None,
                recipient_list=[email],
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
