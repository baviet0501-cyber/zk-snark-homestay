"""Script to add sample hotels"""
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hms_prj.settings')

import django
django.setup()

from hotel.models import Hotel, RoomType, Room
from userauths.models import User
from decimal import Decimal
from django.utils.text import slugify
import shortuuid

user = User.objects.get(email='vietlun333@gmail.com')

hotels_data = [
    {
        'name': 'Vinpearl Resort Nha Trang',
        'description': 'Khu nghi duong 5 sao sang trong tai Nha Trang voi bai bien rieng, ho boi vo cuc va spa dang cap quoc te.',
        'address': 'Dao Hon Tre, Vinh Nguyen, Nha Trang',
        'mobile': '0258 359 8888',
        'email': 'info@vinpearl.com',
        'status': 'Live',
    },
    {
        'name': 'Muong Thanh Luxury Da Nang',
        'description': 'Khach san 5 sao voi view bien My Khe tuyet dep, phong rong rai, nha hang buffet phong phu.',
        'address': '270 Vo Nguyen Giap, Phuoc My, Son Tra, Da Nang',
        'mobile': '0236 396 9666',
        'email': 'booking@muongthanh.vn',
        'status': 'Live',
    },
    {
        'name': 'Rex Hotel Saigon',
        'description': 'Khach san lich su 5 sao ngay trung tam Sai Gon, noi tieng voi Rooftop Garden va kien truc co dien.',
        'address': '141 Nguyen Hue, Ben Nghe, Quan 1, TP.HCM',
        'mobile': '028 3829 2185',
        'email': 'info@rexhotelsaigon.com',
        'status': 'Live',
    },
]

for data in hotels_data:
    # Generate slug manually
    uuid_key = shortuuid.uuid()
    uniqueid = uuid_key[:4]
    slug = slugify(data['name']) + "-" + str(uniqueid.lower())
    
    hotel, created = Hotel.objects.get_or_create(
        name=data['name'],
        defaults={
            'user': user,
            'description': data['description'],
            'address': data['address'],
            'mobile': data['mobile'],
            'email': data['email'],
            'status': data['status'],
            'slug': slug,
        }
    )
    if created:
        print(f'✅ Created: {hotel.name}')
        room_types = [
            ('Phong Superior', Decimal('800000'), 2),
            ('Phong Deluxe', Decimal('1200000'), 2),
            ('Phong Suite', Decimal('2500000'), 4),
        ]
        for rt_name, price, capacity in room_types:
            rt, _ = RoomType.objects.get_or_create(
                hotel=hotel,
                type=rt_name,
                defaults={
                    'price': price,
                    'number_of_beds': capacity // 2,
                    'room_capacity': capacity,
                }
            )
            for i in range(1, 4):
                Room.objects.get_or_create(
                    hotel=hotel,
                    room_type=rt,
                    room_number=f'{rt_name[:3].upper()}{i:02d}',
                    defaults={'is_available': True}
                )
    else:
        print(f'⏭️ Already exists: {hotel.name}')

print(f'\n📊 Total hotels: {Hotel.objects.count()}')
