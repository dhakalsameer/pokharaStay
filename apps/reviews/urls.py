from django.urls import path

from apps.reviews import views

app_name = "reviews"

urlpatterns = [
    path("hotels/<int:hotel_pk>/reviews/new/", views.create_review, name="create"),
]
