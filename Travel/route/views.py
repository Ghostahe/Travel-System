from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse
from django.core.paginator import Paginator
from django.db.models import Q
from .models import Route, UserRouteClean, UserOrder
from users.models import UserProfile
import json

def route_detail_view(request, route_id):
    """
    路线详情页面视图
    """
    # 获取路线信息
    route = get_object_or_404(Route, route_id=route_id)
    
    # 获取用户信息（如果已登录）
    user_id = request.session.get('user_id')
    
    # 记录用户点击行为
    if user_id:
        try:
            # 验证用户是否真实存在于数据库中，避免外键约束失败
            user_exists = UserProfile.objects.filter(user_id=user_id).exists()
            
            if user_exists:
                # 用户存在，处理点击记录
                # 使用get_or_create来安全地创建或获取记录
                user_route, created = UserRouteClean.objects.get_or_create(
                    user_id=user_id,
                    route_id=route_id,
                    defaults={'click_count': 0}  # 如果是新创建的，默认点击次数为0
                )
                
                # 增加点击次数
                user_route.click_count += 1
                user_route.save()
                
                # 同时增加路线的总点击数
                route.click_sum += 1
                route.save()
            else:
                # 用户不存在，不记录点击
                print(f"用户 {user_id} 不存在于数据库中")
        except Exception as e:
            # 记录错误但不中断页面加载
            print(f"处理用户点击记录时出错: {e}")
    
    # 获取相关路线（相同目的地的其他路线）
    related_routes = Route.objects.filter(
        destination=route.destination
    ).exclude(
        route_id=route_id
    )[:5]  # 获取最多5个相关路线
    
    context = {
        'route': route,
        'related_routes': related_routes,
        'user_id': user_id
    }
    
    # 获取用户名（如果已登录）
    if user_id:
        try:
            user_profile = UserProfile.objects.get(user_id=user_id)
            context['username'] = user_profile.user_name
        except UserProfile.DoesNotExist:
            pass
    
    return render(request, 'routes/detail.html', context)

def search_results_view(request):
    """
    搜索结果页面视图
    """
    query = request.GET.get('q', '').strip()
    
    if query:
        # 在route_name和page_name字段中搜索
        routes = Route.objects.filter(
            Q(route_name__icontains=query) | Q(page_name__icontains=query)
        ).order_by('-click_sum')  # 按点击数降序排列
    else:
        routes = Route.objects.none()
    
    # 分页处理，每页显示12个结果（4个一行，3行）
    paginator = Paginator(routes, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'routes': page_obj,
        'query': query,
        'is_paginated': page_obj.has_other_pages(),
        'page_obj': page_obj,
        'paginator': paginator
    }
    
    # 获取用户名（如果已登录）
    user_id = request.session.get('user_id')
    if user_id:
        try:
            user_profile = UserProfile.objects.get(user_id=user_id)
            context['username'] = user_profile.user_name
        except UserProfile.DoesNotExist:
            pass
    
    return render(request, 'search/results.html', context)


from django.views.decorators.csrf import csrf_exempt
from django.utils.dateparse import parse_datetime
from django.http import JsonResponse
from datetime import datetime
from .models import UserOrder

@csrf_exempt
def book_route(request):
    """
    处理路线预订请求
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '仅支持POST请求'}, status=405)
    
    try:
        data = json.loads(request.body)
        
        user_id = data.get('user_id')
        route_id = data.get('route_id')
        booking_date_str = data.get('booking_date')
        num_people = data.get('num_people', 1)
        
        # 验证参数
        if not all([user_id, route_id, booking_date_str]):
            return JsonResponse({'success': False, 'message': '缺少必要参数'}, status=400)
        
        # 验证用户和路线是否存在
        try:
            user_profile = UserProfile.objects.get(user_id=user_id)
        except UserProfile.DoesNotExist:
            return JsonResponse({'success': False, 'message': '用户不存在'}, status=400)
        
        try:
            route = Route.objects.get(route_id=route_id)
        except Route.DoesNotExist:
            return JsonResponse({'success': False, 'message': '路线不存在'}, status=400)
        
        # 解析日期字符串
        try:
            booking_date = datetime.strptime(booking_date_str, '%Y-%m-%d')
        except ValueError:
            return JsonResponse({'success': False, 'message': '日期格式错误'}, status=400)
        
        # 验证人数
        if not isinstance(num_people, int) or num_people <= 0:
            return JsonResponse({'success': False, 'message': '人数必须是正整数'}, status=400)
        
        # 检查是否已存在相同的预订
        existing_booking = UserOrder.objects.filter(
            user_id=user_id,
            route_id=route_id
        ).first()
        
        if existing_booking:
            # 如果已存在预订，更新信息
            existing_booking.booking_time = booking_date
            existing_booking.num_people = num_people
            existing_booking.save()
            message = '预订信息已更新'
        else:
            # 创建新的预订记录
            UserOrder.objects.create(
                user_id=user_id,
                route_id=route_id,
                booking_time=booking_date,
                num_people=num_people
            )
            message = '预订成功'
        
        return JsonResponse({'success': True, 'message': message})
    
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': '无效的JSON数据'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'预订失败: {str(e)}'}, status=500)


from django.views.decorators.csrf import csrf_exempt
from django.utils.dateparse import parse_datetime
from django.http import JsonResponse
from datetime import datetime
from .models import UserOrder

@csrf_exempt
def book_route(request):
    """
    处理路线预订请求
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '仅支持POST请求'}, status=405)
    
    try:
        data = json.loads(request.body)
        
        user_id = data.get('user_id')
        route_id = data.get('route_id')
        booking_date_str = data.get('booking_date')
        num_people = data.get('num_people', 1)
        
        # 验证参数
        if not all([user_id, route_id, booking_date_str]):
            return JsonResponse({'success': False, 'message': '缺少必要参数'}, status=400)
        
        # 验证用户和路线是否存在
        try:
            user_profile = UserProfile.objects.get(user_id=user_id)
        except UserProfile.DoesNotExist:
            return JsonResponse({'success': False, 'message': '用户不存在'}, status=400)
        
        try:
            route = Route.objects.get(route_id=route_id)
        except Route.DoesNotExist:
            return JsonResponse({'success': False, 'message': '路线不存在'}, status=400)
        
        # 解析日期字符串
        try:
            booking_date = datetime.strptime(booking_date_str, '%Y-%m-%d')
        except ValueError:
            return JsonResponse({'success': False, 'message': '日期格式错误'}, status=400)
        
        # 验证人数
        if not isinstance(num_people, int) or num_people <= 0:
            return JsonResponse({'success': False, 'message': '人数必须是正整数'}, status=400)
        
        # 检查是否已存在相同的预订
        existing_booking = UserOrder.objects.filter(
            user_id=user_id,
            route_id=route_id
        ).first()
        
        if existing_booking:
            # 如果已存在预订，更新信息
            existing_booking.booking_time = booking_date
            existing_booking.num_people = num_people
            existing_booking.save()
            message = '预订信息已更新'
        else:
            # 创建新的预订记录
            UserOrder.objects.create(
                user_id=user_id,
                route_id=route_id,
                booking_time=booking_date,
                num_people=num_people
            )
            message = '预订成功'
        
        return JsonResponse({'success': True, 'message': message})
    
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': '无效的JSON数据'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'预订失败: {str(e)}'}, status=500)