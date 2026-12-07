function showPanel(panelName) {
    // 隐藏所有面板
    document.getElementById('password-change-panel').style.display = 'none';
    document.getElementById('browsing-history-panel').style.display = 'none';
    document.getElementById('my-bookings-panel').style.display = 'none';
    
    // 显示选中的面板
    document.getElementById(panelName + '-panel').style.display = 'block';
    
    // 更新菜单激活状态
    const menuItems = document.querySelectorAll('.sidebar-menu a');
    menuItems.forEach(item => {
        item.classList.remove('active');
    });
    
    // 根据panelName找到对应的菜单项并设置为激活状态
    const activeMenuItem = document.querySelector(`.sidebar-menu a[href="#${panelName}"]`);
    if (activeMenuItem) {
        activeMenuItem.classList.add('active');
    }
}

function cancelBooking(bookingId) {
    if (confirm('确定要取消此预订吗？')) {
        fetch('/users/cancel-booking/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({
                'booking_id': bookingId
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // 从DOM中移除已取消的预订项
                const bookingElement = document.getElementById('booking-' + bookingId);
                if (bookingElement) {
                    bookingElement.remove();
                }
                alert('预订已取消');
            } else {
                alert(data.message || '取消预订失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('取消预订过程中出现错误');
        });
    }
}

// 获取CSRF Token的函数
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            // Does this cookie string begin with the name we want?
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

function scrollToSection(sectionId) {
    // 在个人中心页面跳转到主页对应部分
    window.location.href = '/#' + sectionId;
}

// 表单验证
document.getElementById('passwordForm').addEventListener('submit', function(e) {
    const newPassword = document.getElementById('new_password').value;
    const confirmPassword = document.getElementById('confirm_password').value;
    
    if (newPassword !== confirmPassword) {
        e.preventDefault();
        alert('新密码和确认密码不匹配');
    }
});