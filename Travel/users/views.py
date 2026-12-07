from django.shortcuts import render, redirect
from django.http import HttpResponse, JsonResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.hashers import make_password, check_password
from django.views.decorators.cache import never_cache
from django.utils.html import strip_tags
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from django.db.models import Q
from django.conf import settings
from django.contrib import messages
from django.db.models import Sum
import numpy as np
from wordcloud import WordCloud
import jieba
import jieba.posseg as pseg
import uuid
import json
import re
import os
import io
import tempfile
from datetime import datetime
import threading
import time
from PIL import Image
import matplotlib.pyplot as plt

# 导入模型
from .models import UserProfile, AdminProfile
from route.models import Route, UserRouteClean, UserOrder

# 在文件顶部，导入语句之后，添加以下代码
try:
    import jieba
    import jieba.posseg as pseg
    JIEBA_AVAILABLE = True
except ImportError:
    JIEBA_AVAILABLE = False
    jieba = None
    pseg = None

try:
    from wordcloud import WordCloud
    WORDCLOUD_AVAILABLE = True
except ImportError:
    WORDCLOUD_AVAILABLE = False
    WordCloud = None

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    np = None



def _get_login_choices():
    """
    获取登录页下拉列表所需的数据：所有用户名和管理员名
    """
    usernames = list(
        UserProfile.objects.values_list('user_name', flat=True).order_by('user_name')
    )
    admin_names = list(
        AdminProfile.objects.values_list('root_name', flat=True).order_by('root_name')
    )
    return {'usernames': usernames, 'admin_names': admin_names}


def login_view(request):
    """
    用户登录视图
    """
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        password = request.POST.get('password')
        user_type = request.POST.get('user_type')

        if user_type == 'user':
            # 用户登录
            try:
                user = UserProfile.objects.get(user_name=user_id)
                if user.password == password:  # 注意：这里没有加密，如果需要请使用check_password
                    # 设置session
                    request.session['user_id'] = user.user_id
                    request.session['username'] = user.user_name
                    request.session['user_type'] = 'user'
                    return redirect('home')  # 重定向到主页
                else:
                    error_message = "密码错误"
            except UserProfile.DoesNotExist:
                error_message = "用户不存在"
        elif user_type == 'admin':
            # 管理员登录
            try:
                admin = AdminProfile.objects.get(root_name=user_id)  # 使用root_name而不是root_id
                if admin.password == password:
                    # 设置session
                    request.session['user_id'] = admin.root_id
                    request.session['username'] = admin.root_name
                    request.session['user_type'] = 'admin'
                    return redirect('/users/admin/')  # 重定向到管理员页面
                else:
                    error_message = "密码错误"
            except AdminProfile.DoesNotExist:
                error_message = "管理员不存在"
        else:
            error_message = "请选择用户类型"

        context = _get_login_choices()
        context['error_message'] = error_message
        return render(request, 'auth/login.html', context)

    return render(request, 'auth/login.html', _get_login_choices())

def user_login(request):
    """
    用户登录视图
    """
    if request.method == 'POST':
        user_name = request.POST.get('user_id')  # 实际上是用户名
        password = request.POST.get('password')
        
        try:
            user = UserProfile.objects.get(user_name=user_name)
            if user.password == password:
                # 设置session
                request.session['user_id'] = user.user_id
                request.session['username'] = user.user_name
                request.session['user_type'] = 'user'
                return redirect('home')  # 重定向到主页
            else:
                error_message = "密码错误"
        except UserProfile.DoesNotExist:
            error_message = "用户不存在"

        context = _get_login_choices()
        context['error'] = error_message
        return render(request, 'auth/login.html', context)

    return render(request, 'auth/login.html', _get_login_choices())

def admin_login(request):
    """
    管理员登录视图
    """
    if request.method == 'POST':
        root_name = request.POST.get('root_id')
        password = request.POST.get('password')
        
        try:
            admin = AdminProfile.objects.get(root_name=root_name)
            if admin.password == password:
                # 设置session
                request.session['user_id'] = admin.root_id
                request.session['username'] = admin.root_name
                request.session['user_type'] = 'admin'
                return redirect('/users/admin/')  # 重定向到管理员页面
            else:
                error_message = "密码错误"
        except AdminProfile.DoesNotExist:
            error_message = "管理员不存在"

        context = _get_login_choices()
        context['error'] = error_message
        return render(request, 'auth/login.html', context)

    return render(request, 'auth/login.html', _get_login_choices())

def register_view(request):
    """
    用户注册视图
    """
    if request.method == 'POST':
        user_name = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')

        try:
            # 检查用户名是否已存在
            if UserProfile.objects.filter(user_name=user_name).exists():
                error_message = "用户名已存在"
                return render(request, 'auth/register.html', {'error_message': error_message})

            # 检查邮箱是否已存在
            if UserProfile.objects.filter(email=email).exists():
                error_message = "邮箱已被注册"
                return render(request, 'auth/register.html', {'error_message': error_message})

            # 生成唯一的user_id
            user_id = str(uuid.uuid4()).replace('-', '')[:10]

            # 创建新用户
            user = UserProfile.objects.create(
                user_id=user_id,
                user_name=user_name,
                email=email,
                password=password
            )

            # 注册成功后自动登录用户
            request.session['user_id'] = user.user_id
            request.session['username'] = user.user_name
            request.session['user_type'] = 'user'
            
            # 重定向到主页
            return redirect('home')
        except Exception as e:
            # 记录错误并返回注册页面显示错误
            print(f"注册过程中发生错误: {str(e)}")
            error_message = "注册失败，请重试"
            return render(request, 'auth/register.html', {'error_message': error_message})

    return render(request, 'auth/register.html')

def register(request):
    """
    用户注册视图 (别名)
    """
    return register_view(request)

def forgot_password_view(request):
    """
    忘记密码视图
    """
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')

        try:
            user = UserProfile.objects.get(username=username, email=email)
            # 这里可以发送重置密码的邮件或显示临时密码
            # 为了简单起见，这里只是显示一条消息
            success_message = f"密码重置信息已发送至 {email}"
            return render(request, 'auth/forgot_password.html', {'success_message': success_message})
        except UserProfile.DoesNotExist:
            error_message = "用户名和邮箱不匹配"

        return render(request, 'auth/forgot_password.html', {'error_message': error_message})

    return render(request, 'auth/forgot_password.html')

def forgot_password(request):
    """
    忘记密码视图 (别名)
    """
    return forgot_password_view(request)

def reset_password_view(request, token=None):
    """
    重置密码视图
    """
    # 这是一个简化版本，实际应用中需要验证token的有效性
    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        
        if new_password != confirm_password:
            error_message = "两次输入的密码不一致"
            return render(request, 'auth/reset_password.html', {'error_message': error_message})
        
        # 这里应该根据token找到用户并更新密码
        # 由于我们没有实现密码重置令牌机制，这里仅作演示
        success_message = "密码重置成功"
        return render(request, 'auth/reset_password.html', {'success_message': success_message})
    
    return render(request, 'auth/reset_password.html')

def reset_password(request, token=None):
    """
    重置密码视图 (别名)
    """
    return reset_password_view(request, token)

def admin_login_view(request):
    """
    管理员登录视图
    """
    if request.method == 'POST':
        root_name = request.POST.get('root_name')  # 使用root_name而不是root_id
        password = request.POST.get('password')

        try:
            admin = AdminProfile.objects.get(root_name=root_name)
            if admin.password == password:
                # 设置session
                request.session['user_id'] = admin.root_id
                request.session['username'] = admin.root_name
                request.session['user_type'] = 'admin'
                return redirect('/users/admin/')  # 重定向到管理员页面
            else:
                error_message = "密码错误"
        except AdminProfile.DoesNotExist:
            error_message = "管理员不存在"

        return render(request, 'auth/admin_login.html', {'error_message': error_message})

    return render(request, 'auth/admin_login.html')

def logout_view(request):
    """
    用户登出视图
    """
    # 清除session
    request.session.flush()
    return redirect('home')

def logout(request):
    """
    用户登出视图 (别名)
    """
    return logout_view(request)

def users_home_view(request):
    """
    用户主页视图
    """
    # 获取用户信息（如果已登录）
    user_id = request.session.get('user_id')
    username = request.session.get('username')
    user_type = request.session.get('user_type')
    
    # 获取推荐路线（示例逻辑，实际应根据用户行为推荐）
    recommended_routes = []
    popular_routes = []
    
    if user_id:
        # 如果用户已登录，可以根据用户的浏览历史推荐相关路线
        # 这里是示例，实际需要查询数据库
        try:
            # 获取用户点击最多的路线
            user_top_routes = UserRouteClean.objects.filter(
                user_id=user_id
            ).order_by('-click_count')[:2]  # 获取点击数最高的2条路线
            
            # 获取路线详情
            route_ids = [utr.route_id for utr in user_top_routes]
            recommended_routes = Route.objects.filter(route_id__in=route_ids)[:6]
            
            # 获取热门路线（点击数最多的12条路线）- 用于3行x4列的展示
            popular_routes = Route.objects.all().order_by('-click_sum')[:12]
        except:
            # 如果route应用不可用，使用空列表
            recommended_routes = []
            popular_routes = []
    else:
        # 如果用户未登录，显示热门路线
        try:
            recommended_routes = Route.objects.all()[:6]
            # 获取热门路线（点击数最多的12条路线）- 用于3行x4列的展示
            popular_routes = Route.objects.all().order_by('-click_sum')[:12]
        except:
            recommended_routes = []
            popular_routes = []
    
    # 获取用户画像关键词
    user_keywords = []
    if user_id:
        try:
            user_top_routes = UserRouteClean.objects.filter(
                user_id=user_id
            ).order_by('-click_count')[:2]  # 获取点击数最高的2条路线
            
            for utr in user_top_routes:
                try:
                    route = Route.objects.get(route_id=utr.route_id)
                    if route.keywords:
                        # 使用顿号分割关键词并添加到列表
                        route_keywords = route.keywords.split('、')
                        for keyword in route_keywords:
                            keyword = keyword.strip()
                            if keyword:  # 确保关键词不为空
                                user_keywords.append(keyword)
                except Route.DoesNotExist:
                    continue
        except:
            pass  # 如果获取失败，保持空列表
    
    context = {
        'username': username,
        'user_type': user_type,
        'recommended_routes': recommended_routes,
        'popular_routes': popular_routes,
        'user_keywords': user_keywords
    }
    
    return render(request, 'home/index.html', context)

def home(request):
    """
    主页视图 (别名)
    """
    return users_home_view(request)

@require_http_methods(["GET"])
def get_user_profile_keywords(request):
    """
    获取用户画像关键词
    """
    user_id = request.session.get('user_id')
    
    if not user_id:
        return JsonResponse({'keywords': [], 'message': '用户未登录'})
    
    try:
        # 获取用户点击最多的路线
        user_top_routes = UserRouteClean.objects.filter(
            user_id=user_id
        ).order_by('-click_count')[:2]  # 获取前2条最高点击路线
        
        print(f"Debug: Found {user_top_routes.count()} user routes")
        
        all_keywords = []
        for utr in user_top_routes:
            print(f"Debug: Processing route {utr.route_id} with keywords: {utr.route.keywords if hasattr(utr, 'route') and utr.route else 'No route object'}")
            try:
                route = Route.objects.get(route_id=utr.route_id)
                print(f"Debug: Processing route {route.route_id} with keywords: {route.keywords}")
                if route.keywords:
                    # 使用顿号分割所有关键词
                    route_keywords = route.keywords.split('、')
                    for keyword in route_keywords:
                        keyword = keyword.strip()
                        if keyword:
                            print(f"Debug: Processing keyword '{keyword}'")
                            # 如果jieba可用，对关键词进行分词
                            if JIEBA_AVAILABLE:
                                # 对单个关键词进行分词，提取更精细的词汇
                                words = pseg.cut(keyword)
                                for word, flag in words:
                                    word = word.strip()
                                    # 只保留长度大于1且有意义的词
                                    if len(word) > 1:
                                        # 词性过滤：n(名词), nr(人名), ns(地名), nt(机构名), nz(其他专名), v(动词), a(形容词), i(成语)
                                        if flag.startswith(('n', 'nr', 'ns', 'nt', 'nz', 'v', 'a', 'i')):
                                            if word not in ['的', '和', '与', '及', '及', '或', '是', '在', '有', '等', '了', '都', '将', '把', '被', '由', '从', '向', '对', '关于']:
                                                all_keywords.append(word)
                                                print(f"Debug: Added word '{word}' with flag '{flag}'")
                            else:
                                # 如果jieba不可用，直接添加原关键词
                                all_keywords.append(keyword)
                                print(f"Debug: Using original keyword (jieba unavailable): {keyword}")
            except Route.DoesNotExist:
                print(f"Debug: Route with ID {utr.route_id} does not exist")
                continue
        
        # 去重并保持顺序
        seen = set()
        unique_keywords = []
        for kw in all_keywords:
            if kw not in seen:
                seen.add(kw)
                unique_keywords.append(kw)
        
        print(f"Debug: Final keywords list: {unique_keywords}")
        
        # 限制关键词数量
        keywords = unique_keywords[:20] if unique_keywords else []
        
        return JsonResponse({'keywords': keywords})
    except Exception as e:
        print(f"Exception in get_user_profile_keywords: {str(e)}")
        import traceback
        traceback.print_exc()  # 打印完整错误堆栈
        return JsonResponse({'keywords': [], 'error': str(e)})
@never_cache
def get_popular_routes(request):
    """
    AJAX视图：获取热门路线
    """
    import random
    try:
        from route.models import Route
        # 获取所有路线并随机打乱，返回12个
        all_routes = list(Route.objects.all())
        random.shuffle(all_routes)
        popular_routes = all_routes[:12]  # 返回12个路线用于3行x4列展示
        
        print(f"Debug: get_popular_routes found {len(popular_routes)} routes")
        
        # 将路线对象转换为字典格式
        routes_data = []
        for route in popular_routes:
            routes_data.append({
                'route_id': route.route_id,
                'route_name': route.route_name,
                'picture': route.picture,
                'destination': route.destination,
                'destination_large': route.destinationLarge,
                'click_sum': route.click_sum,
                'keywords': route.keywords
            })
        
        # 设置响应头防止缓存
        response = JsonResponse({'popular_routes': routes_data})
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        return response
    except Exception as e:
        print(f"Debug: Exception in get_popular_routes: {str(e)}")
        response = JsonResponse({'popular_routes': []})
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        return response

def popular_routes_view(request):
    """
    热门推荐页面视图
    """
    try:
        from route.models import Route
        # 获取点击量最高的路线，按点击量降序排列
        all_routes = Route.objects.order_by('-click_sum')
        
        # 按destinationLarge分类路线
        categorized_routes = {}
        # 定义分类标签
        categories = ['出境长线', '出境短线', '国内长线', '周边']
        
        for category in categories:
            categorized_routes[category] = []
        
        # 定义分类标签
        categories = ['出境长线', '出境短线', '国内长线', '周边']
        
        # 按destinationLarge分类路线，直接查询并限制前6个
        for category in categories:
            category_routes = Route.objects.filter(destinationLarge=category).order_by('-click_sum')[:6]
            categorized_routes[category] = list(category_routes)
        
        # 定义出境长线的子分类关键词
        outbound_long_subcategories = {
            '欧洲深度': ['法国', '意大利', '德国', '瑞士', '奥地利', '荷兰', '比利时', '西班牙', '葡萄牙', '希腊', '罗马', '伦敦', '巴黎', '柏林', '维也纳', '阿姆斯特丹', '马德里', '巴塞罗那', '雅典', '圣托里尼', '挪威', '瑞典', '丹麦', '芬兰', '冰岛', '捷克', '匈牙利', '波兰', '俄罗斯', '英国'],
            '南亚': ['印度', '泰国', '越南', '柬埔寨', '缅甸', '马来西亚', '新加坡', '印尼', '菲律宾'],
            '韩国': ['韩国', '首尔', '济州岛', '釜山'],
            '日本': ['日本', '东京', '大阪', '京都', '北海道', '冲绳', '富士山', '奈良', '神户', '福冈', '广岛']
        }
        
        # 定义出境短线的子分类关键词
        outbound_short_subcategories = {
            '马尔代夫': ['马尔代夫'],
            '新加坡': ['新加坡'],
            '曼谷': ['曼谷', '泰国'],
            '港澳': ['香港', '澳门', '港澳']
        }
        
        # 动态搜索子分类路线
        subcategory_routes = {}
        
        # 处理出境长线子分类
        for subcat, keywords in outbound_long_subcategories.items():
            # 构建查询条件，搜索destination中包含任一关键词的路线
            from django.db.models import Q
            q_objects = Q()
            for keyword in keywords:
                q_objects |= Q(destination__icontains=keyword)
            
            # 查询destination中包含关键词的路线，按点击量排序，取前20个以确保有足够的路线
            subcat_routes = Route.objects.filter(
                q_objects
            ).order_by('-click_sum')[:20]
            
            # 按destination分组，每组取点击量最高的路线，最多10个（5x2）
            dest_groups = {}
            for route in subcat_routes:
                if route.destination not in dest_groups:
                    dest_groups[route.destination] = []
                dest_groups[route.destination].append(route)
            
            # 每个destination只取点击量最高的路线
            selected_routes = []
            for dest, routes in dest_groups.items():
                # 按点击量排序，取最高的
                routes.sort(key=lambda x: x.click_sum, reverse=True)
                selected_routes.append(routes[0])
            
            # 如果按destination分组后的路线少于10个，补充原始查询结果中其他路线
            if len(selected_routes) < 10:
                # 添加原始查询结果中未被选中的路线（可能来自已选目的地但点击量较低的路线）
                selected_route_ids = {route.route_id for route in selected_routes}
                for route in subcat_routes:
                    if route.route_id not in selected_route_ids and len(selected_routes) < 10:
                        selected_routes.append(route)
            
            # 最终按点击量排序并限制为最多10条
            selected_routes.sort(key=lambda x: x.click_sum, reverse=True)
            subcategory_routes[subcat] = selected_routes[:10]
        
        # 处理出境短线子分类
        for subcat, keywords in outbound_short_subcategories.items():
            # 构建查询条件，搜索destination中包含任一关键词的路线
            from django.db.models import Q
            q_objects = Q()
            for keyword in keywords:
                q_objects |= Q(destination__icontains=keyword)
            
            # 查询destination中包含关键词的路线，按点击量排序，取前20个以确保有足够的路线
            subcat_routes = Route.objects.filter(
                q_objects
            ).order_by('-click_sum')[:20]
            
            # 按destination分组，每组取点击量最高的路线，最多10个（5x2）
            dest_groups = {}
            for route in subcat_routes:
                if route.destination not in dest_groups:
                    dest_groups[route.destination] = []
                dest_groups[route.destination].append(route)
            
            # 每个destination只取点击量最高的路线
            selected_routes = []
            for dest, routes in dest_groups.items():
                # 按点击量排序，取最高的
                routes.sort(key=lambda x: x.click_sum, reverse=True)
                selected_routes.append(routes[0])
            
            # 如果按destination分组后的路线少于10个，补充原始查询结果中其他路线
            if len(selected_routes) < 10:
                # 添加原始查询结果中未被选中的路线（可能来自已选目的地但点击量较低的路线）
                selected_route_ids = {route.route_id for route in selected_routes}
                for route in subcat_routes:
                    if route.route_id not in selected_route_ids and len(selected_routes) < 10:
                        selected_routes.append(route)
            
            # 最终按点击量排序并限制为最多10条
            selected_routes.sort(key=lambda x: x.click_sum, reverse=True)
            subcategory_routes[subcat] = selected_routes[:10]
        
        # 定义国内长线的子分类关键词
        domestic_long_subcategories = {
            '云南': ['云南', '昆明', '大理', '丽江', '香格里拉', '西双版纳'],
            '西藏': ['西藏', '拉萨', '林芝', '日喀则', '阿里', '山南'],
            '陕西': ['陕西', '西安', '华山', '兵马俑', '延安', '咸阳'],
            '广西': ['广西', '桂林', '阳朔', '南宁', '柳州', '北海']
        }
        
        # 处理国内长线子分类
        for subcat, keywords in domestic_long_subcategories.items():
            # 构建查询条件，搜索destination中包含任一关键词的路线
            from django.db.models import Q
            q_objects = Q()
            for keyword in keywords:
                q_objects |= Q(destination__icontains=keyword)
            
            # 查询destination中包含关键词的路线，按点击量排序，取前20个以确保有足够的路线
            subcat_routes = Route.objects.filter(
                q_objects
            ).order_by('-click_sum')[:20]
            
            # 按destination分组，每组取点击量最高的路线，最多10个（5x2）
            dest_groups = {}
            for route in subcat_routes:
                if route.destination not in dest_groups:
                    dest_groups[route.destination] = []
                dest_groups[route.destination].append(route)
            
            # 每个destination只取点击量最高的路线
            selected_routes = []
            for dest, routes in dest_groups.items():
                # 按点击量排序，取最高的
                routes.sort(key=lambda x: x.click_sum, reverse=True)
                selected_routes.append(routes[0])
            
            # 如果按destination分组后的路线少于10个，补充原始查询结果中其他路线
            if len(selected_routes) < 10:
                # 添加原始查询结果中未被选中的路线（可能来自已选目的地但点击量较低的路线）
                selected_route_ids = {route.route_id for route in selected_routes}
                for route in subcat_routes:
                    if route.route_id not in selected_route_ids and len(selected_routes) < 10:
                        selected_routes.append(route)
            
            # 最终按点击量排序并限制为最多10条
            selected_routes.sort(key=lambda x: x.click_sum, reverse=True)
            subcategory_routes[subcat] = selected_routes[:10]
        
        # 定义周边的子分类关键词
        surrounding_subcategories = {
            '华东': ['华东A', '华东B', '华东C', '华东D', '华东E', '华东'],
            '成都': ['成都周边', '成都'],
            '重庆': ['重庆周边', '重庆'],
            '深圳': ['深圳周边M', '深圳']
        }
        
        # 处理周边子分类
        for subcat, keywords in surrounding_subcategories.items():
            # 构建查询条件，搜索destination中包含任一关键词的路线
            from django.db.models import Q
            q_objects = Q()
            for keyword in keywords:
                q_objects |= Q(destination__icontains=keyword)
            
            # 查询destination中包含关键词的路线，按点击量排序，取前20个以确保有足够的路线
            subcat_routes = Route.objects.filter(
                q_objects
            ).order_by('-click_sum')[:20]
            
            # 按destination分组，每组取点击量最高的路线，最多10个（5x2）
            dest_groups = {}
            for route in subcat_routes:
                if route.destination not in dest_groups:
                    dest_groups[route.destination] = []
                dest_groups[route.destination].append(route)
            
            # 每个destination只取点击量最高的路线
            selected_routes = []
            for dest, routes in dest_groups.items():
                # 按点击量排序，取最高的
                routes.sort(key=lambda x: x.click_sum, reverse=True)
                selected_routes.append(routes[0])
            
            # 如果按destination分组后的路线少于10个，补充原始查询结果中其他路线
            if len(selected_routes) < 10:
                # 添加原始查询结果中未被选中的路线（可能来自已选目的地但点击量较低的路线）
                selected_route_ids = {route.route_id for route in selected_routes}
                for route in subcat_routes:
                    if route.route_id not in selected_route_ids and len(selected_routes) < 10:
                        selected_routes.append(route)
            
            # 最终按点击量排序并限制为最多10条
            selected_routes.sort(key=lambda x: x.click_sum, reverse=True)
            subcategory_routes[subcat] = selected_routes[:10]
        

        
        print(f"Debug: popular_routes_view categorized routes: { {k: len(v) for k, v in categorized_routes.items()} }")
        print(f"Debug: popular_routes_view subcategory routes: { {k: len(v) for k, v in subcategory_routes.items()} }")
        
        return render(request, 'users/popular_routes.html', {
            'categorized_routes': categorized_routes,
            'subcategory_routes': subcategory_routes,
            'categories': categories,
            'username': request.session.get('username', '')
        })
    except Exception as e:
        print(f"Debug: Exception in popular_routes_view: {str(e)}")
        categories = ['出境长线', '出境短线', '国内长线', '周边']
        return render(request, 'users/popular_routes.html', {
            'categorized_routes': {cat: [] for cat in categories},
            'categories': categories,
            'username': request.session.get('username', '')
        })

@never_cache
@require_http_methods(["GET"])
def get_recommendations(request):
    """
    AJAX视图：获取新的推荐路线 
    推荐逻辑： 
    1. 先查询用户点击最高的路线 
    2. 找到该路线对应的目的地 
    3. 找到该目的地的其他路线作为推荐 
    4. 若路线不足，则选择点击量高的路线补足 
    """
    import random
    
    try:
        from route.models import Route, UserRouteClean
        
        # 检查用户是否已登录 
        user_id = request.session.get('user_id') 
        print(f"Debug: User ID = {user_id}") 
        
        recommended_routes = [] 
        TARGET_ROUTES_COUNT = 8  # 修改目标路线数为8个
        
        if user_id: 
            # 获取用户点击最多的路线 
            try: 
                # 获取用户点击次数最多的多条路线，而不仅仅是一条
                user_top_routes = UserRouteClean.objects.filter( 
                    user_id=user_id 
                ).order_by('-click_count')[:5]  # 获取前5条最高点击路线
                
                print(f"Debug: Found {user_top_routes.count()} user routes") 
                
                if user_top_routes.exists(): 
                    # 获取这些路线的目的地
                    destinations = set()
                    route_ids_to_exclude = set()
                    
                    for user_route in user_top_routes:
                        print(f"Debug: Processing route ID = {user_route.route_id}, Click Count = {user_route.click_count}")
                        route_ids_to_exclude.add(user_route.route_id)
                        
                        # 获取该路线的详细信息 
                        try: 
                            top_route_detail = Route.objects.get(route_id=user_route.route_id) 
                            print(f"Debug: Top route destination = {top_route_detail.destination}")
                            destinations.add(top_route_detail.destination)
                        except Route.DoesNotExist: 
                            print(f"Debug: Route with ID {user_route.route_id} does not exist") 
                            continue
                    
                    # 获取相同目的地的其他路线（排除用户已经点击过的路线） 
                    if destinations:
                        destination_routes = Route.objects.filter( 
                            destination__in=list(destinations)
                        ).exclude( 
                            route_id__in=route_ids_to_exclude 
                        ).order_by('-click_sum')
                        
                        # 转换为列表并打乱顺序，取前10条
                        destination_routes_list = list(destination_routes) 
                        random.shuffle(destination_routes_list) 
                        destination_routes_final = destination_routes_list[:12]  # 取更多路线
                        
                        print(f"Debug: Found {len(destination_routes_final)} destination routes") 
                        
                        recommended_routes = destination_routes_final 
                    
                    # 如果基于目的地的推荐路线不足目标数量，补充热门路线 
                    if len(recommended_routes) < TARGET_ROUTES_COUNT: 
                        # 获取热门路线，排除已有的路线 
                        existing_route_ids = set([r.route_id for r in recommended_routes])
                        existing_route_ids.update(route_ids_to_exclude)
                        
                        # 获取额外的热门路线 
                        remaining_routes = Route.objects.exclude( 
                            route_id__in=list(existing_route_ids) 
                        ).order_by('-click_sum')[:12]  # 获取更多路线
                        
                        additional_routes = list(remaining_routes)
                        
                        print(f"Debug: Adding {len(additional_routes)} additional routes to fill up") 
                        
                        recommended_routes.extend(additional_routes) 
                        
                        # 再次打乱顺序，确保混合均匀
                        random.shuffle(recommended_routes)
                        
                        # 最终选择目标数量的路线
                        recommended_routes = recommended_routes[:TARGET_ROUTES_COUNT]
                else: 
                    print("Debug: No user routes found, using popular routes") 
                    # 如果用户没有任何点击记录，使用热门路线 
                    popular_routes = Route.objects.order_by('-click_sum')[:TARGET_ROUTES_COUNT]
                    recommended_routes = list(popular_routes) 
            except Exception as e: 
                print(f"Debug: Error in user-based recommendation: {str(e)}")
                import traceback
                traceback.print_exc()  # 输出完整的错误堆栈
                # 如果基于用户行为的推荐失败，使用热门路线 
                popular_routes = Route.objects.order_by('-click_sum')[:TARGET_ROUTES_COUNT]
                recommended_routes = list(popular_routes)
        else: 
            print("Debug: No user logged in, using popular routes") 
            # 如果用户未登录，使用热门路线 
            popular_routes = Route.objects.order_by('-click_sum')[:TARGET_ROUTES_COUNT]
            recommended_routes = list(popular_routes)
        
        print(f"Debug: Total recommended routes before final check = {len(recommended_routes)}") 
        
        # 确保恰好返回目标数量的路线，如果不够则随机补充
        if len(recommended_routes) < TARGET_ROUTES_COUNT:
            all_routes_set = set(Route.objects.all())
            current_route_ids = {r.route_id for r in recommended_routes}
            remaining_routes = [r for r in all_routes_set if r.route_id not in current_route_ids]
            
            # 随机选择补充路线
            random.shuffle(remaining_routes)
            needed = TARGET_ROUTES_COUNT - len(recommended_routes)
            recommended_routes.extend(remaining_routes[:needed])
            print(f"Debug: Added {needed} more routes to reach {TARGET_ROUTES_COUNT} total")
        
        # 确保不超过目标数量的路线 
        recommended_routes = recommended_routes[:TARGET_ROUTES_COUNT] 
        
        print(f"Debug: Final recommended routes count = {len(recommended_routes)}")
        
        # 将路线对象转换为字典格式 
        routes_data = [] 
        for route in recommended_routes: 
            # 确保字段名称一致
            routes_data.append({ 
                'route_id': route.route_id, 
                'route_name': route.route_name.replace('<', '').replace('>', ''),  # 过滤特殊字符
                'picture': route.picture, 
                'destination': route.destination, 
                'destination_large': getattr(route, 'destinationLarge', ''),  # 使用getattr避免属性不存在的错误
                'click_sum': route.click_sum, 
                'keywords': route.keywords 
            }) 
        
        print(f"Debug: Returning {len(routes_data)} routes") 
        
        # 设置响应头防止缓存 
        response = JsonResponse({'recommended_routes': routes_data}) 
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate' 
        response['Pragma'] = 'no-cache' 
        response['Expires'] = '0' 
        return response 
    except Exception as e: 
        # 记录错误信息，返回空列表 
        print(f"Debug: Exception in get_recommendations: {str(e)}")
        import traceback
        traceback.print_exc()  # 输出完整的错误堆栈
        response = JsonResponse({'recommended_routes': []}) 
        response['Cache-Control'] = 'no-cache, no-store, must-revalidate' 
        response['Pragma'] = 'no-cache' 
        response['Expires'] = '0' 
        return response

def load_image_as_mask(image_path, size=(800, 600)):
    """
    从图片文件加载掩码，处理彩色图片，并反转掩码，大幅放大飞机形状
    """
    try:
        # 打开图片
        img = Image.open(image_path).convert('RGBA')  # 转换为RGBA模式
        # 大幅调整图片大小，放大到画布的95%
        img = img.resize((int(size[0] * 0.95), int(size[1] * 0.95)))
        # 将放大的图片居中放置在画布上
        canvas = Image.new('RGBA', size, (0, 0, 0, 0))  # 创建透明画布
        offset = ((size[0] - img.size[0]) // 2, (size[1] - img.size[1]) // 2)  # 居中偏移
        canvas.paste(img, offset)
        img = canvas
        # 转换为numpy数组
        img_array = np.array(img)
        
        # 如果图片有alpha通道，使用alpha通道作为掩码
        if img_array.shape[2] == 4:  # RGBA
            alpha_channel = img_array[:, :, 3]  # 提取alpha通道
            # 将alpha值大于50的区域设为0（黑色），其余设为255（白色）
            # 使用更低的阈值，以包含更多区域
            mask_array = np.where(alpha_channel > 50, 0, 255).astype(np.uint8)
        else:  # RGB
            # 对于RGB图片，我们转换为灰度图，然后进行二值化
            # 计算灰度值
            gray = np.dot(img_array[...,:3], [0.299, 0.587, 0.114])
            # 使用更宽松的阈值来检测飞机区域
            mask_array = np.where(gray > 30, 0, 255).astype(np.uint8)
        
        return mask_array
    except Exception as e:
        print(f"加载掩码图片失败: {str(e)}")
        # 如果加载失败，返回一个默认的圆形掩码
        width, height = size
        mask = np.zeros((height, width), dtype=np.uint8)
        center_x, center_y = width // 2, height // 2
        radius = min(width, height) // 3
        y, x = np.ogrid[:height, :width]
        circle_mask = (x - center_x)**2 + (y - center_y)**2 <= radius**2
        mask[circle_mask] = 255
        return mask
@require_http_methods(["GET"])
def get_user_stylecloud(request):
    """
    生成用户画像词云图片 (使用wordcloud库，使用飞机图片作为掩码)
    """
    user_id = request.session.get('user_id')
    
    if not user_id:
        # 返回一个提示用户登录的SVG图片
        svg_content = '''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300">
            <rect width="100%" height="100%" fill="#f0f0f0"/>
            <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" 
                  font-family="Arial" font-size="14px" fill="#666">请先登录以查看用户画像</text>
        </svg>'''
        response = HttpResponse(svg_content, content_type='image/svg+xml')
        return response

    try:
        # 获取用户画像关键词
        user_top_routes = UserRouteClean.objects.filter(
            user_id=user_id
        ).order_by('-click_count')[:2]  # 获取点击数最高的2条路线
        
        all_keywords = []
        for utr in user_top_routes:
            try:
                route = Route.objects.get(route_id=utr.route_id)
                if route.keywords:
                    # 使用顿号分割所有关键词
                    route_keywords = route.keywords.split('、')
                    for keyword in route_keywords:
                        keyword = keyword.strip()
                        if keyword:
                            # 对关键词进行更精细的分词
                            words = pseg.cut(keyword)
                            for word, flag in words:
                                word = word.strip()
                                # 只保留长度大于1且有意义的词
                                if len(word) > 1:
                                    # 词性过滤：n(名词), nr(人名), ns(地名), nt(机构名), nz(其他专名), v(动词), a(形容词), i(成语)
                                    if flag.startswith(('n', 'nr', 'ns', 'nt', 'nz', 'v', 'a', 'i')):
                                        if word not in ['的', '和', '与', '及', '及', '或', '是', '在', '有', '等', '了', '都', '将', '把', '被', '由', '从', '向', '对', '关于']:
                                            all_keywords.append(word)
            except Route.DoesNotExist:
                continue
        
        # 去重并保持顺序
        seen = set()
        unique_keywords = []
        for kw in all_keywords:
            if kw not in seen:
                seen.add(kw)
                unique_keywords.append(kw)
        
        # 限制关键词数量
        keywords = unique_keywords[:100] if unique_keywords else []  # 增加关键词数量
        
        if not keywords:
            # 如果没有关键词，返回提示信息
            svg_content = '''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300">
                <rect width="100%" height="100%" fill="#f0f0f0"/>
                <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" 
                      font-family="Arial" font-size="14px" fill="#666">暂无用户行为数据</text>
            </svg>'''
            response = HttpResponse(svg_content, content_type='image/svg+xml')
            return response

        # 生成分词文本
        text = ' '.join(keywords * 3)  # 重复关键词以增加密度
        
        # 使用飞机图片作为掩码
        plane_image_path = os.path.join(settings.STATICFILES_DIRS[0], 'image', 'plane-solid.png')
        mask_array = load_image_as_mask(plane_image_path, (800, 600))
        
        # 尝试使用支持中文的字体
        font_paths = [
            'C:/Windows/Fonts/msyh.ttc',      # 微软雅黑 - Windows
            'C:/Windows/Fonts/simsun.ttc',    # 宋体 - Windows
            'C:/Windows/Fonts/msyhbd.ttc',    # 微软雅黑粗体 - Windows
            '/System/Library/Fonts/PingFang.ttc',  # macOS
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',  # Linux
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',   # Linux 文泉驿
        ]
        
        font_path = None
        for path in font_paths:
            if os.path.exists(path):
                font_path = path
                break
        
        # 创建词云对象，使用飞机图片作为掩码，调整参数以更好填充
        # 创建词云对象，使用飞机图片作为掩码，调整参数以增大字体和填充效果
        # 创建词云对象，使用飞机图片作为掩码，进一步调整参数以增大字体和填充效果
        if font_path:
            wc = WordCloud(
                font_path=font_path,
                width=1000,  # 增加宽度
                height=800,  # 增加高度
                background_color='white',
                max_words=200,  # 进一步增加最大单词数
                mask=mask_array,
                colormap='Set3',
                margin=1,  # 减少间距以增加密度
                relative_scaling=0.7,  # 增加相对缩放
                min_font_size=15,  # 进一步增加最小字体大小
                max_font_size=80,  # 进一步增加最大字体大小
                random_state=42,
                repeat=True,  # 允许重复单词以增加密度
                collocations=False,  # 不使用词组搭配
                scale=3,  # 进一步增加整体缩放比例
                min_word_length=2  # 设置最小单词长度
            )
        else:
            wc = WordCloud(
                width=1000,  # 增加宽度
                height=800,  # 增加高度
                background_color='white',
                max_words=200,  # 进一步增加最大单词数
                mask=mask_array,
                colormap='Set3',
                margin=1,  # 减少间距以增加密度
                relative_scaling=0.7,  # 增加相对缩放
                min_font_size=15,  # 进一步增加最小字体大小
                max_font_size=80,  # 进一步增加最大字体大小
                random_state=42,
                repeat=True,  # 允许重复单词以增加密度
                collocations=False,  # 不使用词组搭配
                scale=3,  # 进一步增加整体缩放比例
                min_word_length=2  # 设置最小单词长度
            )
        
        # 生成词云
        wc.generate(text)
        
        # 创建临时文件
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
        temp_file.close()
        
        # 保存词云到临时文件
        wc.to_file(temp_file.name)
        
        # 读取并返回图片
        with open(temp_file.name, 'rb') as f:
            image_data = f.read()
        
        # 设置定时删除临时文件
        def cleanup():
            import time
            time.sleep(30)  # 30秒后删除文件
            try:
                os.remove(temp_file.name)
            except:
                pass
        
        cleanup_thread = threading.Thread(target=cleanup)
        cleanup_thread.daemon = True
        cleanup_thread.start()
        
        response = HttpResponse(image_data, content_type='image/png')
        response['Content-Disposition'] = 'inline; filename="user_profile_cloud.png"'
        return response
        
    except Exception as e:
        print(f"Error generating wordcloud: {str(e)}")
        import traceback
        traceback.print_exc()  # 打印完整错误堆栈
        
        # 返回错误提示
        svg_content = f'''<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300">
            <rect width="100%" height="100%" fill="#f0f0f0"/>
            <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" 
                  font-family="Arial" font-size="14px" fill="#666">生成用户画像失败: {str(e)}</text>
        </svg>'''
        response = HttpResponse(svg_content, content_type='image/svg+xml')
        return response
    

@require_http_methods(["GET"])
def get_user_knowledge_graph(request):
    """
    获取用户知识图谱数据
    结构：用户 -> 用户浏览过的路线 -> 路线的目的地 -> 目的地的其他路线 -> 其他用户（少量）
    """
    user_id = request.session.get('user_id')
    
    if not user_id:
        return JsonResponse({
            'nodes': [],
            'links': [],
            'message': '用户未登录'
        })
    
    try:
        from route.models import Route, UserRouteClean
        from users.models import UserProfile  # 使用UserProfile模型
        
        nodes = []
        links = []
        
        # 添加当前用户节点
        try:
            current_user = UserProfile.objects.get(user_id=user_id)  # 使用UserProfile的user_id字段
            nodes.append({"id": f"user_{user_id}", "label": "当前用户", "group": 1})
        except UserProfile.DoesNotExist:
            return JsonResponse({
                'nodes': [],
                'links': [],
                'message': '用户不存在'
            })
        
        # 获取用户浏览过的路线
        user_routes = UserRouteClean.objects.filter(user_id=user_id).order_by('-click_count')[:5]
        
        for user_route in user_routes:
            try:
                route = Route.objects.get(route_id=user_route.route_id)
                
                # 添加路线节点
                route_node_id = f"route_{route.route_id}"
                if not any(node['id'] == route_node_id for node in nodes):
                    nodes.append({"id": route_node_id, "label": route.route_name[:10], "group": 2})
                
                # 连接用户到路线
                links.append({"source": f"user_{user_id}", "target": route_node_id, "value": user_route.click_count})
                
                # 添加目的地节点
                dest_node_id = f"dest_{route.destination}"
                if not any(node['id'] == dest_node_id for node in nodes):
                    nodes.append({"id": dest_node_id, "label": route.destination, "group": 3})
                
                # 连接路线到目的地
                links.append({"source": route_node_id, "target": dest_node_id, "value": 3})
                
                # 获取同一目的地的其他路线（增加数量以突出路线关系）
                other_routes = Route.objects.filter(destination=route.destination).exclude(route_id=route.route_id)[:5]
                for other_route in other_routes:
                    other_route_node_id = f"route_{other_route.route_id}"
                    if not any(node['id'] == other_route_node_id for node in nodes):
                        nodes.append({"id": other_route_node_id, "label": other_route.route_name[:10], "group": 2})  # 同样归类为路线组
                
                    # 连接目的地到其他路线
                    links.append({"source": dest_node_id, "target": other_route_node_id, "value": 2})
                    
                    # 检查当前目的地是否已经有相似用户节点
                    destination_similar_user_exists = any(
                        node['id'].startswith('other_user_') and 
                        any(
                            (link['source'] == dest_node_id and link['target'] == node['id']) or 
                            (link['target'] == dest_node_id and link['source'] == node['id'])
                            for link in links
                        )
                        for node in nodes if node['group'] == 4
                    )
                    
                    # 如果当前目的地还没有相似用户，则添加一个
                    if not destination_similar_user_exists:
                        # 查找浏览过这条路线的其他用户
                        other_user_ids = UserRouteClean.objects.filter(
                            route_id=other_route.route_id
                        ).exclude(
                            user_id=user_id
                        ).values_list('user_id', flat=True)[:1]  # 只取1个其他用户
                        
                        if other_user_ids:
                            other_user_id = list(other_user_ids)[0]  # 取第一个用户
                            other_user_node_id = f"other_user_{other_user_id}"
                            
                            if not any(node['id'] == other_user_node_id for node in nodes):
                                nodes.append({"id": other_user_node_id, "label": f"{route.destination[:6]}相似用户", "group": 4})  # 归类为相似用户组，标签使用目的地名
                                
                                # 连接目的地到其他用户
                                links.append({"source": dest_node_id, "target": other_user_node_id, "value": 1})
                                
                                # 连接当前用户到其他用户（通过共同兴趣）
                                links.append({"source": f"user_{user_id}", "target": other_user_node_id, "value": 1, "dashed": True})
                
            except Route.DoesNotExist:
                continue
        
        # 添加连接到共同目的地的其他路线（如果前面没有添加完）
        visited_destinations = set()
        for node in nodes:
            if node['id'].startswith('dest_'):
                dest_name = node['id'][5:]  # 移除 'dest_' 前缀
                if dest_name not in visited_destinations:
                    visited_destinations.add(dest_name)
                    try:
                        dest_other_routes = Route.objects.filter(destination=dest_name).exclude(
                            route_id__in=[ur.route_id for ur in user_routes]
                        )[:3]  # 获取用户未浏览过的其他路线
                        
                        for dest_route in dest_other_routes:
                            dest_route_node_id = f"route_{dest_route.route_id}"
                            if not any(node['id'] == dest_route_node_id for node in nodes):
                                nodes.append({"id": dest_route_node_id, "label": dest_route.route_name[:10], "group": 2})  # 归类为路线组
                            
                            links.append({"source": node['id'], "target": dest_route_node_id, "value": 2})
                    except Exception as e:
                        print(f"Error processing destination {dest_name}: {str(e)}")
                        continue
        
        return JsonResponse({
            'nodes': nodes,
            'links': links
        })
    except Exception as e:
        print(f"Unexpected error in get_user_knowledge_graph: {str(e)}")
        return JsonResponse({
            'nodes': [],
            'links': [],
            'message': '系统错误'
        })


def search_routes(request):
    """搜索景点"""
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    query = request.GET.get('q', '').strip()
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 10))
    
    if not query:
        # 如果没有查询条件，则返回所有景点
        from route.models import Route
        all_routes = Route.objects.all().order_by('route_name')
    else:
        # 根据景点名称或目的地搜索
        from route.models import Route
        all_routes = Route.objects.filter(
            Q(route_name__icontains=query) | Q(destination__icontains=query)
        ).order_by('route_name')
    
    paginator = Paginator(all_routes, per_page)
    routes = paginator.get_page(page)
    
    routes_data = []
    for route in routes:
        routes_data.append({
            'route_id': route.route_id,
            'route_name': route.route_name,
            'destination': route.destination,
            'click_sum': route.click_sum
        })
    
    return JsonResponse({
        'success': True,
        'routes': routes_data,
        'has_previous': routes.has_previous(),
        'has_next': routes.has_next(),
        'current_page': routes.number,
        'total_pages': routes.paginator.num_pages,
        'total_count': all_routes.count()
    })


def profile_view(request):
    '''
    个人中心页面视图
    '''
    user_id = request.session.get('user_id')
    
    if not user_id:
        return redirect('/users/login/')
    
    try:
        user_profile = UserProfile.objects.get(user_id=user_id)
        username = user_profile.user_name
        
        # 获取用户的浏览记录，按更新时间倒序排列
        browsing_records = UserRouteClean.objects.filter(user_id=user_id).order_by('-updated_at')
        
        # 分页处理
        from django.core.paginator import Paginator
        paginator = Paginator(browsing_records, 10)  # 每页10条记录
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        browsing_history = []
        for record in page_obj:
            try:
                route = Route.objects.get(route_id=record.route_id)
                browsing_history.append({
                    'route': route,
                    'click_count': record.click_count,
                    'updated_at': record.updated_at,
                })
            except Route.DoesNotExist:
                continue
        
        # 获取用户的预订信息
        user_bookings = UserOrder.objects.filter(user_id=user_id).order_by('-booking_time')
        
        # 获取相关的路线信息
        bookings = []
        for booking in user_bookings:
            try:
                route = Route.objects.get(route_id=booking.route_id)
                booking_info = {
                    'id': booking.id,
                    'route': route,
                    'booking_time': booking.booking_time,
                    'num_people': booking.num_people
                }
                bookings.append(booking_info)
            except Route.DoesNotExist:
                # 如果路线不存在，跳过该预订
                continue
        
    except UserProfile.DoesNotExist:
        return redirect('/users/login/')
    
    context = {
        'username': username,
        'browsing_history': browsing_history,
        'bookings': bookings,
        'page_obj': page_obj  # 添加分页对象
    }
    
    return render(request, 'users/profile.html', context)


@csrf_exempt
def cancel_booking(request):
    '''
    取消预订视图
    '''
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '仅支持POST请求'}, status=405)
    
    user_id = request.session.get('user_id')
    
    if not user_id:
        return JsonResponse({'success': False, 'message': '用户未登录'}, status=401)
    
    try:
        data = json.loads(request.body)
        booking_id = data.get('booking_id')
        
        if not booking_id:
            return JsonResponse({'success': False, 'message': '缺少预订ID'}, status=400)
        
        # 检查预订是否存在且属于当前用户
        try:
            booking = UserOrder.objects.get(id=booking_id, user_id=user_id)
        except UserOrder.DoesNotExist:
            return JsonResponse({'success': False, 'message': '预订不存在或不属于当前用户'}, status=404)
        
        # 删除预订
        booking.delete()
        
        return JsonResponse({'success': True, 'message': '预订已取消'})
    
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': '无效的JSON数据'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'message': f'取消预订失败: {str(e)}'}, status=500)


def change_password_view(request):
    '''
    修改密码视图
    '''
    if request.method == 'POST':
        user_id = request.session.get('user_id')
        
        if not user_id:
            from django.contrib import messages
            messages.error(request, '请先登录！')
            return redirect('/users/login/')
        
        old_password = request.POST.get('old_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        
        if new_password != confirm_password:
            from django.contrib import messages
            messages.error(request, '新密码和确认密码不匹配！')
            return redirect('/profile/')
        
        if len(new_password) < 6:
            from django.contrib import messages
            messages.error(request, '密码长度至少为6位！')
            return redirect('/profile/')
        
        try:
            user_profile = UserProfile.objects.get(user_id=user_id)
            
            # 验证旧密码（这里假设密码是明文存储的，实际应用中应该是加密存储）
            if user_profile.password != old_password:
                from django.contrib import messages
                messages.error(request, '当前密码错误！')
                return redirect('/profile/')
            
            # 更新密码
            user_profile.password = new_password
            user_profile.save()
            
            from django.contrib import messages
            messages.success(request, '密码修改成功！')
            
        except UserProfile.DoesNotExist:
            from django.contrib import messages
            messages.error(request, '用户不存在！')
        
        return redirect('/profile/')
    
    return redirect('/profile/')


def admin_dashboard_view(request):
    '''
    管理员仪表盘视图
    '''
    # 检查用户是否为管理员
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        from django.contrib import messages
        messages.error(request, '您没有权限访问管理员页面！')
        return redirect('/users/login/')
    
    # 获取统计数据
    total_users = UserProfile.objects.count()
    total_routes = Route.objects.count()
    total_clicks = Route.objects.aggregate(total=Sum('click_sum'))['total'] or 0
    
    # 获取用户和路线数据
    users = UserProfile.objects.all()[:10]  # 获取前10个用户
    routes = Route.objects.order_by('-click_sum')[:10]  # 获取点击量前10的路线
    
    context = {
        'total_users': total_users,
        'total_routes': total_routes,
        'total_clicks': total_clicks,
        'users': users,
        'routes': routes
    }
    
    return render(request, 'users/admin_dashboard.html', context)


def get_heatmap_data(request):
    '''
    获取热度热力图数据
    '''
    # 获取点击量最高的目的地
    heatmap_data = Route.objects.values('destination') \
        .annotate(total_clicks=Sum('click_sum')) \
        .order_by('-total_clicks')[:10]
    
    destinations = [item['destination'] for item in heatmap_data]
    clicks = [item['total_clicks'] for item in heatmap_data]
    
    return JsonResponse({
        'destinations': destinations,
        'clicks': clicks
    })


def get_wordcloud_data(request):
    '''
    获取词云数据，使用与用户画像模块相同的关键词处理方式
    '''
    # 获取热度前10的路线
    popular_routes = Route.objects.order_by('-click_sum')[:10]
    
    # 提取所有路线的关键词，使用与用户画像模块类似的处理方式
    all_keywords = []
    for route in popular_routes:
        if route.keywords:
            # 使用顿号分割所有关键词
            route_keywords = route.keywords.split('、')
            for keyword in route_keywords:
                keyword = keyword.strip()
                if keyword:
                    # 对关键词进行更精细的分词
                    if jieba and pseg:
                        words = pseg.cut(keyword)
                        for word, flag in words:
                            word = word.strip()
                            # 只保留长度大于1且有意义的词
                            if len(word) > 1:
                                # 词性过滤：n(名词), nr(人名), ns(地名), nt(机构名), nz(其他专名), v(动词), a(形容词), i(成语)
                                if flag.startswith(('n', 'nr', 'ns', 'nt', 'nz', 'v', 'a', 'i')):
                                    if word not in ['的', '和', '与', '及', '及', '或', '是', '在', '有', '等', '了', '都', '将', '把', '被', '由', '从', '向', '对', '关于']:
                                        all_keywords.append(word)
                    else:
                        # 如果jieba不可用，直接添加原关键词
                        all_keywords.append(keyword)
    
    # 统计词频
    keyword_freq = {}
    for kw in all_keywords:
        keyword_freq[kw] = keyword_freq.get(kw, 0) + 1
    
    # 按频率排序，取前10个
    sorted_keywords = sorted(keyword_freq.items(), key=lambda x: x[1], reverse=True)[:10]
    
    # 格式化为词云所需的数据格式
    wordcloud_data = [{'text': kw, 'size': freq * 4 + 12} for kw, freq in sorted_keywords]
    
    return JsonResponse({'words': wordcloud_data})


def get_popular_routes_wordcloud(request):
    """
    生成热门景点词云图片 (使用wordcloud库，普通矩形词云)
    """
    # 设置matplotlib后端为Agg（非GUI后端）
    import matplotlib
    matplotlib.use('Agg')
    
    # 获取热度前10的路线
    popular_routes = Route.objects.order_by('-click_sum')[:10]
    
    # 提取所有路线的关键词，使用与用户画像模块类似的处理方式
    all_keywords = []
    for route in popular_routes:
        if route.keywords:
            # 使用顿号分割所有关键词
            route_keywords = route.keywords.split('、')
            for keyword in route_keywords:
                keyword = keyword.strip()
                if keyword:
                    # 对关键词进行更精细的分词
                    if jieba and pseg:
                        words = pseg.cut(keyword)
                        for word, flag in words:
                            word = word.strip()
                            # 只保留长度大于1且有意义的词
                            if len(word) > 1:
                                # 词性过滤：n(名词), nr(人名), ns(地名), nt(机构名), nz(其他专名), v(动词), a(形容词), i(成语)
                                if flag.startswith(('n', 'nr', 'ns', 'nt', 'nz', 'v', 'a', 'i')):
                                    if word not in ['的', '和', '与', '及', '及', '或', '是', '在', '有', '等', '了', '都', '将', '把', '被', '由', '从', '向', '对', '关于']:
                                        all_keywords.append(word)
                    else:
                        # 如果jieba不可用，直接添加原关键词
                        all_keywords.append(keyword)
    
    # 去重并保持顺序
    seen = set()
    unique_keywords = []
    for kw in all_keywords:
        if kw not in seen:
            seen.add(kw)
            unique_keywords.append(kw)
    
    # 限制关键词数量
    keywords = unique_keywords[:100] if unique_keywords else []  # 增加关键词数量
    
    if not keywords:
        # 如果没有关键词，返回提示信息
        svg_content = '''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="300">
            <rect width="100%" height="100%" fill="#f0f0f0"/>
            <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" 
                  font-family="Arial" font-size="14px" fill="#666">暂无热门景点词云数据</text>
        </svg>'''
        response = HttpResponse(svg_content, content_type='image/svg+xml')
        return response

    # 生成分词文本
    text = ' '.join(keywords * 3)  # 重复关键词以增加密度
    
    # 尝试使用支持中文的字体
    font_paths = [
        'C:/Windows/Fonts/msyh.ttc',      # 微软雅黑 - Windows
        'C:/Windows/Fonts/simsun.ttc',    # 宋体 - Windows
        'C:/Windows/Fonts/msyhbd.ttc',    # 微软雅黑粗体 - Windows
        '/System/Library/Fonts/PingFang.ttc',  # macOS
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',  # Linux
        '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',   # Linux 文泉驿
    ]
    
    font_path = None
    for path in font_paths:
        if os.path.exists(path):
            font_path = path
            break
    
    if font_path is None and WORDCLOUD_AVAILABLE:
        # 如果找不到合适的字体，使用默认字体
        wordcloud_gen = WordCloud(
            width=800,
            height=600,
            background_color='white',
            max_words=100,
            relative_scaling=0.5,
            random_state=42
        )
    elif WORDCLOUD_AVAILABLE:
        wordcloud_gen = WordCloud(
            font_path=font_path,
            width=800,
            height=600,
            background_color='white',
            max_words=100,
            relative_scaling=0.5,
            random_state=42
        )
    else:
        # 如果wordcloud库不可用，返回SVG提示
        svg_content = '''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="300">
            <rect width="100%" height="100%" fill="#f0f0f0"/>
            <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" 
                  font-family="Arial" font-size="14px" fill="#666">词云功能不可用</text>
        </svg>'''
        response = HttpResponse(svg_content, content_type='image/svg+xml')
        return response

    # 生成词云
    wordcloud_image = wordcloud_gen.generate(text)
    
    # 转换为图像并返回
    image_buffer = io.BytesIO()
    plt.figure(figsize=(10, 7.5))
    plt.imshow(wordcloud_image, interpolation='bilinear')
    plt.axis('off')
    plt.tight_layout(pad=0)
    
    # 保存到缓冲区
    plt.savefig(image_buffer, format='png', bbox_inches='tight', pad_inches=0)
    plt.close()
    
    # 返回图像
    image_buffer.seek(0)
    return HttpResponse(image_buffer.getvalue(), content_type='image/png')

@csrf_exempt
def delete_booking(request):
    '''
    删除预订视图
    '''
    if request.method != 'POST':
        return JsonResponse({'success': False, 'message': '仅支持POST请求'}, status=405)
    
    # 检查用户是否为管理员
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '管理员未登录'}, status=401)

    try:
        data = json.loads(request.body)
        booking_id = data.get('booking_id')
        
        if not booking_id:
            return JsonResponse({'success': False, 'message': '缺少预订ID'}, status=400)

        try:
            booking = UserOrder.objects.get(id=booking_id)
            booking.delete()
            
            return JsonResponse({'success': True, 'message': '预订已删除'})
        except UserOrder.DoesNotExist:
            return JsonResponse({'success': False, 'message': '预订不存在'}, status=404)

    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'message': '无效的JSON数据'}, status=400)
    except Exception as e:
         # 添加详细的错误日志
         import traceback
         print(f"删除预订时发生错误: {str(e)}")
         print(traceback.format_exc())  # 输出完整的堆栈跟踪
         return JsonResponse({'success': False, 'message': f'删除预订失败: {str(e)}'}, status=500)


# 修改 admin_dashboard_view 函数，添加预订数据的获取
def admin_dashboard_view(request):
    '''
    管理员仪表盘视图
    '''
    # 检查用户是否为管理员
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        from django.contrib import messages
        messages.error(request, '您没有权限访问管理员页面！')
        return redirect('/users/login/')
    
    # 获取统计数据
    total_users = UserProfile.objects.count()
    total_routes = Route.objects.count()
    total_clicks = Route.objects.aggregate(total=Sum('click_sum'))['total'] or 0
    
    # 获取分页参数
    user_page = request.GET.get('user_page', 1)
    route_page = request.GET.get('route_page', 1)
    bookings_page = request.GET.get('bookings_page', 1)
    
    # 分页设置
    users_per_page = 10
    routes_per_page = 10
    bookings_per_page = 20
    
    # 获取用户数据（分页）
    all_users = UserProfile.objects.all().order_by('user_name')
    user_paginator = Paginator(all_users, users_per_page)
    users = user_paginator.get_page(user_page)
    
    # 获取路线数据（分页，按点击量排序）
    all_routes = Route.objects.order_by('-click_sum')
    route_paginator = Paginator(all_routes, routes_per_page)
    routes = route_paginator.get_page(route_page)
    
    # 获取预订数据（分页，按时间排序）
    all_orders = UserOrder.objects.order_by('-booking_time')
    booking_paginator = Paginator(all_orders, bookings_per_page)
    user_orders = booking_paginator.get_page(bookings_page)
    
    # 处理预订数据
    bookings = []
    for order in user_orders:
        try:
            route = Route.objects.get(route_id=order.route_id)
            order_with_route = {
                'id': order.id,
                'user_id': order.user_id,
                'user_id_short': order.user_id[:8] + '...' if len(order.user_id) > 8 else order.user_id,  # 简略显示用户ID
                'route_id': order.route_id,
                'route': route,
                'booking_time': order.booking_time,
                'num_people': order.num_people
            }
            bookings.append(order_with_route)
        except Route.DoesNotExist:
            # 如果路线不存在，跳过该预订
            continue
    
    context = {
        'total_users': total_users,
        'total_routes': total_routes,
        'total_clicks': total_clicks,
        'users': users,
        'routes': routes,
        'bookings': bookings,
        # 分页信息
        'user_page_obj': users,
        'route_page_obj': routes,
        'booking_page_obj': user_orders
    }
    
    return render(request, 'users/admin_dashboard.html', context)

@csrf_exempt
@never_cache
def manage_users(request):
    """
    管理用户功能（添加、编辑、删除）
    """
    # 检查用户是否为管理员
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            action = data.get('action')
            
            if action == 'create':
                # 创建用户
                user_name = data.get('user_name')
                email = data.get('email')
                password = data.get('password')
                
                if not user_name or not email or not password:
                    return JsonResponse({'success': False, 'message': '参数不完整'})
                
                # 检查用户名或邮箱是否已存在
                if UserProfile.objects.filter(user_name=user_name).exists():
                    return JsonResponse({'success': False, 'message': '用户名已存在'})
                
                if UserProfile.objects.filter(email=email).exists():
                    return JsonResponse({'success': False, 'message': '邮箱已被注册'})
                
                # 生成唯一ID并创建用户
                user_id = str(uuid.uuid4()).replace('-', '')[:10]
                user = UserProfile.objects.create(
                    user_id=user_id,
                    user_name=user_name,
                    email=email,
                    password=password
                )
                
                return JsonResponse({'success': True, 'message': '用户创建成功'})
                
            elif action == 'update':
                # 更新用户
                user_id = data.get('user_id')
                user_name = data.get('user_name')
                email = data.get('email')
                password = data.get('password')
                
                if not user_id:
                    return JsonResponse({'success': False, 'message': '缺少用户ID'})
                
                try:
                    user = UserProfile.objects.get(user_id=user_id)
                    
                    # 检查用户名是否被其他用户使用
                    if user_name and user_name != user.user_name:
                        if UserProfile.objects.filter(user_name=user_name).exclude(user_id=user_id).exists():
                            return JsonResponse({'success': False, 'message': '用户名已被其他用户使用'})
                        user.user_name = user_name
                    
                    # 检查邮箱是否被其他用户使用
                    if email and email != user.email:
                        if UserProfile.objects.filter(email=email).exclude(user_id=user_id).exists():
                            return JsonResponse({'success': False, 'message': '邮箱已被其他用户使用'})
                        user.email = email
                    
                    # 更新密码（如果提供了新密码）
                    if password:
                        user.password = password
                    
                    user.save()
                    return JsonResponse({'success': True, 'message': '用户更新成功'})
                except UserProfile.DoesNotExist:
                    return JsonResponse({'success': False, 'message': '用户不存在'})
                
            elif action == 'delete':
                # 删除用户
                user_id = data.get('user_id')
                
                if not user_id:
                    return JsonResponse({'success': False, 'message': '缺少用户ID'})
                
                try:
                    user = UserProfile.objects.get(user_id=user_id)
                    user.delete()
                    return JsonResponse({'success': True, 'message': '用户删除成功'})
                except UserProfile.DoesNotExist:
                    return JsonResponse({'success': False, 'message': '用户不存在'})
                
            else:
                return JsonResponse({'success': False, 'message': '未知操作'})
                
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'message': '无效的JSON数据'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': f'操作失败: {str(e)}'})
    
    return JsonResponse({'success': False, 'message': '只允许POST请求'})


@csrf_exempt
@never_cache
def manage_routes(request):
    """
    管理路线功能（添加、编辑、删除）
    """
    # 检查用户是否为管理员
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            action = data.get('action')
            
            if action == 'create':
                # 创建路线
                route_name = data.get('route_name')
                destination = data.get('destination')
                destination_large = data.get('destination_large', '')
                page_name = data.get('page_name', '')
                keywords = data.get('keywords', '')
                content = data.get('content', '')
                picture = data.get('picture', '')
                
                if not route_name or not destination:
                    return JsonResponse({'success': False, 'message': '路线名称和目的地不能为空'})
                
                # 生成唯一ID并创建路线
                route_id = str(uuid.uuid4()).replace('-', '')[:10]
                route = Route.objects.create(
                    route_id=route_id,
                    route_name=route_name,
                    destination=destination,
                    destinationLarge=destination_large,
                    page_name=page_name,
                    keywords=keywords,
                    content=content,
                    picture=picture,
                    click_sum=0
                )
                
                return JsonResponse({'success': True, 'message': '路线创建成功'})
                
            elif action == 'update':
                # 更新路线
                route_id = data.get('route_id')
                route_name = data.get('route_name')
                destination = data.get('destination')
                destination_large = data.get('destination_large', '')
                page_name = data.get('page_name', '')
                keywords = data.get('keywords', '')
                content = data.get('content', '')
                picture = data.get('picture', '')
                
                if not route_id:
                    return JsonResponse({'success': False, 'message': '缺少路线ID'})
                
                try:
                    route = Route.objects.get(route_id=route_id)
                    
                    # 更新路线信息
                    if route_name:
                        route.route_name = route_name
                    if destination:
                        route.destination = destination
                    if destination_large is not None:
                        route.destinationLarge = destination_large
                    if page_name is not None:
                        route.page_name = page_name
                    if keywords is not None:
                        route.keywords = keywords
                    if content is not None:
                        route.content = content
                    if picture is not None:
                        route.picture = picture
                    
                    route.save()
                    return JsonResponse({'success': True, 'message': '路线更新成功'})
                except Route.DoesNotExist:
                    return JsonResponse({'success': False, 'message': '路线不存在'})
                
            elif action == 'delete':
                # 删除路线
                route_id = data.get('route_id')
                
                if not route_id:
                    return JsonResponse({'success': False, 'message': '缺少路线ID'})
                
                try:
                    route = Route.objects.get(route_id=route_id)
                    route.delete()
                    return JsonResponse({'success': True, 'message': '路线删除成功'})
                except Route.DoesNotExist:
                    return JsonResponse({'success': False, 'message': '路线不存在'})
                
            else:
                return JsonResponse({'success': False, 'message': '未知操作'})
                
        except json.JSONDecodeError:
            return JsonResponse({'success': False, 'message': '无效的JSON数据'})
        except Exception as e:
            return JsonResponse({'success': False, 'message': f'操作失败: {str(e)}'})
    
    return JsonResponse({'success': False, 'message': '只允许POST请求'})

def get_user_detail(request, user_id):
    """
    获取用户详细信息
    """
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    try:
        user = UserProfile.objects.get(user_id=user_id)
        user_data = {
            'user_id': user.user_id,
            'user_name': user.user_name,
            'email': user.email
        }
        return JsonResponse({'success': True, 'user': user_data})
    except UserProfile.DoesNotExist:
        return JsonResponse({'success': False, 'message': '用户不存在'})

def get_route_detail(request, route_id):
    """
    获取路线详细信息
    """
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    try:
        route = Route.objects.get(route_id=route_id)
        route_data = {
            'route_id': route.route_id,
            'route_name': route.route_name,
            'destination': route.destination,
            'destination_large': route.destinationLarge,
            'page_name': route.page_name,
            'keywords': route.keywords,
            'content': route.content,
            'picture': route.picture
        }
        return JsonResponse({'success': True, 'route': route_data})
    except Route.DoesNotExist:
        return JsonResponse({'success': False, 'message': '路线不存在'})
    
def get_paginated_users(request):
    """获取分页的用户数据"""
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 10))
    
    all_users = UserProfile.objects.all().order_by('user_name')
    paginator = Paginator(all_users, per_page)
    users = paginator.get_page(page)
    
    users_data = []
    for user in users:
        users_data.append({
            'user_id': user.user_id,
            'user_name': user.user_name,
            'email': user.email
        })
    
    return JsonResponse({
        'success': True,
        'users': users_data,
        'has_previous': users.has_previous(),
        'has_next': users.has_next(),
        'current_page': users.number,
        'total_pages': users.paginator.num_pages,
        'total_count': all_users.count()
    })

def get_paginated_routes(request):
    """获取分页的路线数据"""
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 10))
    
    all_routes = Route.objects.order_by('-click_sum')
    paginator = Paginator(all_routes, per_page)
    routes = paginator.get_page(page)
    
    routes_data = []
    for route in routes:
        routes_data.append({
            'route_id': route.route_id,
            'route_name': route.route_name,
            'destination': route.destination,
            'click_sum': route.click_sum
        })
    
    return JsonResponse({
        'success': True,
        'routes': routes_data,
        'has_previous': routes.has_previous(),
        'has_next': routes.has_next(),
        'current_page': routes.number,
        'total_pages': routes.paginator.num_pages,
        'total_count': all_routes.count()
    })

def get_paginated_bookings(request):
    """获取分页的预订数据"""
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 20))
    
    all_orders = UserOrder.objects.order_by('-booking_time')
    paginator = Paginator(all_orders, per_page)
    orders = paginator.get_page(page)
    
    bookings_data = []
    for order in orders:
        try:
            route = Route.objects.get(route_id=order.route_id)
            order_with_route = {
                'id': order.id,
                'user_id': order.user_id,
                'user_id_short': order.user_id[:8] + '...' if len(order.user_id) > 8 else order.user_id,
                'route_id': order.route_id,
                'route_name': route.route_name,
                'booking_time': order.booking_time.strftime('%Y-%m-%d %H:%M:%S'),
                'num_people': order.num_people
            }
            bookings_data.append(order_with_route)
        except Route.DoesNotExist:
            continue
    
    return JsonResponse({
        'success': True,
        'bookings': bookings_data,
        'has_previous': orders.has_previous(),
        'has_next': orders.has_next(),
        'current_page': orders.number,
        'total_pages': orders.paginator.num_pages,
        'total_count': all_orders.count()
    })


def search_users(request):
    """搜索用户"""
    from django.db.models import Q
    
    user_type = request.session.get('user_type')
    if user_type != 'admin':
        return JsonResponse({'success': False, 'message': '权限不足'})
    
    query = request.GET.get('q', '').strip()
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 10))
    
    if not query:
        # 如果没有查询条件，则返回所有用户
        all_users = UserProfile.objects.all().order_by('user_name')
    else:
        # 根据用户名或邮箱搜索
        all_users = UserProfile.objects.filter(
            Q(user_name__icontains=query) | Q(email__icontains=query)
        ).order_by('user_name')
    
    paginator = Paginator(all_users, per_page)
    users = paginator.get_page(page)
    
    users_data = []
    for user in users:
        users_data.append({
            'user_id': user.user_id,
            'user_name': user.user_name,
            'email': user.email
        })
    
    return JsonResponse({
        'success': True,
        'users': users_data,
        'has_previous': users.has_previous(),
        'has_next': users.has_next(),
        'current_page': users.number,
        'total_pages': users.paginator.num_pages,
        'total_count': all_users.count()
    })