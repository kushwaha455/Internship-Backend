from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    RequestEmailOTPView,
    StudentEnrollmentViewSet,
    VerifyEmailOTPView,
)


router = DefaultRouter()
router.register('enrollments', StudentEnrollmentViewSet, basename='student-enrollment')

urlpatterns = [
    path('email-otp/send/', RequestEmailOTPView.as_view(), name='send-enrollment-email-otp'),
    path('email-otp/verify/', VerifyEmailOTPView.as_view(), name='verify-enrollment-email-otp'),
    path('', include(router.urls)),
]
