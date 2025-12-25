from django.shortcuts import render, redirect
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.urls import reverse
from django.template.loader import render_to_string


from hotel.models import Hotel, Room, Booking, RoomServices, HotelGallery, HotelFeatures, RoomType

from datetime import datetime
from decimal import Decimal

from urllib.parse import urlencode
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages

def room_types_for_hotel(request):
    hid = request.GET.get("hotel_id")
    types = list(
        RoomType.objects.filter(hotel_id=hid)
        .values("id", "slug", "type")
        .order_by("type")
    )
    return JsonResponse({"types": types})

def check_room_availability(request):
    if request.method != "POST":
        return redirect("hotel:index")

    hotel_id = request.POST.get("hotel-id")
    checkin  = request.POST.get("checkin")
    checkout = request.POST.get("checkout")
    adult    = request.POST.get("adult") or "1"
    children = request.POST.get("children") or "0"
    rt_value = request.POST.get("room-type")

    hotel = get_object_or_404(Hotel, status="Live", id=hotel_id)

    room_type = None
    if rt_value:
        try:
            room_type = RoomType.objects.get(hotel=hotel, slug__iexact=rt_value)
        except RoomType.DoesNotExist:
            if rt_value.isdigit():
                try:
                    room_type = RoomType.objects.get(hotel=hotel, id=int(rt_value))
                except RoomType.DoesNotExist:
                    pass

    if room_type is None:
        messages.error(request, "Không tìm thấy loại phòng cho khách sạn đã chọn.")
        return redirect("booking:booking_data", slug=hotel.slug)

    base = reverse("hotel:room_type_detail", args=[hotel.slug, room_type.slug])
    query = urlencode({
        "hotel-id": hotel.id,
        "checkin": checkin,
        "checkout": checkout,
        "adult": adult,
        "children": children,
        "room_type": room_type.slug,
    })
    return redirect(f"{base}?{query}")



def booking_data(request, slug):
    hotel = Hotel.objects.get(status="Live", slug=slug)
    context = {
        "hotel":hotel,
    }
    return render(request, "booking/booking_data.html", context)

def add_to_selection(request):
    room_id = request.GET.get("room_id")
    if not room_id:
        return JsonResponse({"error": "Thiếu room_id"}, status=400)

    try:
        room = Room.objects.get(id=room_id)
    except Room.DoesNotExist:
        return JsonResponse({"error": "Phòng không tồn tại"}, status=404)

    hotel = room.hotel
    rt = room.room_type

    key = str(room.id) 

    # Lấy param ngày
    ci = request.GET.get("checkin")
    co = request.GET.get("checkout")

    # Tính số ngày (>=1)
    def _days(ci, co):
        try:
            d1 = datetime.strptime(ci, "%Y-%m-%d").date()
            d2 = datetime.strptime(co, "%Y-%m-%d").date()
            return max((d2 - d1).days, 1)
        except Exception:
            return 1

    days = _days(ci, co)

    price = Decimal(str(rt.price))
    subtotal = price * days

    entry = {
        "hotel_id": str(hotel.id),
        "hotel_name": hotel.name,              
        "room_name": rt.type,                  
        "room_price": str(rt.price),     
        'room_price_vnd': f"{rt.price:,.0f}".replace(",", "."),
        "number_of_beds": str(rt.number_of_beds),
        "room_number": room.room_number,
        "room_type": str(rt.id),               
        "room_id": key,
        "checkin": request.GET.get("checkin"),
        "checkout": request.GET.get("checkout"),
        "adult": str(request.GET.get("adult", 1)),
        "children": str(request.GET.get("children", 0)),
        "address": hotel.address,
        "phone": hotel.mobile,
        "average_rating": hotel.average_rating(),
        "rating_count": hotel.rating_count(),
        "image_url": hotel.image.url if hotel.image else "",
        "total_days": days,
        "total": f"{subtotal:,.0f}".replace(",", "."),

    }

    sel = request.session.get("selection_data_obj", {})

    if key in sel:
        sel[key].update(entry)
    else:
        sel[key] = entry

    # Ghi lại session
    request.session["selection_data_obj"] = sel
    request.session.modified = True
    return JsonResponse({
        "data": sel,
        "total_selected_items": len(sel),
    })



def delete_session(request):
    request.session.pop('selection_data_obj', None)
    return redirect(request.META.get("HTTP_REFERER"))


def delete_selection(request):
    hotel_id = str(request.GET['id'])
    if 'selection_data_obj' in request.session:
        if hotel_id in request.session['selection_data_obj']:
            selection_data = request.session['selection_data_obj']
            del request.session['selection_data_obj'][hotel_id]
            request.session['selection_data_obj'] = selection_data


    total = 0
    total_days = 0
    room_count = 0
    adult = 0 
    children = 0 
    checkin = "" 
    checkout = "" 
    children = 0 
    hotel = None

    if 'selection_data_obj' in request.session:
        for h_id, item in request.session['selection_data_obj'].items():
                
            id = int(item['hotel_id'])

            checkin = item["checkin"]
            checkout = item["checkout"]
            adult += int(item["adult"])
            children += int(item["children"])
            room_type_ = item["room_type"]
            
            hotel = Hotel.objects.get(id=id)
            room_type = RoomType.objects.get(id=room_type_)

            date_format = "%Y-%m-%d"
            checkin_date = datetime.strptime(checkin, date_format)
            checout_date = datetime.strptime(checkout, date_format)
            time_difference = checout_date - checkin_date
            total_days = time_difference.days

            room_count += 1
            days = total_days
            price = room_type.price

            room_price = price * room_count
            total = room_price * days
        
    
    context = render_to_string(
        "hotel/async/selected_rooms.html", 
        {
            "data":request.session['selection_data_obj'], 
            "total_selected_items": len(request.session['selection_data_obj']), 
            "total":total, "total_days":total_days, "adult":adult, "children":children,    
            "checkin":checkin,    "checkout":checkout,    "hotel":hotel})
    
    return JsonResponse({
        "data": context, 
        'total_selected_items': len(request.session['selection_data_obj'])
    })

