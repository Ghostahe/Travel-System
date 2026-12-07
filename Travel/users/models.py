from django.db import models
from django.contrib.auth.models import User
import uuid

def generate_unique_id():
    """生成唯一的32位ID"""
    return str(uuid.uuid4()).replace('-', '')[:32]

class UserProfile(models.Model):
    user_id = models.CharField(max_length=32, primary_key=True, default=generate_unique_id)
    user_name = models.CharField(max_length=255, unique=True)
    email = models.EmailField(max_length=100)
    password = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.user_name

class AdminProfile(models.Model):
    root_id = models.CharField(max_length=32, primary_key=True, default=generate_unique_id)
    root_name = models.CharField(max_length=255, unique=True)
    password = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.root_name