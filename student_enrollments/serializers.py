from django.utils import timezone
from rest_framework import serializers

from internships.models import InternshipCourse
from .models import StudentEnrollment, phone_number_validator


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return value.strip().lower()


class VerifyEmailOTPSerializer(EmailSerializer):
    code = serializers.RegexField(regex=r'^\d{6}$')


class StudentEnrollmentSerializer(serializers.ModelSerializer):
    internship_course = serializers.PrimaryKeyRelatedField(read_only=True)
    internship_course_id = serializers.PrimaryKeyRelatedField(
        source='internship_course',
        queryset=InternshipCourse.objects.filter(is_active=True),
        write_only=True,
    )
    phone = serializers.CharField(
        max_length=16,
        validators=[phone_number_validator],
    )

    class Meta:
        model = StudentEnrollment
        fields = [
            'id',
            'full_name',
            'date_of_birth',
            'course_name',
            'course_year',
            'semester',
            'city',
            'university_name',
            'phone',
            'email',
            'internship_course',
            'internship_course_id',
            'payment_status',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'payment_status', 'created_at', 'updated_at']

    def validate_email(self, value):
        return value.strip().lower()

    def validate_date_of_birth(self, value):
        if value >= timezone.localdate():
            raise serializers.ValidationError('Date of birth must be in the past.')
        return value
