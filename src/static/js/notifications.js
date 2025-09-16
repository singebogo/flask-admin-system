class NotificationUIManager {
    constructor(containerId){
        this.container = document.getElementById(containerId);
        this.states = {
            empty: this.container.querySelector('.notification-empty-state'),
            loading: this.container.querySelector('.notification-loading-state'),
            error: this.container.querySelector('.notification-error-state'),
            list: this.container.querySelector('.notification-list-container')
        };

        this.initEventListeners();
    }

    initEventListeners() {
        // 重新加载按钮点击事件
        const retryBtn = this.states.error.querySelector('.retry-load-btn');
        if (retryBtn) {
            retryBtn.addEventListener('click', () => {
                this.showLoading();
                // 触发自定义事件，让外部处理重新加载
                this.container.dispatchEvent(new CustomEvent('retryLoadNotifications'));
            });
        }
    }

    showEmpty() {
        this.hideAll();
        this.states.empty.classList.remove('d-none');
    }

    showLoading() {
        this.hideAll();
        this.states.loading.classList.remove('d-none');
    }

    showError() {
        this.hideAll();
        this.states.error.classList.remove('d-none');
    }

    showList() {
        this.hideAll();
        this.states.list.classList.remove('d-none');
    }

    hideAll() {
        Object.values(this.states).forEach(state => {
            state.classList.add('d-none');
        });
    }

    renderNotifications(notifications) {
        if (!notifications || notifications.length === 0) {
            this.showEmpty();
            return;
        }

        // 清空列表容器
        this.states.list.innerHTML = '';

        // 添加通知项
        notifications.forEach(notification => {
            const notificationElement = this.createNotificationElement(notification);
            this.states.list.appendChild(notificationElement);
        });

        this.showList();
    }

    createNotificationElement(notification) {
        const item = document.createElement('div');
        item.className = `dropdown-item notification-item ${notification.unread ? 'unread' : ''} ${notification.priority === 'high' ? 'notification-priority-high' : ''}`;
        item.dataset.notificationId = notification.id;

        // 根据类型设置图标
        const icon = this.getIconForType(notification.type);
        const priorityBadge = notification.priority === 'high' ?
            '<span class="badge bg-danger ms-2"><i class="fas fa-exclamation-circle"></i> 重要</span>' : '';

        // 分类徽章（如果有）
        const categoryBadge = notification.category ?
            `<span class="badge notification-category-badge bg-secondary me-2">${notification.category}</span>` : '';

        item.innerHTML = `
            <div class="d-flex justify-content-between align-items-start mb-1">
                <div class="d-flex align-items-center">
                    <i class="${icon} me-2 ${this.getColorForType(notification.type)}"></i>
                    <strong class="notification-title">${this.escapeHtml(notification.title)}</strong>
                    ${priorityBadge}
                </div>
                <div>
                    ${categoryBadge}
                    ${notification.unread ? '<span class="badge bg-primary badge-sm">新</span>' : ''}
                </div>
            </div>
            <div class="notification-content text-break mb-2">
                ${this.escapeHtml(notification.content)}
            </div>
            <div class="d-flex justify-content-between align-items-center">
                <small class="notification-time">
                    <i class="far fa-clock me-1"></i> ${notification.time_ago}
                </small>
                <div class="notification-actions">
                    ${notification.unread ? `
                    <button class="btn btn-sm btn-outline-secondary mark-as-read-btn" title="标记为已读">
                        <i class="fas fa-check"></i>
                    </button>
                    ` : ''}
                    <button class="btn btn-sm btn-outline-danger delete-btn ms-1" title="删除">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </div>
        `;

        // 添加点击事件
        if (notification.action_url) {
            item.style.cursor = 'pointer';
            item.addEventListener('click', (e) => {
                if (!e.target.closest('.notification-actions')) {
                    window.location.href = notification.action_url;
                }
            });
        }

        // 添加标记为已读按钮事件
        const markAsReadBtn = item.querySelector('.mark-as-read-btn');
        if (markAsReadBtn) {
            markAsReadBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                this.markAsRead(notification.id, item);
            });
        }

        // 添加删除按钮事件
        const deleteBtn = item.querySelector('.delete-btn');
        if (deleteBtn) {
            deleteBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                this.deleteNotification(notification.id, item);
            });
        }

        return item;
    }

    getIconForType(type) {
        const icons = {
            info: 'fas fa-info-circle',
            success: 'fas fa-check-circle',
            warning: 'fas fa-exclamation-triangle',
            error: 'fas fa-exclamation-circle',
            system: 'fas fa-cog',
            message: 'fas fa-envelope',
            comment: 'fas fa-comment',
            order: 'fas fa-shopping-cart',
            default: 'fas fa-bell'
        };
        return icons[type] || icons.default;
    }

    getColorForType(type) {
        const colors = {
            info: 'text-info',
            success: 'text-success',
            warning: 'text-warning',
            error: 'text-danger',
            system: 'text-primary',
            message: 'text-primary',
            comment: 'text-info',
            order: 'text-success',
            default: 'text-secondary'
        };
        return colors[type] || colors.default;
    }

    markAsRead(notificationId, element) {
        // 发送API请求标记为已读
        fetch(`/notifications/api/notifications/${notificationId}/read`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCSRFToken()
            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                element.classList.remove('unread');
                const badge = element.querySelector('.badge.bg-primary');
                if (badge) badge.remove();

                const markAsReadBtn = element.querySelector('.mark-as-read-btn');
                if (markAsReadBtn) markAsReadBtn.remove();

                // 更新未读计数
                this.updateUnreadCount(data.unread_count);
            }
        })
        .catch(error => {
            console.error('标记为已读失败:', error);
        });
    }

    deleteNotification(notificationId, element) {
        if (confirm('确定要删除这条通知吗？')) {
            // 发送API请求删除通知
            fetch(`/notifications/api/notifications/${notificationId}`, {
                method: 'DELETE',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCSRFToken()
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    element.remove();

                    // 检查是否还有通知
                    const remainingNotifications = this.states.list.querySelectorAll('.notification-item');
                    if (remainingNotifications.length === 0) {
                        this.showEmpty();
                    }
                }
            })
            .catch(error => {
                console.error('删除通知失败:', error);
            });
        }
    }

    updateUnreadCount(count) {
        // 更新徽章计数
        const badge = document.getElementById('notificationBadge');
        if (badge) {
            badge.textContent = count;
            badge.style.display = count > 0 ? 'block' : 'none';
        }

        // 更新计数文本
        const countElement = document.getElementById('notificationsCount');
        if (countElement) {
            countElement.textContent = `${count} 条未读通知`;
        }
    }

    getCSRFToken() {
        return document.querySelector('meta[name="csrf-token"]')?.content || '';
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

document.addEventListener('DOMContentLoaded', function() {
    window.notificationUI = new NotificationUIManager('notificationsContainer');

    // 监听重新加载事件
    document.getElementById('notificationsContainer').addEventListener('retryLoadNotifications', function() {
        // 这里可以触发实际的加载逻辑
        if (window.notificationManager) {
            window.notificationManager.loadNotifications();
        }
    });
});