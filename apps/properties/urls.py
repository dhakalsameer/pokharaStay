from django.urls import path

from apps.properties import views

app_name = "properties"

urlpatterns = [
    path("hotels/", views.HotelListView.as_view(), name="hotel_list"),
    path("hotels/new/", views.HotelCreateView.as_view(), name="hotel_create"),
    path("hotels/<int:pk>/", views.HotelDetailView.as_view(), name="hotel_detail"),
    path("hotels/<int:pk>/edit/", views.HotelUpdateView.as_view(), name="hotel_update"),
    path("hotels/<int:pk>/delete/", views.HotelDeleteView.as_view(), name="hotel_delete"),
    path("room-types/", views.RoomTypeListView.as_view(), name="roomtype_list"),
    path("room-types/new/", views.RoomTypeCreateView.as_view(), name="roomtype_create"),
    path("room-types/<int:pk>/edit/", views.RoomTypeUpdateView.as_view(), name="roomtype_update"),
    path("rooms/", views.RoomListView.as_view(), name="room_list"),
    path("rooms/new/", views.RoomCreateView.as_view(), name="room_create"),
    path("rooms/<int:pk>/edit/", views.RoomUpdateView.as_view(), name="room_update"),
    path("rooms/<int:pk>/delete/", views.RoomDeleteView.as_view(), name="room_delete"),
]
