from django.db import models
from django_ckeditor_5.fields import CKEditor5Field
from django.template.defaultfilters import escape
from django.utils.text import slugify
from shortuuid.django_fields import ShortUUIDField
from django.utils.html import mark_safe
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.translation import gettext_lazy as _


from userauths.models import User

import shortuuid
from taggit.managers import TaggableManager


ICON_TPYE = (
    ('Bootstap Icons', 'Bootstap Icons'),
    ('Fontawesome Icons', 'Fontawesome Icons'),
)

ROOM_TYPES = (
    ('King', 'King'),
    ('Luxury', 'Luxury'),
    ('Normal', 'Normal'),
    ('Economic', 'Economic'),
)


SERVICES_TYPES = (
    ('Food', 'Food'),
    ('Cleaning', 'Cleaning'),
    ('Technical', 'Technical'),
)

HOTEL_STATUS = (
    ("Draft", "Nháp"),
    ("Disabled", "Tạm tắt"),
    ("Rejected", "Từ chối"),
    ("In Review", "Đang duyệt"),
    ("Live", "Đang hoạt động"),
)

GENDER = (
    ("Male", "Male"),
    ("Female", "Female"),
)


DISCOUNT_TYPE = (
    ("Percentage", "Tỉ lệ %"),
    ("Flat Rate", "Giảm $"),
)

PAYMENT_STATUS = (
    ("paid", "Đã thanh toán"),
    ("pending", "Đang chờ"),
    ("processing", "Đang xử lý"),
    ("cancelled", "Đã hủy"),
    ("initiated", 'Đã khởi tạo'),
    ("failed", 'Thất bại'),
    ("refunding", 'Đang hoàn tiền'),
    ("refunded", 'Đã hoàn tiền'),
    ("unpaid", 'Chưa thanh toán'),
    ("expired", 'Đã hết hạn'),
)



NOTIFICATION_TYPE = (
    ("Booking Confirmed", "Xác nhận đặt phòng"),
    ("Booking Cancelled", "Hủy đặt phòng"),
)


RATING = (
    ( 1,  "★☆☆☆☆"),
    ( 2,  "★★☆☆☆"),
    ( 3,  "★★★☆☆"),
    ( 4,  "★★★★☆"),
    ( 5,  "★★★★★"),
)

class Hotel(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Người sở hữu")
    name = models.CharField("Tên khách sạn", max_length=100)
    description = CKEditor5Field("Mô tả", config_name='extends', null=True, blank=True)
    image = models.FileField("Ảnh đại diện", upload_to="hotel_gallery")
    address = models.CharField("Địa chỉ", max_length=200)
    mobile = models.CharField("SĐT", max_length=20)
    email = models.CharField("Email", max_length=50)
    status = models.CharField("Trạng thái", choices=HOTEL_STATUS, max_length=10, default="Live",null=True, blank=True)

    tags = TaggableManager(blank=True, verbose_name="Thẻ")
    views = models.PositiveIntegerField("Lượt xem", default=0)
    featured = models.BooleanField("Nổi bật", default=False)
    hid = ShortUUIDField("Mã KS", unique=True, length=10, max_length=20,alphabet="abcdefghijklmnopqrstuvxyz")
    slug = models.SlugField("Slug", null=True, blank=True)
    date = models.DateTimeField("Ngày tạo", auto_now_add=True)

    class Meta:
        verbose_name = "Khách sạn"
        verbose_name_plural = "Khách sạn"
        ordering = ["id"]


    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if self.slug == "" or self.slug == None:
            uuid_key = shortuuid.uuid()
            uniqueid = uuid_key[:4]
            self.slug = slugify(self.title) + "-" + str(uniqueid.lower())
            
        super(Hotel, self).save(*args, **kwargs) 

    def thumbnail(self):
        if self.image:
            return mark_safe('<img src="%s" width="50" height="50" style="object-fit:cover; border-radius: 6px;" />' % (self.image.url))
        return mark_safe('<span style="color: #999;">No image</span>')

    def hotel_gallery(self):
        return HotelGallery.objects.filter(hotel=self)
    
    def hotel_features(self):
        return HotelFeatures.objects.filter(hotel=self)

    def hotel_faqs(self):
        return HotelFAQs.objects.filter(hotel=self)

    def hotel_room_types(self):
        return RoomType.objects.filter(hotel=self)
    
    def average_rating(self):
        average_rating = Review.objects.filter(
            hotel=self,
            active=True
        ).aggregate(avg_rating=models.Avg("rating"))['avg_rating']
        
        return float(average_rating) if average_rating is not None else 5.0
    
    def rating_count(self):
        rating_count = Review.objects.filter(hotel=self, active=True).count()
        return rating_count
    
class HotelGallery(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, verbose_name="Khách sạn")
    image = models.FileField("Ảnh", upload_to="hotel_gallery")
    hgid = ShortUUIDField("Mã ảnh", unique=True, length=10, max_length=20, alphabet="abcdefghijklmnopqrstuvxyz")

    class Meta:
        verbose_name = "Ảnh khách sạn"
        verbose_name_plural = "Thư viện ảnh khách sạn"
        ordering = ["-id"]

    def __str__(self):
        return str(self.hotel)
    
class HotelFeatures(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, verbose_name="Khách sạn")
    icon_type = models.CharField("Loại icon", max_length=100, null=True, blank=True, choices=ICON_TPYE)
    icon = models.CharField("Icon", max_length=100, null=True, blank=True)
    name = models.CharField("Tên tiện ích", max_length=100)
    hfid = ShortUUIDField("Mã tiện ích", unique=True, length=10, max_length=20, alphabet="abcdefghijklmnopqrstuvxyz")

    class Meta:
        verbose_name = "Tiện ích"
        verbose_name_plural = "Tiện ích khách sạn"

    def __str__(self):
        return str(self.hotel)
    
class HotelFAQs(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, verbose_name="Khách sạn")
    question = models.CharField("Câu hỏi", max_length=1000)
    answer = models.TextField("Trả lời", null=True, blank=True)
    date = models.DateTimeField("Ngày tạo", auto_now_add=True)
    hfid = ShortUUIDField("Mã FAQ", unique=True, length=10, max_length=20,alphabet="abcdefghijklmnopqrstuvxyz")

    class Meta:
        verbose_name = "Câu hỏi thường gặp"
        verbose_name_plural = "FAQ khách sạn"
        ordering = ["-id"]

    def __str__(self):
        return str(self.hotel)

class RoomType(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, verbose_name="Khách sạn")
    type = models.CharField("Loại phòng", max_length=10, choices=ROOM_TYPES)
    price = models.DecimalField("Giá/đêm (VNĐ)", max_digits=12, decimal_places=0, default=0)
    number_of_beds = models.PositiveIntegerField("Số giường", default=0)
    room_capacity = models.PositiveIntegerField("Sức chứa", default=0)
    rtid = ShortUUIDField("Mã loại phòng", unique=True, length=10, max_length=20, alphabet="abcdefghijklmnopqrstuvxyz")
    slug = models.SlugField("Slug", null=True, blank=True)
    date = models.DateTimeField("Ngày tạo", auto_now_add=True)

    def price_vnd(self):
        return f"{self.price:,.0f}".replace(",", ".") 
    
    class Meta:
        verbose_name = "Loại phòng"
        verbose_name_plural = "Loại phòng"
        ordering = ["-id"]

    def __str__(self):
        return f"{self.type} - {self.hotel.name} - {self.price_vnd()}"


    def save(self, *args, **kwargs):
        if not self.slug:
            uuid_key = shortuuid.uuid()
            uniqueid = uuid_key[:4]
            self.slug = slugify(self.type) + "-" + str(uniqueid.lower())
        super().save(*args, **kwargs)

class Room(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, verbose_name="Khách sạn")
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE, verbose_name="Loại phòng")
    room_number = models.CharField("Số phòng", max_length=10)
    is_available = models.BooleanField("Còn trống", default=True)
    rid = ShortUUIDField("Mã phòng", unique=True, length=10, max_length=20,
                         alphabet="abcdefghijklmnopqrstuvxyz")
    date = models.DateTimeField("Ngày tạo", auto_now_add=True)

    class Meta:
        verbose_name = "Phòng"
        verbose_name_plural = "Phòng"
        ordering = ["-id"]

    def __str__(self):
        return f"{self.hotel.name} - {self.room_type.type} - Phòng {self.room_number}"

    def price(self):
        return self.room_type.price_vnd()

    def number_of_beds(self):
        return self.room_type.number_of_beds


class Booking(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Người đặt")
    payment_status = models.CharField("Trạng thái thanh toán",
                                      max_length=100, choices=PAYMENT_STATUS, default="initiated")
    full_name = models.CharField("Họ tên", max_length=1000, null=True, blank=True)
    email = models.EmailField("Email", null=True, blank=True)
    phone = models.CharField("SĐT", max_length=1000, null=True, blank=True)
    hotel = models.ForeignKey(Hotel, on_delete=models.SET_NULL, null=True, verbose_name="Khách sạn")
    room_type = models.ForeignKey(RoomType, on_delete=models.SET_NULL, null=True, verbose_name="Loại phòng")
    room = models.ManyToManyField(Room, verbose_name="Phòng")
    before_discount = models.DecimalField("Trước giảm", max_digits=12, decimal_places=0, default=0)
    total = models.DecimalField("Tổng tiền", max_digits=12, decimal_places=0, default=0)
    saved = models.DecimalField("Tiết kiệm", max_digits=12, decimal_places=0, default=0)
    check_in_date = models.DateField("Ngày nhận phòng")
    check_out_date = models.DateField("Ngày trả phòng")
    total_days = models.PositiveIntegerField("Tổng số đêm", default=0)
    num_adults = models.PositiveIntegerField("Số người lớn", default=1)
    num_children = models.PositiveIntegerField("Số trẻ em", default=0)
    checked_in = models.BooleanField("Đã check-in", default=False)
    checked_out = models.BooleanField("Đã check-out", default=False)
    is_active = models.BooleanField("Hiệu lực", default=True)
    checked_in_tracker = models.BooleanField("Theo dõi check-in", default=False,
                                             help_text="KHÔNG TỰ TÍCH")
    checked_out_tracker = models.BooleanField("Theo dõi check-out", default=False,
                                              help_text="KHÔNG TỰ TÍCH")
    date = models.DateTimeField("Ngày tạo", auto_now_add=True, null=True, blank=True)
    coupons = models.ManyToManyField("hotel.Coupon", blank=True, verbose_name="Mã giảm giá")
    stripe_payment_intent = models.CharField("Stripe intent", max_length=200, null=True, blank=True)
    success_id = ShortUUIDField("Mã thành công", length=300, max_length=505,
                                alphabet="abcdefghijklmnopqrstuvxyz1234567890")
    booking_id = ShortUUIDField("Mã đơn", unique=True, length=10, max_length=20,
                                alphabet="abcdefghijklmnopqrstuvxyz")

    def total_vnd(self):
        return f"{self.total:,.0f}".replace(",", ".")

    def before_discount_vnd(self):
        return f"{self.before_discount:,.0f}".replace(",", ".")

    def saved_vnd(self):
        return f"{self.saved:,.0f}".replace(",", ".")


    class Meta:
        verbose_name = "Đơn đặt phòng"
        verbose_name_plural = "Đơn đặt phòng"
        ordering = ["-id"]

    def __str__(self):
        return f"{self.booking_id}"

    def rooms(self):
        return self.room.all().count()
    
    # ZK Payment Commitment field
    payment_commitment = models.CharField("ZK Payment Commitment", max_length=255, null=True, blank=True,
                                          help_text="Commitment hash để ẩn giá tiền trong ZK proof")

class PaymentCommitment(models.Model):
    """
    Model để lưu trữ payment commitment cho ZK-SNARK payment verification
    Commitment = Hash(booking_total, salt) - ẩn giá tiền thực tế
    """
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name='zk_commitment',
                                   verbose_name="Đơn đặt phòng")
    commitment = models.CharField("Commitment Hash", max_length=255,
                                 help_text="Hash của (booking_total, salt) - ẩn giá tiền")
    salt = models.CharField("Salt", max_length=255, null=True, blank=True,
                           help_text="Salt value (booking_id) để tính commitment")
    created_at = models.DateTimeField("Ngày tạo", auto_now_add=True)
    updated_at = models.DateTimeField("Ngày cập nhật", auto_now=True)
    
    class Meta:
        verbose_name = "Payment Commitment"
        verbose_name_plural = "Payment Commitments"
    
    def __str__(self):
        return f"Commitment for {self.booking.booking_id}: {self.commitment[:20]}..."

class ActivityLog(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, verbose_name="Đơn đặt phòng")
    guest_out = models.DateTimeField("Giờ ra")
    guest_in = models.DateTimeField("Giờ vào")
    description = models.TextField("Ghi chú", null=True, blank=True)
    date = models.DateTimeField("Ngày tạo", auto_now_add=True, null=True, blank=True)

    class Meta:
        verbose_name = "Nhật ký hoạt động"
        verbose_name_plural = "Nhật ký hoạt động"
        ordering = ["-id"]

    def __str__(self):
        return str(self.booking)

class StaffOnDuty(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, verbose_name="Đơn đặt phòng")
    staff_id = models.CharField("Mã nhân viên", null=True, blank=True, max_length=100)
    date = models.DateTimeField("Ngày tạo", auto_now_add=True, null=True, blank=True)

    class Meta:
        verbose_name = "Nhân viên trực ca"
        verbose_name_plural = "Nhân viên trực ca"
        ordering = ["-id"]

    def __str__(self):
        return str(self.staff_id)

class Coupon(models.Model):
    code = models.CharField("Mã giảm giá", max_length=1000)
    type = models.CharField("Loại giảm", max_length=100, choices=DISCOUNT_TYPE, default="Percentage")
    discount = models.IntegerField("Giảm", default=1,
                                   validators=[MinValueValidator(0), MaxValueValidator(100)])
    redemption = models.IntegerField("Số lần dùng", default=0)
    date = models.DateTimeField("Ngày tạo", auto_now_add=True)
    active = models.BooleanField("Kích hoạt", default=True)
    make_public = models.BooleanField("Công khai", default=False)
    valid_from = models.DateField("Hiệu lực từ")
    valid_to = models.DateField("Hiệu lực đến")
    cid = ShortUUIDField("Mã coupon", length=10, max_length=25,
                         alphabet="abcdefghijklmnopqrstuvxyz")

    class Meta:
        verbose_name = "Mã giảm giá"
        verbose_name_plural = "Mã giảm giá"
        ordering = ['-id']

    def __str__(self):
        return self.code

class CouponUsers(models.Model):
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, verbose_name="Coupon")
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, verbose_name="Đơn đặt phòng")
    full_name = models.CharField("Họ tên", max_length=1000)
    email = models.CharField("Email", max_length=1000)
    mobile = models.CharField("SĐT", max_length=1000)

    class Meta:
        verbose_name = "Lịch sử dùng mã"
        verbose_name_plural = "Lịch sử dùng mã"
        ordering = ['-id']

    def __str__(self):
        return str(self.coupon.code)

class RoomServices(models.Model):
    booking = models.ForeignKey(Booking, null=True, on_delete=models.CASCADE, verbose_name="Đơn đặt phòng")
    room = models.ForeignKey(Room, on_delete=models.CASCADE, verbose_name="Phòng")
    date = models.DateField("Ngày", auto_now_add=True)
    service_type = models.CharField("Loại dịch vụ", max_length=20, choices=SERVICES_TYPES)
    price = models.DecimalField("Giá", decimal_places=2, max_digits=12, default=0)

    class Meta:
        verbose_name = "Dịch vụ phòng"
        verbose_name_plural = "Dịch vụ phòng"
        ordering = ['-id']

    def __str__(self):
        return f"{self.booking} - {self.room} - {self.service_type}"

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, blank=True, null=True,
                             related_name="user", verbose_name="Người nhận")
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, null=True, blank=True,
                                verbose_name="Đơn đặt phòng")
    type = models.CharField("Loại", max_length=100, default="Booking Confirmed",
                            choices=NOTIFICATION_TYPE)
    seen = models.BooleanField("Đã xem", default=False)
    nid = ShortUUIDField("Mã thông báo", unique=True, length=10, max_length=20,
                         alphabet="abcdefghijklmnopqrstuvxyz")
    date = models.DateField("Ngày", auto_now_add=True)

    class Meta:
        verbose_name = "Thông báo"
        verbose_name_plural = "Thông báo"
        ordering = ['-date']

    def __str__(self):
        return str(self.user.username)

class Bookmark(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, blank=True, null=True, verbose_name="Người dùng")
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Khách sạn")
    bid = ShortUUIDField("Mã đánh dấu", unique=True, length=10, max_length=20,
                         alphabet="abcdefghijklmnopqrstuvxyz")
    date = models.DateField("Ngày", auto_now_add=True)

    class Meta:
        verbose_name = "Đánh dấu"
        verbose_name_plural = "Đánh dấu"
        ordering = ['-date']

    def __str__(self):
        return str(self.user.username)

class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, blank=True, null=True, verbose_name="Người dùng")
    hotel = models.ForeignKey(Hotel, on_delete=models.SET_NULL, blank=True, null=True,
                              related_name="reviews", verbose_name="Khách sạn")
    review = models.TextField("Đánh giá", null=True, blank=True)
    reply = models.CharField("Phản hồi", null=True, blank=True, max_length=1000)
    rating = models.IntegerField("Sao", choices=RATING, default=None)
    active = models.BooleanField("Hiển thị", default=False)
    helpful = models.ManyToManyField(User, blank=True, related_name="helpful", verbose_name="Hữu ích")
    date = models.DateTimeField("Ngày", auto_now_add=True)

    class Meta:
        verbose_name = "Đánh giá"
        verbose_name_plural = "Đánh giá & Xếp hạng"
        ordering = ["-date"]

    def __str__(self):
        return f"{self.user.username} - {self.rating}"
    

class PaymentConfig(models.Model):
    vietqr_bank_id     = models.CharField(_("BANK ID"), max_length=64, default="mb",
                                          help_text=_('vd: "vietinbank", "vcb", "acb", ...'))
    vietqr_bin         = models.CharField(_("MÃ BIN"), max_length=16, default="970422",
                                          help_text=_("BIN 6 số"))
    vietqr_account_no   = models.CharField(_("Tài khoản"), max_length=64, default="113366668888")
    vietqr_account_name = models.CharField(_("Tên chủ tài khoản"), max_length=255, default="NUYEN VAN VINH")
    updated_at          = models.DateTimeField(auto_now=True)

    paypal_client_id = models.CharField(max_length=255, blank=True, default="")
    paypal_secret    = models.CharField(max_length=255, blank=True, default="")
    paypal_env       = models.CharField(
        max_length=20,
        choices=(("sandbox", "Sandbox"), ("live", "Live")),
        default="sandbox",
    )
    class Meta:
        verbose_name = "Thông tin thanh toán"
        verbose_name_plural = "Thông tin thanh toán"

    paypal_currency  = models.CharField(max_length=3, default="USD")

    paypal_vnd_rate  = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=25000,
        help_text="Số VNĐ cho 1 USD (dùng để quy đổi khi tạo đơn PayPal)."
    )

    @staticmethod
    def load():
        obj, _ = PaymentConfig.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Payment Configuration"