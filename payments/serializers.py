from rest_framework import serializers

from payments.models import PaymentOrder


class CreateEnrollmentPaymentOrderSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()


class CreatePaymentOrderSerializer(serializers.Serializer):
    course_id = serializers.IntegerField(min_value=1)
    customer_name = serializers.CharField(max_length=150)
    customer_email = serializers.EmailField()
    customer_phone = serializers.CharField(max_length=15)


class StudentPaymentHistorySerializer(serializers.ModelSerializer):
    course_id = serializers.IntegerField(source='course.id', read_only=True)
    course_name = serializers.CharField(source='course.internship_name', read_only=True)
    transaction_id = serializers.SerializerMethodField()

    class Meta:
        model = PaymentOrder
        fields = [
            'order_id',
            'transaction_id',
            'course_id',
            'course_name',
            'full_name',
            'email',
            'phone',
            'amount',
            'payment_status',
            'created_at',
            'updated_at',
        ]

    def get_transaction_id(self, obj):
        return obj.transaction_id or None