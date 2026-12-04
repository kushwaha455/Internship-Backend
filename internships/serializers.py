from rest_framework import serializers
from .models import InternshipCourse


class InternshipCourseSerializer(serializers.ModelSerializer):
    duration_display = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = InternshipCourse
        fields = [
            'id',
            'company_name',
            'internship_name',
            'amount',
            'duration_value',
            'duration_unit',
            'duration_display',
            'description',
            'logo',
            'is_active',
            'created_at',
            'updated_at',
        ]

    def get_duration_display(self, obj):
        return f"{obj.duration_value} {obj.duration_unit.capitalize()}"