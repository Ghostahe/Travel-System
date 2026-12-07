from django.urls import path
from . import views

app_name = 'users'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('process_register/', views.register_view, name='process_register'),
    path('forgot_password/', views.forgot_password_view, name='forgot_password_view'),
    path('reset_password/<str:token>/', views.reset_password_view, name='reset_password'),
    path('user_login/', views.user_login, name='user_login'),
    path('admin_login/', views.admin_login, name='admin_login'),
    path('logout/', views.logout_view, name='logout'),
    path('get_recommendations/', views.get_recommendations, name='get_recommendations'),
    path('get_popular_routes/', views.get_popular_routes, name='get_popular_routes'),
    path('popular-routes/', views.popular_routes_view, name='popular_routes'),
    path('get_user_profile_keywords/', views.get_user_profile_keywords, name='get_user_profile_keywords'),
    path('get_user_stylecloud/', views.get_user_stylecloud, name='get_user_stylecloud'),  
    path('get_user_knowledge_graph/', views.get_user_knowledge_graph, name='get_user_knowledge_graph'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/change-password/', views.change_password_view, name='change_password'),
    path('cancel-booking/', views.cancel_booking, name='cancel_booking'),
    path('admin/', views.admin_dashboard_view, name='admin_dashboard'),
    path('admin/heatmap-data/', views.get_heatmap_data, name='heatmap_data'),
    path('admin/wordcloud-data/', views.get_wordcloud_data, name='wordcloud_data'),
    path('get_popular_routes_wordcloud/', views.get_popular_routes_wordcloud, name='get_popular_routes_wordcloud'),
    path('delete-booking/', views.delete_booking, name='delete_booking'),
    path('manage-users/', views.manage_users, name='manage_users'),
    path('manage-routes/', views.manage_routes, name='manage_routes'),
    path('api/get-user/<str:user_id>/', views.get_user_detail, name='get_user_detail'),
    path('api/get-route/<str:route_id>/', views.get_route_detail, name='get_route_detail'),
    path('api/paginated-users/', views.get_paginated_users, name='get_paginated_users'),
    path('api/paginated-routes/', views.get_paginated_routes, name='get_paginated_routes'),
    path('api/paginated-bookings/', views.get_paginated_bookings, name='get_paginated_bookings'),
    path('api/search-users/', views.search_users, name='search_users'),
    path('api/search-routes/', views.search_routes, name='search_routes'),
]