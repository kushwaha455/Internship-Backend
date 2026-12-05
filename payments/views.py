import uuid
from django.db.models import Q

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from internships.models import InternshipCourse
from student_enrollments.models import StudentEnrollment

from .cashfree import CashfreeAPIError, create_cashfree_order
from .models import PaymentOrder
from .serializers import (
    CreateEnrollmentPaymentOrderSerializer,
    CreatePaymentOrderSerializer,
    StudentPaymentHistorySerializer,
)


class CreatePaymentOrderView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        enrollment = None
        if 'enrollment_id' in request.data:
            serializer = CreateEnrollmentPaymentOrderSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            enrollment = StudentEnrollment.objects.select_related(
                'internship_course',
                'payment_order',
            ).filter(pk=serializer.validated_data['enrollment_id']).first()
            if enrollment is None:
                return Response(
                    {'error': 'Student enrollment not found.'},
                    status=status.HTTP_404_NOT_FOUND,
                )
            if enrollment.payment_status == StudentEnrollment.Status.PAID:
                return Response(
                    {'error': 'This enrollment is already paid.'},
                    status=status.HTTP_409_CONFLICT,
                )
            if (
                enrollment.payment_order_id
                and enrollment.payment_order.payment_status == PaymentOrder.Status.PENDING
                and enrollment.payment_order.payment_session_id
            ):
                return self._order_response(enrollment.payment_order)
            course = enrollment.internship_course
            if not course.is_active:
                return Response(
                    {'error': 'The internship course is not active.'},
                    status=status.HTTP_409_CONFLICT,
                )
            customer = {
                'full_name': enrollment.full_name,
                'email': enrollment.email,
                'phone': enrollment.phone,
            }
        else:
            serializer = CreatePaymentOrderSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            course = InternshipCourse.objects.filter(
                pk=data['course_id'],
                is_active=True,
            ).first()
            if course is None:
                return Response(
                    {'error': 'Active internship course not found.'},
                    status=status.HTTP_404_NOT_FOUND,
                )
            customer = {
                'full_name': data['customer_name'],
                'email': data['customer_email'],
                'phone': data['customer_phone'],
            }

        payment = PaymentOrder.objects.create(
            course=course,
            full_name=customer['full_name'],
            email=customer['email'],
            phone=customer['phone'],
            amount=course.amount,
            order_id=f'it_{uuid.uuid4().hex}',
        )
        try:
            payment.payment_session_id = create_cashfree_order(payment)
        except CashfreeAPIError as exc:
            payment.payment_status = PaymentOrder.Status.FAILED
            payment.save(update_fields=['payment_status', 'updated_at'])
            if enrollment is not None:
                enrollment.payment_order = payment
                enrollment.payment_status = StudentEnrollment.Status.FAILED
                enrollment.save(update_fields=['payment_order', 'payment_status', 'updated_at'])
            return Response(
                {'error': str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        payment.save(update_fields=['payment_session_id', 'updated_at'])
        if enrollment is not None:
            enrollment.payment_order = payment
            enrollment.payment_status = StudentEnrollment.Status.PENDING
            enrollment.save(update_fields=['payment_order', 'payment_status', 'updated_at'])
        return self._order_response(payment, created=True)

    @staticmethod
    def _order_response(payment, created=False):
        response_status = (
            status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )
        return Response(
            {
                'order_id': payment.order_id,
                'payment_session_id': payment.payment_session_id,
                'payment_status': payment.payment_status,
                'amount': str(payment.amount),
                'currency': 'INR',
            },
            status=response_status,
        )
class StudentPaymentHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # Student ke email ya uske enrollments se linked payment orders fetch karein
        linked_order_ids = StudentEnrollment.objects.filter(
            Q(email__iexact=user.email)
        ).exclude(payment_order_id__isnull=True).values_list('payment_order_id', flat=True)

        orders = (
            PaymentOrder.objects.select_related('course')
            .filter(Q(email__iexact=user.email) | Q(id__in=linked_order_ids))
            .distinct()
            .order_by('-created_at')
        )

        serializer = StudentPaymentHistorySerializer(orders, many=True)
        return Response(
            {
                'count': orders.count(),
                'payments': serializer.data,
            },
            status=status.HTTP_200_OK,
        )
