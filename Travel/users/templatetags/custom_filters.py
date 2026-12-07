from django import template

register = template.Library()

@register.filter
def split(value, delimiter=' '):
    """
    将字符串按分隔符分割成列表
    """
    return value.split(delimiter)

@register.filter
def get_item(dictionary, key):
    """获取字典中指定键的值"""
    if dictionary is None:
        return []
    return dictionary.get(key, [])