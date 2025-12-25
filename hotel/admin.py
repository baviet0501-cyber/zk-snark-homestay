from django.contrib import admin
from hotel.models import Hotel, Room, Booking, RoomServices, HotelGallery, HotelFeatures, HotelFAQs, RoomType, ActivityLog, StaffOnDuty, Coupon, CouponUsers, Notification, Bookmark, Review, PaymentConfig, PaymentCommitment
from import_export.admin import ImportExportModelAdmin
from django.shortcuts import redirect
from django.urls import reverse

from django import forms
class PaymentConfigForm(forms.ModelForm):
    class Meta:
        model = PaymentConfig
        fields = "__all__"
    def clean_paypal_vnd_rate(self):
        v = self.cleaned_data["paypal_vnd_rate"]
        if v is None or v <= 0:
            raise forms.ValidationError("Tỉ giá phải lớn hơn 0.")
        return v
    
class HotelGallery_Tab(admin.TabularInline):
    model = HotelGallery

class HotelFeatures_Tab(admin.TabularInline):
    model = HotelFeatures

class HotelFAQs_Tab(admin.TabularInline):
    model = HotelFAQs

class Room_Tab(admin.TabularInline):
    model = Room

class RoomType_Tab(admin.TabularInline):
    model = RoomType

class ActivityLog_Tab(admin.TabularInline):
    model = ActivityLog

class StaffOnDuty_Tab(admin.TabularInline):
    model = StaffOnDuty

class CouponUsers_Tab(admin.TabularInline):
    model = CouponUsers

class HotelAdmin(ImportExportModelAdmin):
    inlines = [HotelGallery_Tab, HotelFeatures_Tab, RoomType_Tab ,Room_Tab, HotelFAQs_Tab]
    search_fields = ['user__username', 'name']
    list_filter = ['featured', 'status']
    list_editable = ['status']
    list_display = ['thumbnail' ,'user',  'name', 'status', 'featured' ,'views']
    list_per_page = 100
    prepopulated_fields = {"slug": ("name", )}


class RoomAdmin(ImportExportModelAdmin):
    list_display = ['hotel' ,'room_number',  'room_type', 'price', 'number_of_beds' ,'is_available']
    list_per_page = 100


class BookingAdmin(ImportExportModelAdmin):
    inlines = [ActivityLog_Tab, StaffOnDuty_Tab]
    list_filter = ['payment_status','hotel', 'room_type', 'check_in_date', 'check_out_date', 'is_active' , 'checked_in' ,'checked_out']
    list_display = ['booking_id', 'payment_status', 'hotel', 'room_type', 'rooms', 'total', 'total_days', 'num_adults', 'num_children', 'check_in_date', 'check_out_date', 'is_active' , 'checked_in' ,'checked_out']
    search_fields = ['booking_id', 'user__username', 'user__email']
    list_per_page = 100


class RoomServicesAdmin(ImportExportModelAdmin):
    list_display = ['booking' ,'room', 'date', 'price', 'service_type']
    list_per_page = 100

class CouponAdmin(ImportExportModelAdmin):
    inlines = [CouponUsers_Tab]
    list_editable = ['valid_from', 'valid_to', 'active', 'type']
    list_display = ['code', 'discount', 'type', 'redemption', 'valid_from', 'valid_to' , 'active', 'date']
        
class NotificationAdmin(ImportExportModelAdmin):
    list_editable = ['seen', 'type']
    list_display = ['user', 'booking', 'type', 'seen', 'date']

class BookmarkAdmin(ImportExportModelAdmin):
    list_display = ['user', 'hotel']

class ReviewAdmin(admin.ModelAdmin):
    list_editable = ['active']
    list_display = ['user', 'hotel', 'review', 'reply' ,'rating', 'active']


class PaymentConfigAdmin(admin.ModelAdmin):
    fieldsets = (
        ("Banking", {
            "fields": ("vietqr_bank_id", "vietqr_bin", "vietqr_account_no", "vietqr_account_name"),
            'description': "Điền thông tin ngân hàng ."
        }),
        ("PayPal", {
            "fields": ("paypal_client_id", "paypal_secret", "paypal_env", "paypal_currency", "paypal_vnd_rate"),
            "description": "PayPal không hỗ trợ VND. Điền tỉ giá VNĐ/USD để hệ thống quy đổi sang USD khi tạo order."
        }),
    )

    # 1) Chặn thêm/xoá
    def has_add_permission(self, request):
        return PaymentConfig.objects.count() == 0

    def has_delete_permission(self, request, obj=None):
        return False

    # 2) Click menu sẽ mở thẳng trang change của bản ghi pk=1
    def changelist_view(self, request, extra_context=None):
        obj, _ = PaymentConfig.objects.get_or_create(pk=1)
        url = reverse(f"admin:{self.model._meta.app_label}_{self.model._meta.model_name}_change",
                      args=[obj.pk])
        return redirect(url)
    

class PaymentCommitmentAdmin(admin.ModelAdmin):
    list_display = ['booking', 'commitment', 'salt', 'created_at']
    search_fields = ['booking__booking_id', 'commitment']
    list_filter = ['created_at']
    readonly_fields = ['created_at', 'updated_at']

admin.site.register(Hotel, HotelAdmin)
admin.site.register(Room, RoomAdmin)
admin.site.register(Booking, BookingAdmin)
admin.site.register(RoomServices, RoomServicesAdmin)
admin.site.register(Coupon, CouponAdmin)
admin.site.register(Notification, NotificationAdmin)
admin.site.register(Bookmark, BookmarkAdmin)
admin.site.register(Review, ReviewAdmin)
admin.site.register(PaymentConfig, PaymentConfigAdmin)
admin.site.register(PaymentCommitment, PaymentCommitmentAdmin)
