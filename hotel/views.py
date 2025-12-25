from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.conf import settings
from django.urls import reverse
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST
from django.core.mail import EmailMultiAlternatives


from urllib.parse import quote as urlquote 
from decimal import Decimal,ROUND_HALF_UP
from datetime import datetime
import json
import requests
import stripe
from pathlib import Path

from .models import Booking, PaymentConfig
from hotel.models import (
    Coupon, CouponUsers, Hotel, Room, RoomServices, HotelGallery,
    HotelFeatures, RoomType, Notification, Bookmark, Review
)

# Import verify_zk_proof from userauths for ZK payment verification
from userauths.views import verify_zk_proof

# Path to payment verification key
BASE_DIR = Path(__file__).resolve().parent.parent
PAYMENT_VKEY_PATH = BASE_DIR / 'zk_circuits' / 'payment_verification_key.json'


def index(request):
    hotel = Hotel.objects.filter(status="Live")
    context = {
        "hotel":hotel
    }
    return render(request, "hotel/index.html", context)


def hotel_detail(request, slug):
    hotel = Hotel.objects.get(status="Live", slug=slug)
    try:
        reviews = Review.objects.filter(user=request.user, hotel=hotel)
    except:
        reviews = None
    all_reviews = Review.objects.filter(hotel=hotel, active=True)
    
    if request.user.is_authenticated:
        bookmark = Bookmark.objects.filter(user=request.user, hotel=hotel)
    else:
        bookmark = None
    context = {
        "hotel":hotel,
        "bookmark":bookmark,
        "reviews":reviews,
        "all_reviews":all_reviews,
    }
    return render(request, "hotel/hotel_detail.html", context)


def room_type_detail(request, slug, rt_slug):
    hotel = Hotel.objects.get(status="Live", slug=slug)
    room_type = RoomType.objects.get(hotel=hotel, slug=rt_slug)
    rooms = Room.objects.filter(room_type=room_type, is_available=True)

    id = request.GET.get("hotel-id")
    checkin = request.GET.get("checkin")
    checkout = request.GET.get("checkout")
    adult = request.GET.get("adult")
    children = request.GET.get("children")
    room_type_ = request.GET.get("room-type")


    if not all([checkin, checkout]):
        messages.warning(request, "Vui lòng nhập thông tin đặt phòng của bạn để kiểm tra tình trạng phòng trống.")
        return redirect("booking:booking_data", hotel.slug)

    context = {
        "hotel":hotel,
        "room_type":room_type,
        "rooms":rooms,
        "id":id,
        "checkin":checkin,
        "checkout":checkout,
        "adult":adult,
        "children":children,
        "room_type_":room_type_,
    }
    return render(request, "hotel/room_type_detail.html", context)
    
def _days(ci, co):
    try:
        d1 = datetime.strptime(ci, "%Y-%m-%d").date()
        d2 = datetime.strptime(co, "%Y-%m-%d").date()
        return max((d2 - d1).days, 1)
    except Exception:
        return 1
    
def _remove_pending_item_from_cart(request):
    sel = request.session.get("selection_data_obj", {}) or {}
    pending_id = str(request.session.get("pending_checkout_item_id") or "")

    if pending_id and pending_id in sel:
        sel.pop(pending_id, None)

    if sel:
        request.session["selection_data_obj"] = sel
    else:
        request.session.pop("selection_data_obj", None)

    request.session.pop("pending_checkout_item_id", None)
    request.session.modified = True

def _paypal_base_url(conf):
    return "https://api-m.paypal.com" if conf.paypal_env == "live" else "https://api-m.sandbox.paypal.com"



def selected_rooms(request):
    sel = request.session.get('selection_data_obj', {}) or {}
    if not sel:
        messages.warning(request, "Bạn chưa có lựa chọn phòng nào! Vui lòng chọn phòng để tiếp tục.")
        return redirect("/")

    first_id, first_item = next(iter(sel.items()), (None, None))

    checkin   = (first_item or {}).get("checkin")  or ""
    checkout  = (first_item or {}).get("checkout") or ""
    adult     = int((first_item or {}).get("adult") or 1)
    children  = int((first_item or {}).get("children") or 0)
    total_days_first = _days(checkin, checkout)

    grand_total = Decimal("0")
    hotel = None

    for key, item in sel.items():
        try:
            room_type_id = int(item.get("room_type"))
            hotel_id     = int(item.get("hotel_id"))
        except (TypeError, ValueError):
            continue

        days = _days(item.get("checkin"), item.get("checkout"))
        try:
            rt = RoomType.objects.get(id=room_type_id)
        except RoomType.DoesNotExist:
            continue

        grand_total += Decimal(str(rt.price)) * days

        if hotel is None:
            try:
                hotel = Hotel.objects.get(id=hotel_id)
            except Hotel.DoesNotExist:
                hotel = None

    context = {
        "data": sel,
        "first_id": first_id,
        "first_item": first_item,
        "total_selected_items": len(sel),

        "total": f"{grand_total:,.0f}".replace(",", "."),

        "total_days": total_days_first,
        "adult": adult,
        "children": children,
        "checkin": checkin,
        "checkout": checkout,

        "hotel": hotel,
    }
    print("Selected Rooms Context:", context["data"])
    return render(request, "hotel/selected_rooms.html", context)
    
def checkout_item(request):
    sel = request.session.get("selection_data_obj", {}) or {}
    item_id = request.POST.get("selected_item_id")

    if not item_id or str(item_id) not in sel:
        messages.error(request, "Không tìm thấy phòng đã chọn để thanh toán.")
        return redirect("hotel:selected_rooms")

    item = sel[str(item_id)]

    try:
        hotel_id     = int(item.get("hotel_id"))
        room_type_id = int(item.get("room_type"))
        room_id      = int(item.get("room_id"))
    except (TypeError, ValueError):
        messages.error(request, "Dữ liệu phòng không hợp lệ.")
        return redirect("hotel:selected_rooms")

    checkin   = item.get("checkin") or ""
    checkout  = item.get("checkout") or ""
    adults    = int(item.get("adult") or 1)
    children  = int(item.get("children") or 0)
    days      = _days(checkin, checkout)

    hotel     = get_object_or_404(Hotel, id=hotel_id)
    room_type = get_object_or_404(RoomType, id=room_type_id)
    room      = get_object_or_404(Room, id=room_id)

    price_per_night = Decimal(str(room_type.price))
    total = price_per_night * days

    full_name = request.POST.get("full_name", "") or getattr(getattr(request.user, "profile", None), "full_name", "")
    email     = request.POST.get("email", "") or getattr(request.user, "email", "")
    phone     = request.POST.get("phone", "") or getattr(request.user, "phone", "")

    booking = Booking.objects.create(
        hotel=hotel,
        room_type=room_type,
        check_in_date=checkin,
        check_out_date=checkout,
        total_days=days,
        num_adults=adults,
        num_children=children,
        full_name=full_name,
        email=email,
        phone=phone,

    )
    if request.user.is_authenticated:
        booking.user = request.user
        booking.save()

    booking.room.add(room)
    booking.total = (booking.total or 0) + float(total)
    booking.before_discount = (booking.before_discount or 0) + float(total)
    booking.save()

    # Lưu id item đang thanh toán -> để payment_success có thể xóa đúng item trong giỏ
    request.session["pending_checkout_item_id"] = str(item_id)
    request.session.modified = True

    return redirect("hotel:checkout", booking.booking_id)


from decimal import Decimal, ROUND_HALF_UP

def checkout(request, booking_id):
    booking = Booking.objects.get(booking_id=booking_id)

    # Nếu đã thanh toán thì không cho vào màn checkout nữa
    if booking.payment_status == "paid":
        messages.success(request, "Đơn hàng này đã được thanh toán!")
        return redirect("/")

    now = timezone.now()

    # Áp dụng coupon
    if request.method == "POST":
        code = (request.POST.get('code') or '').strip()
        if not code:
            messages.error(request, "Vui lòng nhập mã giảm giá.")
            return redirect("hotel:checkout", booking.booking_id)

        try:
            coupon = Coupon.objects.get(
                code__iexact=code,
                valid_from__lte=now,
                valid_to__gte=now,
                active=True,
            )

            if coupon in booking.coupons.all():
                messages.warning(request, "Coupon đã được áp dụng trước đó.")
                return redirect("hotel:checkout", booking.booking_id)

            # Tính giảm giá
            if coupon.type == "Percentage":
                discount = Decimal(str(booking.total)) * Decimal(coupon.discount) / Decimal(100)
            else:
                discount = Decimal(str(coupon.discount))

            # Không cho tổng âm
            new_total = Decimal(str(booking.total)) - discount
            if new_total < 0:
                new_total = Decimal("0")

            # Lưu
            CouponUsers.objects.create(
                booking=booking,
                coupon=coupon,
                full_name=booking.full_name,
                email=booking.email,
                mobile=booking.phone,
            )
            booking.coupons.add(coupon)
            booking.saved = Decimal(str(booking.saved or 0)) + discount
            booking.total = new_total
            booking.save()

            messages.success(request, "Mã giảm giá đã được áp dụng.")
            return redirect("hotel:checkout", booking.booking_id)

        except Coupon.DoesNotExist:
            messages.error(request, "Mã giảm giá không tồn tại hoặc đã hết hiệu lực.")
            return redirect("hotel:checkout", booking.booking_id)

    # ---- Context hiển thị ----
    conf = PaymentConfig.load()

    # Ước tính USD cho PayPal (lấy tỉ giá từ admin)
    rate = Decimal(str(conf.paypal_vnd_rate or 25000))
    estimate_usd = (Decimal(str(booking.total or 0)) / rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    context = {
        "booking": booking,
        "stripe_publishable_key": getattr(settings, "STRIPE_PUBLIC_KEY", ""),
        "flutter_publick_key": getattr(settings, "FLUTTERWAVE_PUBLIC", ""),
        "website_address": getattr(settings, "WEBSITE_ADDRESS", ""),
        "paypal_client_id": conf.paypal_client_id or "",
        "paypal_currency": (conf.paypal_currency or "USD").upper(),
        "paypal_estimate_usd": estimate_usd,
    }

    print("booking rooms ", getattr(booking.hotel, "hotel_room_types", None))
    return render(request, "hotel/checkout.html", context)



@csrf_exempt
def create_checkout_session(request, booking_id):
    request_data = json.loads(request.body)
    booking = get_object_or_404(Booking, booking_id=booking_id)

    stripe.api_key = settings.STRIPE_PRIVATE_KEY
    checkout_session = stripe.checkout.Session.create(
        customer_email = booking.email,
        payment_method_types=['card'],
        line_items=[
            {
                'price_data': {
                    'currency': 'usd',
                    'product_data': {
                    'name': booking.full_name,
                    },
                    'unit_amount': int(booking.total * 100),
                },
                'quantity': 1,
            }
        ],
        mode='payment',
        success_url=request.build_absolute_uri(reverse('hotel:success', args=[booking.booking_id])) + "?session_id={CHECKOUT_SESSION_ID}&success_id="+booking.success_id+'&booking_total='+str(booking.total),
        cancel_url=request.build_absolute_uri(reverse('hotel:failed', args=[booking.booking_id]))+ "?session_id={CHECKOUT_SESSION_ID}",
    )

    booking.payment_status = "processing"
    booking.stripe_payment_intent = checkout_session['id']
    booking.save()

    print("checkout_session ==============", checkout_session)
    return JsonResponse({'sessionId': checkout_session.id})


def payment_success(request, booking_id):
    success_id = request.GET.get('success_id')
    booking_total = request.GET.get('booking_total')

    if success_id and booking_total: 
        success_id = success_id.rstrip('/')
        booking_total = booking_total.rstrip('/')
        
        booking = Booking.objects.get(booking_id=booking_id, success_id=success_id)
        
        # Payment Verification
        if booking.total == Decimal(booking_total):
            if booking.payment_status == "processing": #processing #paid
                booking.payment_status = "paid"
                booking.save()

                noti = Notification.objects.create(booking=booking,type="Booking Confirmed",)
                if request.user.is_authenticated:
                    noti.user = request.user
                    noti.save()
                else:
                    noti = None
                    noti.save()

                # Delete the Room Sessions
                if 'selection_data_obj' in request.session:
                    del request.session['selection_data_obj']
                
                # Send Email To Customer
                merge_data = {
                    'booking': booking, 
                    'booking_rooms': booking.room.all(), 
                    'full_name': booking.full_name, 
                    'subject': f"Booking Completed - Invoice & Summary - ID: #{booking.booking_id}", 
                }
                subject = f"Booking Completed - Invoice & Summary - ID: #{booking.booking_id}"
                text_body = render_to_string("email/booking_completed.txt", merge_data)
                html_body = render_to_string("email/booking_completed.html", merge_data)
                
                msg = EmailMultiAlternatives(
                    subject=subject, 
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[booking.email], 
                    body=text_body
                )
                msg.attach_alternative(html_body, "text/html")
                msg.send()
                    
            elif booking.payment_status == "paid":
                messages.success(request, f'Đặt chỗ của bạn đã hoàn tất.')
                return redirect("/")
            else:
                messages.success(request, 'Opps... Lỗi máy chủ nội bộ; vui lòng thử lại sau')
                return redirect("/")
                
        else:
            messages.error(request, "Error: Payment Manipulation Detected, This payment have been cancelled")
            booking.payment_status = "failed"
            booking.save()
            return redirect("/")
    else:
        messages.error(request, "Error: Payment Manipulation Detected, This payment have been cancelled")
        booking = Booking.objects.get(booking_id=booking_id, success_id=success_id)
        booking.payment_status = "failed"
        booking.save()
        return redirect("/")
    
    context = {
        "booking": booking, 
        'rooms':booking.room.all(), 
    }
    return render(request, "hotel/payment_success.html", context) 


def payment_failed(request, booking_id):
    booking = Booking.objects.get(booking_id=booking_id)
    booking.payment_status = "failed"
    booking.save()
                
    context = {
        "booking": booking, 
    }
    return render(request, "hotel/payment_failed.html", context) 


def invoice(request, booking_id):
    booking = Booking.objects.get(booking_id=booking_id)
    booking.total = f"{int(booking.total):,}".replace(",", ".") + " VNĐ"
    booking.saved = f"{int(booking.saved):,}".replace(",", ".") + " VNĐ"

    context = {
        "booking":booking,  
        "room":booking.room.all(),  
    }
    return render(request, "hotel/invoice.html", context)

@csrf_exempt
def update_room_status(request):
    today = timezone.now().date()

    booking = Booking.objects.filter(is_active=True, payment_status="paid")   
    for b in booking:
        if b.checked_in_tracker != True:
            if b.check_in_date > today:
                b.checked_in_tracker = False
                b.save()

                for r in b.room.all():
                    r.is_available = True
                    r.save()
                

            else:
                b.checked_in_tracker = True
                b.save()

                for r in b.room.all():
                    r.is_available = False
                    r.save()
        else:
            if b.check_out_date > today:
                b.checked_out_tracker = False
                b.save()

                for r in b.room.all():
                    r.is_available = False
                    r.save()

            else:
                b.checked_out_tracker = True
                b.save()

                for r in b.room.all():
                    r.is_available = True
                    r.save()

            

    return HttpResponse(today)

@login_required
def vietqr_initiate(request, booking_id):
    booking = get_object_or_404(Booking, booking_id=booking_id)

    # chỉ cho initiate khi mới/đang khởi tạo
    if booking.payment_status not in ("initiated", "pending"):
        return JsonResponse({"error": "Trạng thái đơn hiện không hợp lệ để chuyển khoản."}, status=400)

    amount_vnd = int(Decimal(str(booking.total or 0)))
    if amount_vnd <= 0:
        return JsonResponse({"error": "Tổng tiền không hợp lệ."}, status=400)

    conf = PaymentConfig.load()
    add_info = f"BOOKING {booking.booking_id}"[:25]

    qr_url = (
        f"https://img.vietqr.io/image/{conf.vietqr_bank_id}-{conf.vietqr_account_no}-compact2.png"
        f"?amount={amount_vnd}"
        f"&addInfo={urlquote(add_info)}"
        f"&accountName={urlquote(conf.vietqr_account_name)}"
    )

    booking.payment_status = "pending"
    booking.save(update_fields=["payment_status"])

    return JsonResponse({
        "ok": True,
        "qr_url": qr_url,
        "amount": amount_vnd,
        "add_info": add_info,
        "bank_id": conf.vietqr_bank_id,
        "account_no": conf.vietqr_account_no,
        "account_name": conf.vietqr_account_name,
    })

@login_required
def vietqr_confirm(request, booking_id):
    booking = get_object_or_404(Booking, booking_id=booking_id)
    if booking.payment_status not in ("pending",):
        return JsonResponse({"error": "Chỉ xác nhận sau khi đã tạo QR (pending)."}, status=400)

    booking.payment_status = "processing"
    booking.save(update_fields=["payment_status"])

    _remove_pending_item_from_cart(request)

    return JsonResponse({"ok": True, "status": booking.payment_status})

def _paypal_get_token(conf):
    base = _paypal_base_url(conf)
    url = f"{base}/v1/oauth2/token"
    auth = (conf.paypal_client_id, conf.paypal_secret)
    resp = requests.post(url, auth=auth, data={"grant_type": "client_credentials"}, timeout=20)
    resp.raise_for_status()
    return resp.json()["access_token"]


@require_POST
@login_required
def paypal_capture_order(request, booking_id):
    booking = get_object_or_404(Booking, booking_id=booking_id)
    conf = PaymentConfig.load()

    try:
        body = json.loads(request.body.decode("utf-8"))
        order_id = body.get("orderID")
        if not order_id:
            return JsonResponse({"ok": False, "error": "Missing orderID"}, status=400)

        access_token = _paypal_get_token(conf)
        base = _paypal_base_url(conf)
        cap_url = f"{base}/v2/checkout/orders/{order_id}/capture"
        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
        r = requests.post(cap_url, headers=headers, json={}, timeout=20)
        r.raise_for_status()
        cap = r.json()

        # kiểm tra trạng thái capture
        status = cap.get("status")
        purchase_units = cap.get("purchase_units", [])
        captured_ok = status == "COMPLETED" or any(
            c.get("status") == "COMPLETED"
            for pu in purchase_units
            for p in pu.get("payments", {}).get("captures", [])
            for c in [p]
        )

        if not captured_ok:
            return JsonResponse({"ok": False, "error": f"Capture not completed: {status}"}, status=400)

        # cập nhật đơn
        booking.payment_status = "paid"
        booking.save(update_fields=["payment_status"])

        # dọn giỏ
        _remove_pending_item_from_cart(request)

        # (tuỳ chọn) tạo Notification / gửi email giống payment_success
        # ...

        return JsonResponse({"ok": True})
    except requests.HTTPError as e:
        return JsonResponse({"ok": False, "error": f"PayPal capture error: {e.response.text}"}, status=400)
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)

@require_POST
@login_required
def paypal_create_order(request, booking_id):
    booking = get_object_or_404(Booking, booking_id=booking_id)
    conf = PaymentConfig.load()

    try:
        # booking.total đang là VND; PayPal nhận USD (hoặc currency khác)
        if conf.paypal_currency.upper() == "USD":
            amount_value = _vnd_to_usd(booking.total, conf)  # Decimal, làm tròn 2 số
        else:
            # Nếu bạn cấu hình currency khác, xử lý tại đây (ví dụ quy đổi sang EUR...)
            amount_value = Decimal(str(booking.total))

        access_token = _paypal_get_token(conf)
        base = _paypal_base_url(conf)
        create_url = f"{base}/v2/checkout/orders"

        payload = {
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "reference_id": booking.booking_id,
                    "description": f"Hotel booking {booking.booking_id}",
                    "amount": {
                        "currency_code": conf.paypal_currency.upper(),
                        "value": f"{amount_value:.2f}",
                    },
                }
            ],
            "application_context": {
                "shipping_preference": "NO_SHIPPING",
                "user_action": "PAY_NOW",
            },
        }

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        r = requests.post(create_url, headers=headers, json=payload, timeout=20)
        r.raise_for_status()
        data = r.json()

        # Cập nhật trạng thái đang xử lý nếu chưa paid
        if booking.payment_status != "paid":
            booking.payment_status = "processing"
            booking.save(update_fields=["payment_status"])

        return JsonResponse({"ok": True, "orderID": data["id"]})

    except requests.HTTPError as e:
        return JsonResponse(
            {"ok": False, "error": f"PayPal create error: {e.response.text}"},
            status=400,
        )
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)

@require_POST
@login_required
def paypal_create_order_zk(request, booking_id):
    """
    Create PayPal order with ZK-SNARK commitment verification.
    Verifies that the commitment in proof matches the expected commitment for booking.total.
    Booking total is HIDDEN in proof, only commitment is sent publicly.
    """
    booking = get_object_or_404(Booking, booking_id=booking_id)
    conf = PaymentConfig.load()

    try:
        # Parse JSON body
        body = json.loads(request.body.decode("utf-8"))
        proof = body.get("proof")
        public_signals = body.get("publicSignals")
        # final_total is no longer needed - commitment is used instead

        if not proof or not public_signals:
            return JsonResponse(
                {"ok": False, "error": "Thiếu thông tin proof hoặc publicSignals"},
                status=400
            )

        # Verify ZK proof
        if not PAYMENT_VKEY_PATH.exists():
            return JsonResponse(
                {"ok": False, "error": "Payment verification key không tồn tại"},
                status=500
            )

        # Debug: Log verification attempt
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"=== Starting ZK Payment Verification ===")
        logger.info(f"Verification key path: {PAYMENT_VKEY_PATH}")
        logger.info(f"Verification key exists: {PAYMENT_VKEY_PATH.exists()}")
        logger.info(f"Public signals count: {len(public_signals) if public_signals else 0}")
        logger.info(f"Public signals: {public_signals}")
        
        is_valid = verify_zk_proof(proof, public_signals, PAYMENT_VKEY_PATH)
        
        logger.info(f"Proof verification result: {is_valid}")
        
        if not is_valid:
            # Provide more detailed error message
            error_msg = "Proof thanh toán không hợp lệ"
            
            # Check temp files for detailed error info
            BASE_DIR = Path(__file__).resolve().parent.parent
            temp_proof_file = BASE_DIR / 'temp_proof.json'
            temp_signals_file = BASE_DIR / 'temp_signals.json'
            
            if temp_proof_file.exists():
                try:
                    with open(temp_proof_file, 'r') as f:
                        proof_data = json.load(f)
                        logger.info(f"Temp proof file content: {json.dumps(proof_data, indent=2)[:500]}")
                except:
                    pass
            
            if temp_signals_file.exists():
                try:
                    with open(temp_signals_file, 'r') as f:
                        signals_data = json.load(f)
                        logger.info(f"Temp signals file content: {signals_data}")
                except:
                    pass
            
            if not PAYMENT_VKEY_PATH.exists():
                error_msg += f". Verification key không tồn tại tại: {PAYMENT_VKEY_PATH}"
            elif len(public_signals) < 1:
                error_msg += f". Public signals không hợp lệ (count: {len(public_signals)})"
            else:
                error_msg += ". Kiểm tra logs Django để xem chi tiết lỗi từ snarkjs."
            
            logger.error(f"ZK Payment verification failed: {error_msg}")
            return JsonResponse(
                {"ok": False, "error": error_msg},
                status=400
            )

        # Verify commitment matches expected commitment
        # public_signals[0] should be the commitment
        if len(public_signals) < 1:
            return JsonResponse(
                {"ok": False, "error": "Public signals không hợp lệ"},
                status=400
            )
        
        proof_commitment = str(public_signals[0])
        
        # Compute expected commitment using booking.total and booking_id as salt
        from hotel.payment_utils import compute_payment_commitment
        
        # Convert booking_id to number for salt
        booking_id_str = str(booking.booking_id)
        salt_number = 0
        for char in booking_id_str:
            salt_number = (salt_number * 31 + ord(char)) % (2**31)
        
        expected_commitment = compute_payment_commitment(booking.total, salt_number)
        
        # Debug logging
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"=== Payment Commitment Debug ===")
        logger.info(f"Booking ID: {booking_id_str}")
        logger.info(f"Booking Total: {booking.total}")
        logger.info(f"Salt (from booking_id): {salt_number}")
        logger.info(f"Expected Commitment: {expected_commitment}")
        logger.info(f"Proof Commitment: {proof_commitment}")
        logger.info(f"Public Signals: {public_signals}")
        logger.info(f"Match: {proof_commitment == expected_commitment}")
        
        if proof_commitment != expected_commitment:
            return JsonResponse(
                {"ok": False, "error": f"Commitment không khớp. Expected: {expected_commitment}, Proof: {proof_commitment}"},
                status=400
            )
        
        # Save commitment to database for dashboard display
        from hotel.models import PaymentCommitment
        PaymentCommitment.objects.update_or_create(
            booking=booking,
            defaults={
                'commitment': proof_commitment,
                'salt': booking_id_str
            }
        )

        # If proof is valid and totals match, proceed with PayPal order creation
        # (Copy logic from paypal_create_order)
        if conf.paypal_currency.upper() == "USD":
            amount_value = _vnd_to_usd(booking.total, conf)
        else:
            amount_value = Decimal(str(booking.total))

        access_token = _paypal_get_token(conf)
        base = _paypal_base_url(conf)
        create_url = f"{base}/v2/checkout/orders"

        payload = {
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "reference_id": booking.booking_id,
                    "description": f"Hotel booking {booking.booking_id}",
                    "amount": {
                        "currency_code": conf.paypal_currency.upper(),
                        "value": f"{amount_value:.2f}",
                    },
                }
            ],
            "application_context": {
                "shipping_preference": "NO_SHIPPING",
                "user_action": "PAY_NOW",
            },
        }

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        r = requests.post(create_url, headers=headers, json=payload, timeout=20)
        r.raise_for_status()
        data = r.json()

        # Cập nhật trạng thái đang xử lý nếu chưa paid
        if booking.payment_status != "paid":
            booking.payment_status = "processing"
            booking.save(update_fields=["payment_status"])

        return JsonResponse({"ok": True, "orderID": data["id"]})

    except requests.HTTPError as e:
        return JsonResponse(
            {"ok": False, "error": f"PayPal create error: {e.response.text}"},
            status=400,
        )
    except json.JSONDecodeError:
        return JsonResponse(
            {"ok": False, "error": "Dữ liệu JSON không hợp lệ"},
            status=400
        )
    except Exception as e:
        return JsonResponse({"ok": False, "error": str(e)}, status=400)

    
def _vnd_to_usd(vnd_amount, conf=None):

    # lấy rate từ PaymentConfig nếu bạn sẽ thêm field, còn không thì bỏ 3 dòng dưới
    rate = None
    if conf and hasattr(conf, "paypal_vnd_rate") and conf.paypal_vnd_rate:
        rate = Decimal(str(conf.paypal_vnd_rate))

    if not rate:
        from django.conf import settings
        rate = Decimal(str(getattr(settings, "VND_TO_USD_RATE", "25000")))

    usd = (Decimal(str(vnd_amount)) / rate).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    if usd <= Decimal("0.00"):
        usd = Decimal("0.01")
    return usd
