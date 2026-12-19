from django.urls import path

from apps.payments import views

app_name = "payments"

urlpatterns = [
    path("", views.PaymentListView.as_view(), name="list"),
    path("bookings/<int:booking_pk>/new/", views.record_payment, name="create"),
    path("<int:pk>/", views.PaymentDetailView.as_view(), name="detail"),
    path("invoices/<int:booking_pk>/", views.invoice_pdf, name="invoice"),
]
