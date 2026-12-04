from django.db import models


class InternshipCourse(models.Model):
    DURATION_UNIT_CHOICES = (
        ('weeks', 'Weeks'),
        ('months', 'Months'),
    )

    company_name = models.CharField(max_length=150)
    internship_name = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    duration_value = models.PositiveIntegerField()  # Example: 4, 8, 3, 6
    duration_unit = models.CharField(
        max_length=10,
        choices=DURATION_UNIT_CHOICES,
        default='weeks'
    )
    description = models.TextField(blank=True, null=True)
    logo = models.ImageField(upload_to='internship_logos/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.internship_name} - {self.company_name} ({self.duration_value} {self.duration_unit})"