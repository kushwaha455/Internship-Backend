from django.contrib.auth import authenticate, get_user_model
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import LoginSerializer, UserSerializer
from .permissions import IsAdminRole, IsStudentRole

User = get_user_model()


# 1. Common Login API (Admin & Student dono bina role select kiye ID/Email + Password se login karenge)
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        login_id = serializer.validated_data['username'].strip()
        password = serializer.validated_data['password']

        # Agar Email daala gaya hai to uska username nikal lein, warna direct Student ID / Username use karein
        if '@' in login_id:
            user_obj = User.objects.filter(email=login_id).first()
            username = user_obj.username if user_obj else login_id
        else:
            username = login_id

        user = authenticate(username=username, password=password)

        if user is None:
            return Response(
                {'error': 'Invalid ID/Email or Password'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if not user.is_active:
            return Response(
                {'error': 'Your account is inactive'},
                status=status.HTTP_403_FORBIDDEN
            )

        role = 'admin' if (user.is_superuser or user.role == 'admin') else 'student'
        refresh = RefreshToken.for_user(user)

        return Response({
            'message': 'Login successful',
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': {
                'id': user.id,
                'username': user.username,
                'name': user.first_name,
                'email': user.email,
                'phone': user.phone,
                'role': role
            }
        }, status=status.HTTP_200_OK)


# 2. Logged-in User Profile API (Admin & Student dono ke liye)
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        data = serializer.data
        data['role'] = 'admin' if (request.user.is_superuser or request.user.role == 'admin') else 'student'
        return Response(data, status=status.HTTP_200_OK)


# 3. Admin Protected API: Saare registered students ki list dekhne ke liye
class AdminStudentListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        students = User.objects.filter(role='student', is_superuser=False).order_by('-date_joined')
        serializer = UserSerializer(students, many=True)
        return Response({
            'total_students': students.count(),
            'students': serializer.data
        }, status=status.HTTP_200_OK)


# 4. Student Protected API: Student dashboard data
class StudentDashboardView(APIView):
    permission_classes = [IsStudentRole]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response({
            'message': f"Welcome {request.user.first_name or request.user.username}",
            'profile': serializer.data
        }, status=status.HTTP_200_OK)