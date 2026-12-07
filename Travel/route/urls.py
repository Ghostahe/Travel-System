from django.urls import path
from . import views

urlpatterns = [
    path('<int:route_id>/', views.route_detail_view, name='route_detail'),
    path('search/', views.search_results_view, name='search_results'),
    path('book/', views.book_route, name='book_route'),
]