from django.urls import path
from .views import (
    LoginView,
    MeView,
    AdminStudentListView,
    StudentDashboardView,
)

urlpatterns = [
    path('login/', LoginView.as_view(), name='login'),
    path('me/', MeView.as_view(), name='me'),
    path('admin/students/', AdminStudentListView.as_view(), name='admin-students'),
    path('student/dashboard/', StudentDashboardView.as_view(), name='student-dashboard'),
]