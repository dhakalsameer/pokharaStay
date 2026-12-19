from django.contrib import admin

from .models import Invoice, Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("booking", "amount", "method", "status", "paid_at", "recorded_by")
    list_filter = ("status", "method")
    search_fields = ("booking__reference", "transaction_id")
    readonly_fields = ("created_at",)


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_number", "booking", "subtotal", "discount", "tax", "total", "issued_at")
    search_fields = ("invoice_number", "booking__reference")
    readonly_fields = ("invoice_number", "issued_at")
