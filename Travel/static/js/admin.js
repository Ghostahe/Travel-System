function showAdminPanel(panelName) {
    // 隐藏所有面板
    const panels = ['dashboard', 'users-management', 'routes-management', 'bookings-management', 'heatmap'];
    panels.forEach(panel => {
        const panelElement = document.getElementById(panel + '-panel');
        if (panelElement) {
            panelElement.style.display = 'none';
        }
    });
    
    // 显示选中的面板
    const selectedPanel = document.getElementById(panelName + '-panel');
    if (selectedPanel) {
        selectedPanel.style.display = 'block';
        
        // 如果是管理面板，首次显示时加载第一页数据
        if (panelName === 'users-management') {
            loadUsersPage(1);
        } else if (panelName === 'routes-management') {
            loadRoutesPage(1);
        } else if (panelName === 'bookings-management') {
            loadBookingsPage(1);
        }
    }
    
    // 更新菜单激活状态
    const menuItems = document.querySelectorAll('.admin-sidebar-menu a');
    menuItems.forEach(item => {
        item.classList.remove('active');
    });
    
    // 查找并激活对应的菜单项
    const activeMenuItem = document.querySelector(`a[onclick*="showAdminPanel('${panelName}')"]`);
    if (activeMenuItem) {
        activeMenuItem.classList.add('active');
    }
    
    // 如果切换到热力图面板，加载热力图
    if(panelName === 'heatmap') {
        loadHeatmap();
    }
}

function openAddUserModal() {
    document.getElementById('userForm').reset();
    document.getElementById('userId').value = '';
    document.getElementById('userModalTitle').textContent = '添加用户';
    document.getElementById('userModal').style.display = 'block';
}

function openEditUserModal(userId, username, email) {
    document.getElementById('userId').value = userId;
    document.getElementById('username').value = username;
    document.getElementById('email').value = email;
    document.getElementById('userModalTitle').textContent = '编辑用户';
    document.getElementById('userModal').style.display = 'block';
}

function closeUserModal() {
    document.getElementById('userModal').style.display = 'none';
}

function submitUserForm() {
    const userId = document.getElementById('userId').value;
    const username = document.getElementById('username').value;
    const email = document.getElementById('email').value;
    const password = document.getElementById('password').value;
    
    let url = '/users/manage-users/';
    let method = 'POST';
    let bodyData = {
        'action': 'create',
        'username': username,
        'email': email,
        'password': password
    };
    
    if (userId) {
        // 编辑用户
        method = 'POST';
        bodyData.action = 'update';
        bodyData.user_id = userId;
        if (password) {
            bodyData.password = password;
        }
    }
    
    fetch(url, {
        method: method,
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify(bodyData)
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert(userId ? '用户更新成功' : '用户创建成功');
            closeUserModal();
            location.reload(); // 刷新页面以更新用户列表
        } else {
            alert(data.message || (userId ? '用户更新失败' : '用户创建失败'));
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('操作过程中出现错误');
    });
}

function deleteUser(userId) {
    if (confirm('确定要删除此用户吗？')) {
        fetch('/users/manage-users/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({
                'action': 'delete',
                'user_id': userId
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert('用户删除成功');
                location.reload(); // 刷新页面以更新用户列表
            } else {
                alert(data.message || '用户删除失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('删除用户过程中出现错误');
        });
    }
}

function openAddRouteModal() {
    document.getElementById('routeForm').reset();
    document.getElementById('routeId').value = '';
    document.getElementById('routeModalTitle').textContent = '添加景点';
    document.getElementById('routeModal').style.display = 'block';
}

function openEditRouteModal(routeId, routeName, destination, content, keywords) {
    document.getElementById('routeId').value = routeId;
    document.getElementById('routeName').value = routeName;
    document.getElementById('destination').value = destination;
    document.getElementById('content').value = content;
    document.getElementById('keywords').value = keywords;
    document.getElementById('routeModalTitle').textContent = '编辑景点';
    document.getElementById('routeModal').style.display = 'block';
}

function closeRouteModal() {
    document.getElementById('routeModal').style.display = 'none';
}

function submitRouteForm() {
    const routeId = document.getElementById('routeId').value;
    const routeName = document.getElementById('routeName').value;
    const destination = document.getElementById('destination').value;
    const content = document.getElementById('content').value;
    const keywords = document.getElementById('keywords').value;
    
    let url = '/users/manage-routes/';
    let method = 'POST';
    let bodyData = {
        'action': 'create',
        'route_name': routeName,
        'destination': destination,
        'content': content,
        'keywords': keywords
    };
    
    if (routeId) {
        // 编辑景点
        method = 'POST';
        bodyData.action = 'update';
        bodyData.route_id = routeId;
    }
    
    fetch(url, {
        method: method,
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify(bodyData)
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            alert(routeId ? '景点更新成功' : '景点创建成功');
            closeRouteModal();
            location.reload(); // 刷新页面以更新景点列表
        } else {
            alert(data.message || (routeId ? '景点更新失败' : '景点创建失败'));
        }
    })
    .catch(error => {
        console.error('Error:', error);
        alert('操作过程中出现错误');
    });
}

function deleteRoute(routeId) {
    if (confirm('确定要删除此景点吗？')) {
        fetch('/users/manage-routes/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify({
                'action': 'delete',
                'route_id': routeId
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert('景点删除成功');
                location.reload(); // 刷新页面以更新景点列表
            } else {
                alert(data.message || '景点删除失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('删除景点过程中出现错误');
        });
    }
}

function deleteBooking(bookingId) {
    if (confirm('确定要删除此预订记录吗？')) {
        fetch('/users/delete-booking/', {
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
                alert('预订已删除');
                location.reload(); // 刷新页面以更新列表
            } else {
                alert(data.message || '删除预订失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('删除预订过程中出现错误');
        });
    }
}

function loadHeatmap() {
    fetch('/users/admin/heatmap-data/')
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return response.json();
        })
        .then(data => {
            console.log('Received heatmap data:', data);  // 调试信息
            createHeatmap(data);
        })
        .catch(error => {
            console.error('Error loading heatmap:', error);
            // 可以在图表区域显示错误信息
            const chartContainer = document.getElementById('heatmapChart');
            if (chartContainer) {
                chartContainer.parentNode.innerHTML = '<div style="text-align:center; padding:50px; color:#666;">数据加载失败: ' + error.message + '</div>';
            }
        });
}

function createHeatmap(data) {
    // 获取画布元素
    const ctx = document.getElementById('heatmapChart').getContext('2d');
    
    // 销毁现有图表（如果有）
    if (window.heatmapChartInstance) {
        window.heatmapChartInstance.destroy();
    }
    
    // 使用后端实际返回的数据格式
    const labels = data.destinations || [];  // 使用destinations而不是labels
    const values = data.clicks || [];       // 使用clicks而不是values
    
    // 创建新的柱状图作为热力图表示
    window.heatmapChartInstance = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: '景点热度',
                data: values,
                backgroundColor: 'rgba(54, 162, 235, 0.6)',
                borderColor: 'rgba(54, 162, 235, 1)',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: '点击量'
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: '目的地'
                    }
                }
            }
        }
    });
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

// 编辑用户函数
function editUser(userId) {
    // 获取用户详情并填充编辑模态框
    fetch(`/users/api/get-user/${userId}/`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                const user = data.user;
                document.getElementById('userId').value = user.user_id;
                document.getElementById('userName').value = user.user_name;
                document.getElementById('userEmail').value = user.email;
                document.getElementById('userPassword').value = ''; // 编辑时不强制要求输入密码
                document.getElementById('userModalTitle').textContent = '编辑用户';
                document.getElementById('userModal').style.display = 'block';
            } else {
                alert(data.message || '获取用户信息失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('获取用户信息过程中出现错误');
        });
}

// 编辑路线函数
function editRoute(routeId) {
    // 获取路线详情并填充编辑模态框
    fetch(`/users/api/get-route/${routeId}/`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                const route = data.route;
                document.getElementById('routeId').value = route.route_id;
                document.getElementById('routeName').value = route.route_name;
                document.getElementById('destination').value = route.destination;
                document.getElementById('destinationLarge').value = route.destination_large || '';
                document.getElementById('pageName').value = route.page_name || '';
                document.getElementById('keywords').value = route.keywords || '';
                document.getElementById('content').value = route.content || '';
                document.getElementById('picture').value = route.picture || '';
                document.getElementById('routeModalTitle').textContent = '编辑景点';
                document.getElementById('routeModal').style.display = 'block';
            } else {
                alert(data.message || '获取景点信息失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('获取景点信息过程中出现错误');
        });
}

// 初始化默认显示仪表盘
document.addEventListener('DOMContentLoaded', function() {
    showAdminPanel('dashboard');
});

// AJAX获取分页用户数据
function loadUsersPage(page) {
    fetch(`/users/api/paginated-users/?page=${page}`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateUsersTable(data.users);
                updatePaginationControls('users', data);
            } else {
                alert(data.message || '获取用户数据失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('获取用户数据过程中出现错误');
        });
}

// AJAX获取分页路线数据
function loadRoutesPage(page) {
    fetch(`/users/api/paginated-routes/?page=${page}`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateRoutesTable(data.routes);
                updatePaginationControls('routes', data);
            } else {
                alert(data.message || '获取路线数据失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('获取路线数据过程中出现错误');
        });
}

// AJAX获取分页预订数据
function loadBookingsPage(page) {
    fetch(`/users/api/paginated-bookings/?page=${page}`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateBookingsTable(data.bookings);
                updatePaginationControls('bookings', data);
            } else {
                alert(data.message || '获取预订数据失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('获取预订数据过程中出现错误');
        });
}

// 更新用户表格
function updateUsersTable(users) {
    const tbody = document.querySelector('#users-table-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    users.forEach(user => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${user.user_id}</td>
            <td>${user.user_name}</td>
            <td>${user.email}</td>
            <td>
                <div class="action-buttons">
                    <button class="btn" onclick="editUser('${user.user_id}')">编辑</button>
                    <button class="btn btn-danger" onclick="deleteUser('${user.user_id}')">删除</button>
                </div>
            </td>
        `;
        tbody.appendChild(row);
    });
}

// 更新路线表格
function updateRoutesTable(routes) {
    const tbody = document.querySelector('#routes-table-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    routes.forEach(route => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${route.route_id}</td>
            <td>${route.route_name}</td>
            <td>${route.destination}</td>
            <td>${route.click_sum}</td>
            <td>
                <div class="action-buttons">
                    <button class="btn" onclick="editRoute('${route.route_id}')">编辑</button>
                    <button class="btn btn-danger" onclick="deleteRoute('${route.route_id}')">删除</button>
                </div>
            </td>
        `;
        tbody.appendChild(row);
    });
}

// 更新预订表格
function updateBookingsTable(bookings) {
    const tbody = document.querySelector('#bookings-table-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    bookings.forEach(booking => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${booking.id}</td>
            <td title="${booking.user_id}">${booking.user_id_short}</td>
            <td>${booking.route_id}</td>
            <td>${booking.route_name}</td>
            <td>${booking.booking_time}</td>
            <td>${booking.num_people}</td>
            <td>
                <button class="btn" onclick="deleteBooking(${booking.id})">删除</button>
            </td>
        `;
        tbody.appendChild(row);
    });
}

// 更新分页控件
f// 更新分页控件
function updatePaginationControls(section, data) {
    const paginationContainer = document.querySelector(`#${section}-management-panel .pagination-container`);
    if (!paginationContainer) return;
    
    let paginationHtml = '<div class="admin-pagination"><div class="admin-pagination-controls">';
    
    if (data.has_previous) {
        paginationHtml += `<a href="#" class="page-control" onclick="switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(1); return false;">首页</a>`;
        paginationHtml += `<a href="#" class="page-control" onclick="switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.current_page - 1}); return false;">‹ 上一页</a>`;
    }
    
    // 生成页码链接
    const startPage = Math.max(1, data.current_page - 2);
    const endPage = Math.min(data.total_pages, data.current_page + 2);
    
    for (let i = startPage; i <= endPage; i++) {
        if (i === data.current_page) {
            paginationHtml += `<span class="page-number current-page-num">${i}</span>`;
        } else {
            paginationHtml += `<a href="#" class="page-number" onclick="switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(${i}); return false;">${i}</a>`;
        }
    }
    
    if (data.has_next) {
        paginationHtml += `<a href="#" class="page-control" onclick="switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.current_page + 1}); return false;">下一页 ›</a>`;
        paginationHtml += `<a href="#" class="page-control" onclick="switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.total_pages}); return false;">末页</a>`;
    }
    
    paginationHtml += '</div></div>';
    paginationContainer.innerHTML = paginationHtml;
}
// 搜索用户
function searchUsers() {
    const query = document.getElementById('user-search-input').value.trim();
    if (!query) {
        // 如果搜索框为空，加载所有用户
        loadUsersPage(1);
        return;
    }
    
    fetch(`/users/api/search-users/?q=${encodeURIComponent(query)}&page=1`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateUsersTable(data.users);
                // 更新分页控件，传入搜索参数
                updatePaginationControlsWithSearch('users', data, query);
            } else {
                alert(data.message || '搜索用户失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('搜索用户过程中出现错误');
        });
}

// 允许回车键触发搜索
document.getElementById('user-search-input')?.addEventListener('keypress', function(event) {
    if (event.key === 'Enter') {
        searchUsers();
    }
});

// 清空搜索
function clearUserSearch() {
    document.getElementById('user-search-input').value = '';
    loadUsersPage(1);  // 重新加载所有用户
}

// 搜索景点
function searchRoutes() {
    const query = document.getElementById('route-search-input').value.trim();
    if (!query) {
        // 如果搜索框为空，加载所有景点
        loadRoutesPage(1);
        return;
    }
    
    fetch(`/users/api/search-routes/?q=${encodeURIComponent(query)}&page=1`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateRoutesTable(data.routes);
                // 更新分页控件，传入搜索参数
                updatePaginationControlsWithSearch('routes', data, query);
            } else {
                alert(data.message || '搜索景点失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('搜索景点过程中出现错误');
        });
}

// 清空景点搜索
function clearRouteSearch() {
    document.getElementById('route-search-input').value = '';
    loadRoutesPage(1);  // 重新加载所有景点
}

// 更新用户表格
function updateUsersTable(users) {
    const tbody = document.querySelector('#users-table-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    users.forEach(user => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${user.user_id}</td>
            <td>${user.user_name}</td>
            <td>${user.email}</td>
            <td>
                <div class="action-buttons">
                    <button class="btn" onclick="editUser('${user.user_id}')">编辑</button>
                    <button class="btn btn-danger" onclick="deleteUser('${user.user_id}')">删除</button>
                </div>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

// 更新分页控件（带搜索功能）
function updatePaginationControlsWithSearch(section, data, searchQuery = '') {
    const paginationContainer = document.querySelector(`#${section}-management-panel .pagination-container`);
    if (!paginationContainer) return;
    
    let paginationHtml = '<div class="admin-pagination"><div class="admin-pagination-controls">';
    
    if (data.has_previous) {
        const prevPageUrl = searchQuery ? 
            `search${section.charAt(0).toUpperCase() + section.slice(1)}Page(1, '${encodeURIComponent(searchQuery)}')` :
            `switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(1)`;
        const prevLinkUrl = searchQuery ?
            `search${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.current_page - 1}, '${encodeURIComponent(searchQuery)}')` :
            `switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.current_page - 1})`;
            
        paginationHtml += `<a href="#" class="page-control" onclick="${prevPageUrl}; return false;">首页</a>`;
        paginationHtml += `<a href="#" class="page-control" onclick="${prevLinkUrl}; return false;">‹ 上一页</a>`;
    }
    
    // 生成页码链接
    const startPage = Math.max(1, data.current_page - 2);
    const endPage = Math.min(data.total_pages, data.current_page + 2);
    
    for (let i = startPage; i <= endPage; i++) {
        let pageClickHandler;
        if (searchQuery) {
            pageClickHandler = `search${section.charAt(0).toUpperCase() + section.slice(1)}Page(${i}, '${encodeURIComponent(searchQuery)}')`;
        } else {
            pageClickHandler = `switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(${i})`;
        }
        
        if (i === data.current_page) {
            paginationHtml += `<span class="page-number current-page-num">${i}</span>`;
        } else {
            paginationHtml += `<a href="#" class="page-number" onclick="${pageClickHandler}; return false;">${i}</a>`;
        }
    }
    
    if (data.has_next) {
        const nextPageUrl = searchQuery ?
            `search${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.current_page + 1}, '${encodeURIComponent(searchQuery)}')` :
            `switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.current_page + 1})`;
        const lastPageUrl = searchQuery ?
            `search${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.total_pages}, '${encodeURIComponent(searchQuery)}')` :
            `switch${section.charAt(0).toUpperCase() + section.slice(1)}Page(${data.total_pages})`;
            
        paginationHtml += `<a href="#" class="page-control" onclick="${nextPageUrl}; return false;">下一页 ›</a>`;
        paginationHtml += `<a href="#" class="page-control" onclick="${lastPageUrl}; return false;">末页</a>`;
    }
    
    paginationHtml += '</div></div>';
    paginationContainer.innerHTML = paginationHtml;
}

// 带搜索的分页功能
function searchUsersPage(page, query) {
    fetch(`/users/api/search-users/?q=${query}&page=${page}`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                updateUsersTable(data.users);
                updatePaginationControlsWithSearch('users', data, decodeURIComponent(query));
            } else {
                alert(data.message || '获取用户数据失败');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('获取用户数据过程中出现错误');
        });
}

// 分页切换函数
function switchUsersPage(page) {
    loadUsersPage(page);
}

function switchRoutesPage(page) {
    loadRoutesPage(page);
}

function switchBookingsPage(page) {
    loadBookingsPage(page);
}