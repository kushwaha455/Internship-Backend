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
    
class StudentPurchasedCourseSerializer(serializers.ModelSerializer):
    course_id = serializers.IntegerField(source='internship_course.id', read_only=True)
    course_title = serializers.CharField(source='internship_course.title', read_only=True)
    course_description = serializers.CharField(
        source='internship_course.description',
        read_only=True,
        allow_null=True,
        default='',
    )
    duration = serializers.CharField(
        source='internship_course.duration',
        read_only=True,
        allow_null=True,
        default='',
    )
    course_image = serializers.SerializerMethodField()
    amount_paid = serializers.DecimalField(
        source='payment_order.amount',
        max_digits=10,
        decimal_places=2,
        read_only=True,
        allow_null=True,
    )
    order_id = serializers.CharField(
        source='payment_order.order_id',
        read_only=True,
        allow_null=True,
    )
    purchased_at = serializers.DateTimeField(
        source='payment_order.updated_at',
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = StudentEnrollment
        fields = [
            'id',
            'course_id',
            'course_title',
            'course_description',
            'duration',
            'course_image',
            'payment_status',
            'amount_paid',
            'order_id',
            'purchased_at',
            'created_at',
        ]

    def get_course_image(self, obj):
        request = self.context.get('request')
        image = getattr(obj.internship_course, 'image', None)
        if not image:
            return None
        return request.build_absolute_uri(image.url) if request else image.url
