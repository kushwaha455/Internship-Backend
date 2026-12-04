from django.contrib import admin
from .models import InternshipCourse


@admin.register(InternshipCourse)
class InternshipCourseAdmin(admin.ModelAdmin):
    list_display = ('id', 'internship_name', 'company_name', 'logo', 'amount', 'duration_value', 'duration_unit', 'is_active')
    list_filter = ('duration_unit', 'is_active', 'company_name')
    search_fields = ('internship_name', 'company_name')