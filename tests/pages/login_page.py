"""
登录页面对象模型
"""
import time
from typing import Optional, Tuple
from playwright.sync_api import Page
from utils.element.element_finder import ElementFinder
from .base_page import BasePage
from config.settings import settings


class LoginPage(BasePage):
    """登录页面"""

    def __init__(self, page: Page, finder: Optional[ElementFinder] = None):
        super().__init__(page, finder)

        # 页面URL
        self.url = f"{settings.front_end_url}/login"

        # 页面元素选择器
        self.selectors = {
            "username_input": "input[placeholder='用户名' i], input[placeholder='Username' i]",
            "password_input": "input[type='password']",
            "login_button": "button:has-text('登录'), button:has-text('Login'), button:has-text('Sign in')",
            "remember_me": "input[type='checkbox'] + span:has-text('记住我')",
            "forgot_password": "a:has-text('忘记密码')",
            "error_message": ".el-message--error, .el-notification--error",
            "success_message": ".el-message--success, .el-notification--success",
        }

    def login(self, username: str = None, password: str = None) -> Tuple[bool, str]:
        """
        登录系统

        Args:
            username: 用户名，None则使用配置的默认用户
            password: 密码，None则使用配置的默认密码

        Returns:
            (是否成功, 消息)
        """
        try:
            # 导航到登录页
            self.navigate()
            self.wait_for_loading()

            # 等待登录表单加载
            self.page.wait_for_selector(self.selectors["username_input"], timeout=10000)

            # 输入用户名
            username = username or settings.LOGIN_CONFIG.get("username", "admin")
            self.fill_input(self.selectors["username_input"], username)

            # 输入密码
            password = password or settings.LOGIN_CONFIG.get("password", "admin123")
            self.fill_input(self.selectors["password_input"], password)

            # 点击登录按钮
            self.click_element(self.selectors["login_button"])

            # 等待登录结果
            time.sleep(2)

            # 检查是否登录成功
            if self._check_login_success():
                return True, "登录成功"
            else:
                # 检查错误信息
                error_msg = self._get_error_message()
                return False, error_msg or "登录失败"

        except Exception as e:
            return False, f"登录异常: {str(e)}"

    def _check_login_success(self) -> bool:
        """检查是否登录成功"""
        # 检查URL是否跳转到首页
        current_url = self.get_url()
        if "/home" in current_url or "/dashboard" in current_url:
            return True

        # 检查是否有用户菜单或头像
        user_selectors = [
            ".el-avatar",
            ".user-name",
            ".el-dropdown-link",
            "span:has-text('admin')",
        ]

        for selector in user_selectors:
            if self.is_element_visible(selector):
                return True

        # 检查是否有成功消息
        if self.is_element_visible(self.selectors["success_message"]):
            return True

        return False

    def _get_error_message(self) -> str:
        """获取错误消息"""
        try:
            if self.is_element_visible(self.selectors["error_message"]):
                error_element = self.page.locator(self.selectors["error_message"]).first
                return error_element.inner_text().strip()
        except:
            pass

        # 检查表单验证错误
        error_selectors = [
            ".el-form-item__error",
            ".el-message-box__message",
        ]

        for selector in error_selectors:
            try:
                elements = self.page.locator(selector).all()
                for element in elements:
                    if element.is_visible():
                        return element.inner_text().strip()
            except:
                continue

        return ""

    def logout(self) -> bool:
        """退出登录"""
        try:
            # 查找用户菜单
            user_menu_selectors = [
                ".el-dropdown-link",
                ".user-avatar",
                "span:has-text('admin')",
            ]

            user_menu = None
            for selector in user_menu_selectors:
                if self.is_element_visible(selector):
                    user_menu = self.page.locator(selector).first
                    break

            if not user_menu:
                return False

            # 点击用户菜单
            user_menu.click()
            time.sleep(0.5)

            # 查找退出按钮
            logout_selectors = [
                "li:has-text('退出登录')",
                "li:has-text('Logout')",
                "li:has-text('Sign out')",
            ]

            logout_button = None
            for selector in logout_selectors:
                elements = self.page.locator(selector).all()
                for element in elements:
                    if element.is_visible():
                        logout_button = element
                        break
                if logout_button:
                    break

            if not logout_button:
                return False

            # 点击退出按钮
            logout_button.click()
            time.sleep(1)

            # 检查是否返回到登录页
            return self._check_logout_success()

        except Exception as e:
            print(f"退出登录异常: {e}")
            return False

    def _check_logout_success(self) -> bool:
        """检查是否退出成功"""
        # 检查URL是否跳转到登录页
        current_url = self.get_url()
        if "/login" in current_url:
            return True

        # 检查是否有登录表单
        if self.is_element_visible(self.selectors["username_input"]):
            return True

        return False