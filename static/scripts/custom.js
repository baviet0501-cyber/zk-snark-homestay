$(document).ready(function(){
    
    // Add To Selection
    $(".add-to-selection").on("click", function(e){
        let button = $(this)
        let id = button.attr("data-index")

        let hotel_id = $("#id").val()
        let room_id = $(`.room_id_${id}`).val()
        let room_number = $(`.room_number_${id}`).val()
        let hotel_name = $("#hotel_name").val()
        let room_name = $("#room_name").val()
        let room_price = $("#room_price").val()
        let number_of_beds = $("#number_of_beds").val()
        let room_type = $("#room_type").val()
        let checkin = $("#checkin").val()
        let checkout = $("#checkout").val()
        let adult = $("#adult").val()
        let children = $("#children").val()
        

        $.ajax({
            url:'/booking/add_to_selection/',
            data: {
                'id': id,
                'hotel_id': hotel_id,
                'hotel_name': hotel_name,
                'room_number': room_number,
                'room_name': room_name,
                'room_price': room_price,
                'number_of_beds': number_of_beds,
                'room_type': room_type,
                'room_id': room_id,
                'checkin': checkin,
                'checkout': checkout,
                'adult': adult,
                'children': children,
            },
            dataType: 'json',
            success: function(response){
                $(".room-count").text(response.total_selected_items)
                window.location.href = "/selected_rooms/"
            },
            error: function(xhr){
                alert((xhr.responseJSON && xhr.responseJSON.error) || "Không thể thêm phòng");
            }
        })
    })

    // Delete item from cart
	$(document).on('click','.delete-item',function(){
		var id = $(this).attr('data-item');
		var button = $(this);
		
		$.ajax({
			url:'/booking/delete_selection/',
			data:{
				'id':id,
			},
			dataType:'json',
			beforeSend:function(){
				button.text('...');
			},
			success:function(res){
                // cập nhật badge số lượng
                $(".room-count").text(res.total_selected_items);

                // TÌM ĐÚNG UL chứa danh sách selections
                const listUL = document.querySelector('.utf_pricing_list_section ul');

                if (listUL) {
                    // backend trả về CHỈ các <li class="selection-item">...</li>
                    listUL.innerHTML = res.data;

                    // chọn lại mục đầu tiên và render vào panel tóm tắt
                    const first = listUL.querySelector('.selection-item');
                    if (first) {
                    // dùng đúng 2 hàm bạn đã có:
                    renderDetail($(first));
                    syncUpdateForm($(first));
                    } else {
                    // danh sách trống: dọn panel
                    $('#selected_item_id').val('');
                    $('#selected-img').removeAttr('src');
                    $('#d-name, #d-address, #d-phone, #d-checkin, #d-checkout, #d-total-days, #d-adult, #d-children, #d-rating_count')
                        .text('-');
                    $('#d-total').text('0 VNĐ');

                    // gợi ý điều hướng
                    if (res.total_selected_items < 1) {
                        if (window.Swal) {
                        Swal.fire({
                            icon: 'warning',
                            title: 'Chưa có lựa chọn nào...',
                            text: 'Thêm một số lựa chọn để tiếp tục...'
                        }).then(() => window.location.href = "/");
                        } else {
                        window.location.href = "/";
                        }
                    }
                    }
                } else {
                    // fallback nếu không tìm thấy UL
                    window.location.reload();
                }
            }
		});
	}); 

    $(document).on('change', '#noti-status', function(){
        const query = $(this).val()
        
        $.ajax({
            url:"/dashboard/notification_filter/",
            beforeSend: function(){
                console.log("Sending Data...");
            },
            data: {
                "query": query
            },
            success: function(res){
                console.log(res.data);
				$(".noti-div-main").html(res.data);

            }
        })
    })

    // Mark Notification As Seen
    $(document).on('click', '.mark-noti-as-seen', function(){
        let button = $(this)
        let id = button.attr("data-index")
        console.log(id);
        $.ajax({
            url:"/dashboard/notification_mark_as_seen/",
            beforeSend: function(){
                console.log("Sending Data...");
            },
            data: {
                "id": id
            },
            success: function(res){
                $(".noti-div-"+id).addClass("d-none")
                const Toast = Swal.mixin({
                    toast: true,
                    position: 'top-end',
                    showConfirmButton: false,
                    timer: 1000,
                    timerProgressBar: true,
                })
                    
                Toast.fire({
                    icon: 'success',
                    title: 'Thông báo đã được xem!'
                })
            }
        })
    })

    // Add to bookmark
    $(document).on('click', '#add-to-bookmark', function(){
        let button = $(this)
        let id = button.attr("data-hotel")
        console.log(id);

        $.ajax({
            url:"/dashboard/add_to_bookmark/",
            beforeSend: function(){
                button.html('<i class="fas fa-spinner fa-spin" style="color: gray;"></i>')
            },
            data: {
                "id": id
            },
            success: function(res){
                $(".noti-div-"+id).addClass("d-none")
                const Toast = Swal.mixin({
                    toast: true,
                    position: 'top-end',
                    showConfirmButton: false,
                    timer: 1000,
                    timerProgressBar: true,
                })
                    
                Toast.fire({
                    icon: res.icon,
                    title: res.data
                })

                if (res.data == "Bookmark Deleted") {
                    button.html('<i class="fas fa-heart" style="color: gray;"></i>')
                } else {
                    button.html('<i class="fas fa-heart" style="color: red;"></i>')
                }

                if (res.data == "Login To Bookmark Hotel") {
                    button.html('<i class="fas fa-heart" style="color: gray;"></i>')
                } 
            }
        })
    })

    // Add Review and Rating
    $(document).on('click', '#review-btn', function(){
        let button = $(this)
        let id = button.attr("data-hotel")
        let review = $("#review-input").val()
        let rating = $("#rating-input").val()
        console.log(rating);

        $.ajax({
            url:"/dashboard/add_review/",
            beforeSend: function(){
                button.html('<i class="fas fa-spinner fa-spin" style="color: white;"></i>')
            },
            data: {
                "id": id,
                "review": review,
                "rating": rating,
            },
            success: function(res){
                const Toast = Swal.mixin({
                    toast: true,
                    position: 'top-end',
                    showConfirmButton: false,
                    timer: 1000,
                    timerProgressBar: true,
                })
                    
                Toast.fire({
                    icon: res.icon,
                    title: res.data
                })

                $("#add-review-button").hide()
                $("#review_div").html('Review submitted successfully <i class="fas fa-check-circle"></i> ')
                
            }
        })
    })

    function makeAjaxCall() {
        $.ajax({
            url: '/update_room_status/',  
            type: 'GET',
            success: function(data) {
                console.log("Checked Rooms");
            },
            error: function(xhr, textStatus, errorThrown) {
                console.log('Error:', errorThrown);
            }
        });
    }

    setInterval(makeAjaxCall, 60000);
    // makeAjaxCall();
})

function syncUpdateForm($li){
  if(!$li || !$li.length) return;

  $('#hotel-id').val($li.data('hotelId') || '');
  $('#checkin-input').val($li.data('checkIn') || '');
  $('#checkout-input').val($li.data('checkOut') || '');
  $('#adult-input').val($li.data('adult') || 1);
  $('#children-input').val($li.data('children') || 0);

  const rtId = String($li.data('roomTypeId') || '');
  const $sel = $('#room-type-select');
  let matched = false;
  $sel.find('option').each(function(){
    if(String($(this).data('rtId')) === rtId){
      $sel.val($(this).val());
      matched = true;
      return false;
    }
  });
  if(!matched) $sel.val('');
}

function drawStars(container, rating){
  if (!container) return;
  const val = Math.max(0, Math.min(5, parseFloat(rating) || 0)); // 0..5
  const full = Math.floor(val);
  const half = (val - full) >= 0.5;
  let html = '';
  for (let i = 1; i <= 5; i++) {
    if (i <= full) {
      html += '<i class="fas fa-star"></i>';
    } else if (i === full + 1 && half) {
      html += '<i class="fas fa-star-half-alt"></i>';
    } else {
      html += '<i class="far fa-star"></i>';
    }
  }
  container.innerHTML = html;
}

function renderDetail($li){
    if(!$li || !$li.length) return;

    // KHÔNG return nếu không có ảnh
    const raw = ($li.data('image') || '').trim();
    $('#selected-img').attr('src', raw);

    $('.selection-item').removeClass('is-active');
    $li.addClass('is-active');

    $('#selected_item_id').val($li.data('key'));

    $('#d-name').text($li.data('hotel') || '-');
    $('#d-address').text($li.data('address') || '-');
    $('#d-rating_count').text(($li.data('rating_count') || 0) + ' Đánh giá');
    $('#d-phone').text($li.data('phone') || '-');
    $('#d-checkin').text($li.data('checkIn') || '-');
    $('#d-checkout').text($li.data('checkOut') || '-');
    $('#d-total-days').text(($li.data('totalDays') || 0) + ' Ngày');
    $('#d-adult').text(($li.data('adult') || 1) + ' Người lớn');
    $('#d-children').text(($li.data('children') || 0) + ' Trẻ em');
    $('#d-total').text(($li.data('total') || '-') + ' VNĐ');

    const r = parseFloat($li.data('average_rating')) || 3.5;
    $('#star-rating').attr('data-rating', r.toFixed(1));
    drawStars(document.getElementById('star-rating'), r);
    const hotelId  = $li.data('hotelId');
    const rtId     = $li.data('roomTypeId'); // id room type của item đang chọn
    loadRoomTypes(hotelId, rtId); 
}

$(function(){
  const $first = $('.selection-item').first();
  if($first.length){
    renderDetail($first);
    syncUpdateForm($first);
  }

  $(document).on('click', '.selection-item', function(e){
    if($(e.target).closest('.delete-item').length) return; // click vào nút xoá -> bỏ qua
    const $item = $(this);
    renderDetail($item);
    syncUpdateForm($item);
  });

  $(document).on('click', '.delete-item', function(e){
    e.preventDefault();
    e.stopPropagation();

    const $item = $(this).closest('.selection-item');
    const id = $(this).data('item');


    const wasActive = $item.hasClass('is-active');
    $item.remove();

    const $rest = $('.selection-item');
    if(!$rest.length){
      $('#selected-img').attr('src','');
      $('#d-name, #d-address, #d-phone, #d-checkin, #d-checkout, #d-total-days, #d-adult, #d-children, #d-total').text('-');
      $('#selected_item_id').val('');
      return;
    }
    if(wasActive){
      const $next = $rest.first();
      renderDetail($next);
      syncUpdateForm($next);
    }
  });
});

function rebuildRoomTypeSelect(types, selectedRtId){
  const $sel = $('#room-type-select');
  let html = '<option value="">Chọn phòng</option>';
  types.forEach(t => {
    html += `<option value="${t.slug}" data-rt-id="${t.id}">${t.type}</option>`;
  });
  $sel.html(html);

  if (selectedRtId){
    // set value theo id (data-rt-id)
    let matched = false;
    $sel.find('option').each(function(){
      if (String($(this).data('rtId')) === String(selectedRtId)){
        $sel.val($(this).val());
        matched = true;
        return false;
      }
    });
    if(!matched) $sel.val('');
  }
}

async function loadRoomTypes(hotelId, selectedRtId){
  try{
    const res = await fetch(`/booking/roomtypes/?hotel_id=${encodeURIComponent(hotelId)}`);
    const data = await res.json();
    rebuildRoomTypeSelect(data.types || [], selectedRtId);
  }catch(e){
    console.error(e);
    rebuildRoomTypeSelect([], null);
  }
}

