from rest_framework import viewsets
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from auth.permissions import IsAdminRole
from .models import InternshipCourse
from .serializers import InternshipCourseSerializer


class InternshipCourseViewSet(viewsets.ModelViewSet):
    serializer_class = InternshipCourseSerializer
    parser_classes = [MultiPartParser, FormParser]

    def get_queryset(self):
        # Admin ko active aur inactive dono courses dikhenge; public/students ko sirf active courses
        user = self.request.user
        if user and user.is_authenticated and (user.is_superuser or user.role == 'admin'):
            return InternshipCourse.objects.all().order_by('-created_at')
        return InternshipCourse.objects.filter(is_active=True).order_by('-created_at')

    def get_permissions(self):
        # Course list/detail koi bhi dekh sakta hai, lekin Create/Update/Delete sirf Admin kar sakta hai
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAdminRole()]