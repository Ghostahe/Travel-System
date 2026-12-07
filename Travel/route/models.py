from django.db import models
from users.models import UserProfile

class Route(models.Model):
    route_id = models.IntegerField(primary_key=True)  # 自增主键
    destination = models.CharField(max_length=255)  # 目的地
    destinationLarge = models.CharField(max_length=255)  # 大目的地
    page_name = models.CharField(max_length=255)  # 页面名称
    route_name = models.CharField(max_length=255)  # 路线名称
    keywords = models.CharField(max_length=255)  # 关键词
    click_sum = models.IntegerField(default=0)  # 点击总数
    content = models.TextField()  # 内容
    picture = models.CharField(max_length=255)  # 图片路径

    def __str__(self):
        return self.route_name

    class Meta:
        db_table = 'route'  # 指定数据库表名


class UserRouteClean(models.Model):  # 使用驼峰命名法
    id = models.AutoField(primary_key=True)  # 显式添加主键
    user_id = models.CharField(max_length=32)  # 用户ID
    route_id = models.IntegerField()  # 路线ID
    click_count = models.IntegerField(default=0)  # 点击次数
    updated_at = models.DateTimeField(auto_now=True)  # 更新时间

    def __str__(self):
        return f"User {self.user_id} - Route {self.route_id}"

    class Meta:
        db_table = 'user_route_clean'  # 指定数据库表名
        unique_together = ('user_id', 'route_id')  # 确保用户ID和路线ID的组合是唯一的
        unique_together = ('user_id', 'route_id')  # 确保用户-路线组合唯一


class UserOrder(models.Model):
    user_id = models.CharField(max_length=32)  # 用户ID
    route_id = models.IntegerField()  # 路线ID
    booking_time = models.DateTimeField()  # 预约时间
    num_people = models.IntegerField(default=1)  # 预约人数，默认为1

    class Meta:
        db_table = 'user_order'  # 指定数据库表名
        unique_together = ('user_id', 'route_id')  # user_id和route_id作为联合主键

    def __str__(self):
        return f"User {self.user_id} - Route {self.route_id} - {self.booking_time}"