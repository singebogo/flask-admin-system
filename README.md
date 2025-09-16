# flask-admin-system🚀
    基于Flask、AdminLET框架搭建的后台管理系统系统框架

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue)](https://python.org)
[![Code Style: Black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

> A brief one-liner describing your project.

**Key Features**:
- 📦 Installation
- 🛠 Usage
- ✅ screenshots/GIFs
- 🤝 Contributing
- 📄 License

---
## 📦 Installation
        
### Clone the repo
    git clone [flask-admin-system.git](https://github.com/singebogo/flask-admin-system.git)
    cd flask-admin-system
### Create a .env file
    virtualenv .env
### Install dependencies
    pip install -r requirements.txt

### For development:
    pip install -r dev-requirements.txt
    
### Migrate Model
    set Flask_db = run.py
    flask db init
    flask db migrate 
    flask db upgrade 
### run 
    python run.py    

---
# 🛠 Usage
## 📂 Project Structure
        
    - run.py
    │  cli.py
    │  context_processors.py
    │  decorators.py
    │  extensions.py
    │  __init__.py
    │
    ├─api
    │  │  api.py
    │  │  __init__.py
    ├─config
    │  │  config.py
    │  │  development.py
    │  │  production.py
    │  │  testing.py
    │  │  __init__.py
    ├─controllers
    │  │  admin.py
    │  │  auth.py
    │  │  email_settings.py
    │  │  logs.py
    │  │  menus.py
    │  │  notifications.py
    │  │  permission.py
    │  │  stats.py
    │  │  __init__.py
    ├─forms
    │  │  EmailSettingsForm.py
    │  │  loginForm.py
    │  │  menusForms.py
    │  │  profileForm.py
    │  │  RegistrationForm.py
    │  │  twoFAForm.py
    │  │  __init__.py
    │  │
    ├─models
    │  │  __init__.py
    │  │
    ├─services
    │  │  logger.py
    │  │  VisitTracker.py
    │  │  __init__.py
    │
    ├─static
    │  ├─AdminLTE
    │  │  └─dist
    │  ├─images
    │  │      default-avatar.jpg
    │  │      img.png
    │  │      login-bg.png
    │  │      user2-160x160.jpg
    │  │
    │  ├─jquery
    │  │  └─js
    │  │          jquery.min.js
    │  │
    │  └─js
    │          notifications.js
    ├─tasks
    │      notification_tasks.py
    │      __init__.py
    │
    ├─templates
    │  │  404.html
    │  │  base.html
    │  │  _macros.html
    │  │  _macros1.html
    │  │
    │  └─admin
    │      │  404.html
    │      │  backup.html
    │      │  dashboard.html
    │      │  enable_2fa.html
    │      │  login.html
    │      │  report_template.html
    │      │  setup_2fa.html
    │      │  verify_2fa.html
    │      │
    │      ├─categories
    │      │      list.html
    │      │
    │      ├─email
    │      │      report_notification.html
    │      │      settings.html
    │      │      test.html
    │      │
    │      ├─menus
    │      │      add.html
    │      │      edit.html
    │      │      index.html
    │      │      _menu_row.html
    │      │
    │      ├─notifications
    │      │      list.html
    │      │      settings.html
    │      │
    │      ├─partials
    │      │      footer.html
    │      │      navbar.html
    │      │      sidebar.html
    │      │      sidebar2.html
    │      │
    │      ├─permissions
    │      │      index.html
    │      │      role_permissions.html
    │      │
    │      ├─posts
    │      │      list.html
    │      │
    │      ├─roles
    │      │      add_role.html
    │      │      edit_role.html
    │      │      list.html
    │      │
    │      ├─settings
    │      │      email.html
    │      │      site.html
    │      │
    │      ├─tags
    │      │      list.html
    │      │
    │      └─users
    │              add.html
    │              edit.html
    │              list.html
    │              profile.html
    │              register.html
    │
    ├─utils
    │  │  backup.py
    │  │  email.py
    │  │  menu_init.py
    │  │  notifications.py
    │  │  permissions.py
    │  │  permission_init.py
    │  │  stats.py
    │  │  system.py
    │  │  __init__.py
  
# 🎨screenshots/GIFs
![注册](vx_images/7312614250957.png)
![登录](vx_images/167302614269383.png)
![控制台](vx_images/356372614257250.png)
![权限管理](vx_images/48332714270085.png)
![系统设置](vx_images/206712714266640.png)
![消息管理](vx_images/298832714262394.png)

![菜单管理](vx_images/419462714280274.png)

![普通用户](vx_images/528292714277878.png)

# 🤝 Contributing
    python
    flask
    [AdminLTE](https://github.com/ColorlibHQ/AdminLTE/releases)

# 📄 License

    Distributed under the MIT License. See LICENSE for details.    
