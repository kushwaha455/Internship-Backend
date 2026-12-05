from rest_framework import serializers


class CreateEnrollmentPaymentOrderSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()


class CreatePaymentOrderSerializer(serializers.Serializer):
    course_id = serializers.IntegerField(min_value=1)
    customer_name = serializers.CharField(max_length=150)
    customer_email = serializers.EmailField()
    customer_phone = serializers.CharField(max_length=15)
