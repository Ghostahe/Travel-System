let currentImageIndex = 0;
const images = ['/static/image/1.jpg', '/static/image/2.jpg', '/static/image/3.jpg', '/static/image/4.jpg'];
let slideInterval;

// 初始化自动轮播
function initSlider() {
    slideInterval = setInterval(nextImage, 5000); // 每5秒切换一次
}

// 下一张图片
function nextImage() {
    currentImageIndex = (currentImageIndex + 1) % images.length;
    updateImageDisplay(true); // 使用淡入淡出效果
}

// 上一张图片
function prevImage() {
    currentImageIndex = (currentImageIndex - 1 + images.length) % images.length;
    updateImageDisplay(true); // 使用淡入淡出效果
}

// 更新图片显示
function updateImageDisplay(withFade = false) {
    const mainImage = document.getElementById('mainImage');
    
    if (withFade) {
        // 添加淡出效果
        mainImage.classList.add('fade-out');
        
        setTimeout(() => {
            // 更改图片源
            mainImage.src = images[currentImageIndex];
            
            // 等待图片加载完成后再移除淡出效果，实现淡入效果
            mainImage.onload = function() {
                mainImage.classList.remove('fade-out');
                mainImage.onload = null; // 移除事件监听器
            };
            
            // 如果图片已经缓存，手动触发onload
            if (mainImage.complete) {
                mainImage.classList.remove('fade-out');
            }
        }, 250); // 淡出时间的一半
    } else {
        // 不使用淡入淡出效果，直接更改图片
        mainImage.src = images[currentImageIndex];
        mainImage.classList.remove('fade-out');
    }
    
    // 更新缩略图选中状态
    const thumbnails = document.querySelectorAll('.thumbnail');
    thumbnails.forEach((thumb, index) => {
        if (index === currentImageIndex) {
            thumb.classList.add('active');
        } else {
            thumb.classList.remove('active');
        }
    });
}

// 切换主图片
function changeMainImage(imageSrc, clickedThumbnail) {
    // 清除自动轮播定时器
    clearInterval(slideInterval);
    
    // 找到当前图片索引
    const thumbnails = document.querySelectorAll('.thumbnail');
    currentImageIndex = Array.from(thumbnails).indexOf(clickedThumbnail);
    
    // 更新主图片，使用淡入淡出效果
    updateImageDisplay(true);

    // 重新启动自动轮播
    slideInterval = setInterval(nextImage, 5000);
}

// 执行搜索
function performSearch(event) {
    event.preventDefault(); // 阻止表单默认提交
    const searchInput = document.getElementById('searchInput').value;
    const searchType = document.getElementById('searchTypeSelect').value;
    alert(`${searchType}搜索: ${searchInput}`);
    // 这里可以实现实际的搜索功能
}

// 刷新推荐内容
async function refreshRecommendations() {
    console.log("开始刷新推荐内容...");
    // 显示加载状态
    const recommendationGrid = document.getElementById('recommendationGrid');
    if (recommendationGrid) {
        recommendationGrid.innerHTML = '<div style="grid-column: 1 / -1; text-align: center; padding: 20px;">正在刷新推荐内容...</div>';
    }
    
    try {
        // 添加时间戳参数防止缓存
        const timestamp = new Date().getTime();
        const response = await fetch(`/users/get_recommendations/?t=${timestamp}`);
        if (response.ok) {
            const data = await response.json();
            console.log("获取到推荐数据:", data);
            if (recommendationGrid) {
                updateRecommendationGrid(data.recommended_routes);
            }
        } else {
            console.error("获取推荐路线失败，状态码:", response.status);
            // 如果API请求失败，使用备用方案（热门路线）
            const timestamp = new Date().getTime();
            const response = await fetch(`/users/get_popular_routes/?t=${timestamp}`);
            if (response.ok) {
                const data = await response.json();
                console.log("使用热门路线作为备选:", data);
                if (recommendationGrid) {
                    updateRecommendationGrid(data.popular_routes);
                }
            } else {
                if (recommendationGrid) {
                    recommendationGrid.innerHTML = '<div style="grid-column: 1 / -1; text-align: center; padding: 20px;">暂无推荐路线</div>';
                }
            }
        }
    } catch (error) {
        console.error('获取推荐内容时出错:', error);
        // 发生错误时，获取热门路线作为备选
        try {
            const timestamp = new Date().getTime();
            const response = await fetch(`/users/get_popular_routes/?t=${timestamp}`);
            if (response.ok) {
                const data = await response.json();
                if (document.getElementById('recommendationGrid')) {
                    updateRecommendationGrid(data.popular_routes);
                }
            } else {
                if (document.getElementById('recommendationGrid')) {
                    document.getElementById('recommendationGrid').innerHTML = '<div style="grid-column: 1 / -1; text-align: center; padding: 20px;">暂无推荐路线</div>';
                }
            }
        } catch (error2) {
            console.error('获取热门路线时也出错:', error2);
            if (document.getElementById('recommendationGrid')) {
                document.getElementById('recommendationGrid').innerHTML = '<div style="grid-column: 1 / -1; text-align: center; padding: 20px;">网络错误，请稍后重试</div>';
            }
        }
    }
}

// 更新推荐网格内容
function updateRecommendationGrid(routes) {
    console.log("更新推荐网格，路线数量:", routes ? routes.length : 0);
    const recommendationGrid = document.getElementById('recommendationGrid');
    if (!recommendationGrid) {
        console.error("找不到推荐网格元素");
        return;
    }
    
    // 添加淡出动画
    recommendationGrid.style.opacity = '0';
    recommendationGrid.style.transition = 'opacity 0.3s ease-in-out';
    
    // 等待淡出动画完成后更新内容
    setTimeout(() => {
        if (routes && routes.length > 0) {
            let html = '';
            routes.forEach(route => {
                let imageUrl = route.picture || '/static/image/default.jpg';
                // 检查是否为外部链接或内部路径
                if (!imageUrl.startsWith('http') && !imageUrl.startsWith('/')) {
                    imageUrl = '/media/' + imageUrl;
                }
                
                html += `
                    <div class="recommendation-item">
                        <a href="/route/${route.route_id}/" class="recommendation-link">
                            <img src="${imageUrl}" alt="${route.route_name}" class="recommendation-image">
                            <div class="recommendation-name">${route.route_name}</div>
                        </a>
                    </div>
                `;
            });
            recommendationGrid.innerHTML = html;
        } else {
            recommendationGrid.innerHTML = '<div style="grid-column: 1 / -1; text-align: center; padding: 20px;">暂无推荐路线</div>';
        }
        
        // 添加淡入动画
        recommendationGrid.style.opacity = '1';
    }, 300); // 等待淡出动画完成后再更新内容
}

// 页面加载完成后初始化轮播和推荐内容
document.addEventListener('DOMContentLoaded', function() {
    console.log("DOM内容已加载完成");
    initSlider();
    
    // 等待一小段时间确保页面完全加载后再获取推荐内容
    setTimeout(() => {
        console.log("开始获取推荐路线...");
        refreshRecommendations();
    }, 1000); // 延迟1秒执行，确保会话数据已准备好
    
    // 初始化知识图谱
    setTimeout(() => {
        console.log("开始初始化知识图谱...");
        initKnowledgeGraph();
    }, 1500); // 稍晚于推荐内容加载
});

// 旧的window.onload方式作为备份
window.onload = function() {
    console.log("页面完全加载完成");
    // 如果DOMContentLoaded没有触发，这里也执行一次初始化
    if (typeof slideInterval === 'undefined') {
        initSlider();
    }
};



function initKnowledgeGraph() {
    const container = document.getElementById('knowledgeGraphContainer');
    if (!container) {
        console.error('找不到知识图谱容器');
        return;
    }

    // 清空容器
    container.innerHTML = '';

    // 获取知识图谱数据
    fetch('/users/get_user_knowledge_graph/')
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                console.error('获取知识图谱数据失败:', data.error);
                container.innerHTML = `<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #666;">数据加载失败: ${data.error}</div>`;
                return;
            }

            if (data.message && data.message === '用户未登录') {
                container.innerHTML = '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #666;">请先登录以查看知识图谱</div>';
                return;
            }

            if (!data.nodes || data.nodes.length === 0) {
                container.innerHTML = '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #666;">暂无知识图谱数据</div>';
                return;
            }

            // 创建SVG元素
            const width = container.clientWidth;
            const height = container.clientHeight;

            const svg = d3.select(container)
                .append('svg')
                .attr('width', width)
                .attr('height', height)
                .attr('overflow', 'hidden');

            // HTML实体解码函数
            function decodeHtmlEntities(text) {
                if (!text) return '';
                
                // 创建临时DOM元素来解码HTML实体
                var textArea = document.createElement('textarea');
                textArea.innerHTML = text;
                return textArea.value;
            }
            
            // 设置节点颜色映射 - 突出路线和目的地
            const colorMap = {
                1: '#FF6B6B',  // 用户 - 红色
                2: '#FFE566',  // 路线 - 淡黄色（更突出）
                3: '#4b49e1',  // 目的地 - 蓝色（更突出）
                4: '#9B5DE5'   // 相似用户 - 紫色（较少出现）
            };

            // 过滤掉当前用户(1)与其他用户(4)之间的连线
            const filteredLinks = data.links.filter(link => {
                // 如果是当前用户(1)与其他用户(4)之间的连线，则过滤掉
                if ((link.source.group === 1 && link.target.group === 4) || 
                    (link.source.group === 4 && link.target.group === 1) ||
                    (link.source.group === 1 && link.target.group === 1)) {  // 防止当前用户与自己的连线
                    return false;
                }
                // 额外检查：如果source或target的ID包含'user_'且另一个ID包含'other_user_'，则也是用户间连线
                // 需要检查对象和属性是否存在以避免错误
                if (link.source && link.target && link.source.id && link.target.id) {
                    if ((link.source.id.indexOf('user_') === 0 && link.target.id.indexOf('other_user_') === 0) ||
                        (link.source.id.indexOf('other_user_') === 0 && link.target.id.indexOf('user_') === 0)) {
                        return false;
                    }
                }
                return true;
            });
            
            // 创建力导向图 - 使用过滤后的连线
            const simulation = d3.forceSimulation(data.nodes)
                .force("link", d3.forceLink(filteredLinks).id(d => d.id).distance(d => {
                    // 增加连线距离，让节点间保持更大间距
                    if ((d.source.group === 1 && d.target.group === 2) || (d.source.group === 2 && d.target.group === 1)) {
                        return 40; // 用户-路线 连线距离缩短
                    } else if ((d.source.group === 2 && d.target.group === 3) || (d.source.group === 3 && d.target.group === 2)) {
                        return 30; // 路线-目的地 连线距离进一步缩短
                    } else {
                        return 100; // 其他连线距离
                    }
                }))  // 不同类型连线使用不同距离
                .force("charge", d3.forceManyBody().strength(-400))  // 增加排斥力，让节点更分散
                .force("center", d3.forceCenter(width / 2, height / 2))
                .force("collision", d3.forceCollide().radius(d => {
                    // 根据节点类型和标签长度设置不同的碰撞半径
                    // 动态计算碰撞半径，考虑标签文本的实际长度
                    const baseRadius = d.group === 1 ? 30 : d.group === 2 ? 28 : d.group === 3 ? 35 : 25;
                    // 根据标签长度增加碰撞半径，使较长的标签有更大的碰撞范围
                    const labelLengthFactor = Math.min(d.label.length * 2, 30); // 增加长度因子和最大值
                    return baseRadius + labelLengthFactor;
                }))
                .force("ySeparation", function(alpha) {
                    // 自定义力函数，强制路线节点分布在不同的Y坐标上
                    const k = 0.5 * alpha; // 强力系数
                    const routeNodes = data.nodes.filter(d => d.group === 2);
                    
                    if (routeNodes.length > 1) {
                        // 按照某种顺序对路线节点进行排序，例如按ID字符和排序
                        routeNodes.sort((a, b) => {
                            const aSum = Array.from(a.id).reduce((sum, char) => sum + char.charCodeAt(0), 0);
                            const bSum = Array.from(b.id).reduce((sum, char) => sum + char.charCodeAt(0), 0);
                            return aSum - bSum;
                        });
                        
                        // 为每个路线节点分配一个独特的Y位置
                        for (let i = 0; i < routeNodes.length; i++) {
                            const node = routeNodes[i];
                            // 计算理想的Y位置，尽量均匀分布在可用的垂直空间中
                            const idealY = (height * 0.2) + (i * (height * 0.6) / Math.max(1, routeNodes.length - 1));
                            
                            // 施加一个力，将节点推向理想Y位置
                            const diff = node.y - idealY;
                            node.vy -= diff * k * 0.1; // 使用差值来施加恢复力
                        }
                        
                        // 检查所有路线节点对，如果距离太近则施加相反方向的力
                        for (let i = 0; i < routeNodes.length; i++) {
                            for (let j = i + 1; j < routeNodes.length; j++) {
                                const nodeA = routeNodes[i];
                                const nodeB = routeNodes[j];
                                
                                const dy = nodeA.y - nodeB.y;
                                const dist = Math.abs(dy);
                                
                                // 如果两个路线节点Y坐标太接近，则施加相反方向的力使它们错开
                                if (dist < 80) { // 如果Y坐标差距小于80像素，扩大判断范围
                                    if (dy > 0) {
                                        // nodeA在下方，nodeB在上方，让它们分开
                                        nodeA.vy += k * 0.7;  // nodeA向下推
                                        nodeB.vy -= k * 0.7;  // nodeB向上推
                                    } else {
                                        // nodeB在下方，nodeA在上方，让它们分开
                                        nodeA.vy -= k * 0.7;  // nodeA向上推
                                        nodeB.vy += k * 0.7;  // nodeB向下推
                                    }
                                }
                            }
                        }
                    }
                })
                .force("boundaryX", d3.forceX(width / 2).strength(0.08))  // 增强X轴居中力
                .force("boundaryY", d3.forceY(d => {
                    // 对路线节点(group=2)应用更大的Y偏移，防止它们完全对齐
                    if (d.group === 2) {
                        // 添加一个基于节点ID的固定偏移，确保稳定性
                        const nodeIdHash = Array.from(d.id).reduce((acc, char) => acc + char.charCodeAt(0), 0);
                        // 增加偏移范围，从-30到+30像素
                        return height / 2 + (nodeIdHash % 60) - 30;
                    }
                    return height / 2;
                }).strength(0.05)); // 降低强度，让其他力更有影响力

            // 绘制连线
            const link = svg.append("g")
                .attr("stroke-opacity", 0.6)
                .selectAll("line")
                .data(filteredLinks)
                .join("line")
                .attr("stroke", d => {
                    // 根据连线类型设置不同颜色
                    if ((d.source.group === 1 && d.target.group === 2) || (d.source.group === 2 && d.target.group === 1)) {
                        return "#FF6B6B"; // 当前用户-路线 使用红色
                    } else if ((d.source.group === 2 && d.target.group === 3) || (d.source.group === 3 && d.target.group === 2)) {
                        // 检查路线节点是否与用户直接相连，如果是则使用红色，否则使用青色
                        const routeNode = d.source.group === 2 ? d.source : d.target;
                        const hasUserConnection = data.links.some(link => 
                            ((link.source.id === routeNode.id || link.target.id === routeNode.id) && 
                             (link.source.group === 1 || link.target.group === 1))
                        );
                        return hasUserConnection ? "#FF6B6B" : "#4ECDC4"; // 用户相关的路线-目的地 使用红色，目的地自己的路线 使用青色
                    } else {
                        return "#999"; // 其他连线使用灰色
                    }
                })
                .attr("stroke-width", d => Math.sqrt(d.value));

            // 绘制节点
            const node = svg.append("g")
                .attr("stroke", "#fff")
                .attr("stroke-width", 1.5)
                .selectAll("circle")
                .data(data.nodes)
                .join("circle")
                .attr("r", d => {
                    // 根据节点类型设置不同大小
                    if (d.group === 1) return 16; // 用户
                    if (d.group === 2) return 12; // 路线
                    if (d.group === 3) return 16; // 目的地 - 增大尺寸以突出显示
                    return 6; // 相似用户
                })
                .attr("fill", d => {
                    // 检查路线节点是否与用户直接相连，如果是则使用淡黄色，否则使用青色
                    if (d.group === 2) { // 路线节点
                        const hasUserConnection = data.links.some(link => 
                            ((link.source.id === d.id || link.target.id === d.id) && 
                             (link.source.group === 1 || link.target.group === 1))
                        );
                        return hasUserConnection ? '#FFE566' : '#4ECDC4'; // 与用户相连的路线使用淡黄色，其他路线使用青色
                    } else {
                        return colorMap[d.group] || '#999';
                    }
                })
                .call(drag(simulation));

            // HTML实体解码函数
            function decodeHtmlEntities(text) {
                if (!text) return '';
                
                // 创建临时DOM元素来解码HTML实体
                var textArea = document.createElement('textarea');
                textArea.innerHTML = text;
                return textArea.value;
            }
            
            // 添加节点标签
            const label = svg.append("g")
                .attr("class", "labels")
                .selectAll("text")
                .data(data.nodes)
                .join("text")
                .text(d => decodeHtmlEntities(d.label))
                .attr("font-size", d => {
                    // 根据节点类型设置字体大小
                    if (d.group === 3) return 14; // 目的地 使用较大字体
                    if (d.group === 4) return 8; // 相似用户 使用更小字体
                    if (d.group === 1) return 10; // 当前用户 使用较小字体
                    return 9; // 路线 使用更小字体
                })
                .attr("dx", d => {
                    // 根据节点大小调整标签位置，适应新的字体大小
                    if (d.group === 3) return 28; // 目的地节点较大，标签偏移要更大
                    if (d.group === 1) return 20; // 当前用户
                    if (d.group === 2) return 18; // 路线
                    return 12; // 相似用户
                })
                .attr("dy", 6)
                .attr("fill", "#333");

            // 更新节点和连线位置
            simulation.on("tick", () => {
                link
                    .attr("x1", d => Math.max(10, Math.min(width - 10, d.source.x)))
                    .attr("y1", d => {
                        // 对路线节点设置更严格的边界限制
                        if (d.source.group === 2) {
                            return Math.max(40, Math.min(height - 40, d.source.y));
                        } else {
                            return Math.max(10, Math.min(height - 10, d.source.y));
                        }
                    })
                    .attr("x2", d => Math.max(10, Math.min(width - 10, d.target.x)))
                    .attr("y2", d => {
                        // 对路线节点设置更严格的边界限制
                        if (d.target.group === 2) {
                            return Math.max(40, Math.min(height - 40, d.target.y));
                        } else {
                            return Math.max(10, Math.min(height - 10, d.target.y));
                        }
                    });

                node
                    .attr("cx", d => {
                        d.x = Math.max(15, Math.min(width - 15, d.x)); // 减小水平边界限制
                        return d.x;
                    })
                    .attr("cy", d => {
                        // 为路线节点(group=2)设置更严格的边界限制，防止出现在上下边缘
                        if (d.group === 2) {  // 路线节点
                            d.y = Math.max(40, Math.min(height - 40, d.y)); // 更严格的垂直边界限制
                        } else {
                            d.y = Math.max(15, Math.min(height - 15, d.y)); // 其他节点的边界限制
                        }
                        return d.y;
                    });

                label
                    .attr("x", d => {
                        // 确保标签文本也在边界内
                        const fontSize = d.group === 4 ? 10 : 12;
                        const estimatedLabelWidth = d.label.length * (fontSize * 0.6); // 估算标签宽度
                        return Math.max(estimatedLabelWidth/2 + 5, Math.min(width - estimatedLabelWidth/2 - 5, d.x));
                    })
                    .attr("y", d => {
                        // 考虑标签高度，防止文字在边界处被截断
                        const fontSize = d.group === 4 ? 8 : d.group === 3 ? 14 : d.group === 1 ? 10 : 9;
                        // 为标签留出足够的垂直空间，防止文字超出边界
                        return Math.max(fontSize + 5, Math.min(height - 5, d.y));
                    });
            });

            // 拖拽功能
            function drag(simulation) {
                function dragstarted(event, d) {
                    if (!event.active) simulation.alphaTarget(0.3).restart();
                    d.fx = d.x;
                    d.fy = d.y;
                }

                function dragged(event, d) {
                    d.fx = event.x;
                    d.fy = event.y;
                }

                function dragended(event, d) {
                    if (!event.active) simulation.alphaTarget(0);
                    d.fx = null;
                    d.fy = null;
                }

                return d3.drag()
                    .on("start", dragstarted)
                    .on("drag", dragged)
                    .on("end", dragended);
            }
        })
        .catch(error => {
            console.error('加载知识图谱数据时出错:', error);
            container.innerHTML = '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #666;">知识图谱加载失败</div>';
        });
}

// 编辑用户函数
function editUser(userId) {
    fetch(`/users/api/get-user/${userId}/`)
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                const user = data.user;
                document.getElementById('userId').value = user.user_id;
                document.getElementById('userName').value = user.user_name;
                document.getElementById('userEmail').value = user.email;
                document.getElementById('userPassword').value = ''; // 不显示密码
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