import sys
import threading
import time
import requests
from PyQt5.QtWidgets import QApplication, QWidget, QSystemTrayIcon, QMenu, QAction, QMessageBox
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QPainter, QFont, QLinearGradient, QColor, QPen, QIcon, QPixmap
from PyQt5.QtGui import QFontDatabase
import os

# 创建一个信号类用于线程间通信
class SSESignals(QObject):
    text_received = pyqtSignal(str)
    status_changed = pyqtSignal(str)

class LyricWindow(QWidget):
    def __init__(self):
        super().__init__()
        
        # SSE连接设置
        self.HOST = 'http://192.168.0.10:9999'
        self.EVENT_URL = f'{self.HOST}/subscribe-player-status?lyricLineText'

        # SSE相关变量
        self.sse_thread = None
        self.sse_running = False
        self.stop_event = threading.Event()
        self.signals = SSESignals()
        
        # 托盘图标相关变量
        self.tray_icon = None
        
        # 设置窗口属性
        self.setWindowFlags(
            Qt.FramelessWindowHint |  # 无边框
            Qt.WindowStaysOnTopHint | # 始终置顶
            Qt.Tool                   # 工具窗口，不在任务栏显示
        )
        
        # 设置窗口透明
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        # 设置窗口位置和大小
        screen = QApplication.primaryScreen().geometry()
        margin = 40
        self.setGeometry(
            margin,  # x坐标：左侧留80像素
            screen.height() - 150 - margin,  # y坐标：底部留80像素
            screen.width() - 2 * margin,  # 宽度：屏幕宽度减去左右边距
            150  # 高度：固定150像素
        )
        
        # 初始化变量
        self.current_text = "等待歌词..."
        
        # 文字渐变颜色
        self.text_gradient = [
            QColor(49,163,245),  # 淡蓝色
            QColor(23,133,255)
        ]

   
        # 设置字体
        self.font = QFont("Microsoft YaHei", 48, QFont.Bold)
        
        # 连接信号和槽
        self.signals.text_received.connect(self.update_text)
        self.signals.status_changed.connect(self.update_status)
        
        # 创建托盘图标
        self.create_tray_icon()
        
        # 首次启动应用
        self.start_sse()
        
    def update_text(self, text):
        """更新显示的文本内容"""
        self.current_text = text
        self.update()  # 触发重绘
        
    def update_status(self, status):
        """更新连接状态"""
        self.current_text = status
        self.update()
        
    def paintEvent(self, event):
        """绘制窗口内容"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.LosslessImageRendering, True)
        painter.setRenderHint(QPainter.Antialiasing, True)  # 开启抗锯齿
        painter.setRenderHint(QPainter.TextAntialiasing, True)  # 文字抗锯齿
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)  # 添加平滑变换     
        # 设置文字渐变 - 从上到下
        text_gradient = QLinearGradient(0, 0, 0, self.height())
        
        # 设置两个颜色的渐变
        text_gradient.setColorAt(0.0, self.text_gradient[0])  # 顶部颜色
        text_gradient.setColorAt(1.0, self.text_gradient[1])  # 底部颜色
        
        # 设置文本字体
        painter.setFont(self.font)
        
        # 首先绘制白色描边（使用稍微大一点的笔触）
        painter.setPen(QPen(QColor(255,255,255), 3))  # 白色，3像素宽
        # 绘制描边文本（稍微偏移多个位置来模拟描边效果）
        for dx, dy in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
            painter.drawText(self.rect().adjusted(dx, dy, dx, dy), Qt.AlignCenter, self.current_text)
        
        # 然后绘制渐变填充的文字
        painter.setPen(QPen(text_gradient, 1))
        painter.drawText(self.rect(), Qt.AlignCenter, self.current_text)
        
    def setWindowStyles(self):
        """设置窗口样式以实现鼠标穿透和WS_EX_NOACTIVATE"""
        # 设置鼠标穿透
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        
        # 设置WS_EX_NOACTIVATE等效样式
        try:
            import ctypes
            from ctypes import wintypes
            
            GWL_EXSTYLE = -20
            WS_EX_NOACTIVATE = 0x08000000
            WS_EX_TRANSPARENT = 0x00000020
            
            # 获取窗口句柄
            hwnd = int(self.winId())
            
            # 获取当前扩展样式
            current_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            # 添加NOACTIVATE和TRANSPARENT样式
            new_style = current_style | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
        except Exception as e:
            print(f"设置窗口样式时出错: {e}")
    
    def create_tray_icon(self):
        """创建系统托盘图标"""
        # 创建托盘图标
        self.tray_icon = QSystemTrayIcon(self)
        
        # 尝试加载外部图片文件作为图标
        icon_path = "music.png"
        if os.path.exists(icon_path):
            # 使用外部图片文件
            self.tray_icon.setIcon(QIcon(icon_path))
        else:
            # 如果文件不存在，创建简单的默认图标
            icon_pixmap = QPixmap(64, 64)
            icon_pixmap.fill(QColor(30, 144, 255))  # 蓝色背景
            # 在图标上绘制一个简单的音乐符号
            painter = QPainter(icon_pixmap)
            painter.setPen(QPen(Qt.white, 3))
            painter.drawText(icon_pixmap.rect(), Qt.AlignCenter, "♪")
            painter.end()
            self.tray_icon.setIcon(QIcon(icon_pixmap))
        
        self.tray_icon.setToolTip("歌词显示")
        
        # 创建托盘菜单
        tray_menu = QMenu()
        
        # 创建菜单项
        self.start_action = QAction("启动", self)
        self.start_action.triggered.connect(self.start_sse)
        
        self.stop_action = QAction("停止", self)
        self.stop_action.triggered.connect(self.stop_sse)
        
        exit_action = QAction("退出", self)
        exit_action.triggered.connect(self.quit_app)
        
        # 添加菜单项
        tray_menu.addAction(self.start_action)
        tray_menu.addAction(self.stop_action)
        tray_menu.addSeparator()
        tray_menu.addAction(exit_action)
        
        # 设置菜单
        self.tray_icon.setContextMenu(tray_menu)
        
        # 显示托盘图标
        self.tray_icon.show()
        
        # 更新菜单状态
        self.update_tray_menu()
    
    def update_tray_menu(self):
        """更新托盘菜单状态"""
        self.start_action.setEnabled(not self.sse_running)
        self.stop_action.setEnabled(self.sse_running)
    
    def sse_listener(self):
        """监听SSE事件的线程函数"""
        self.sse_running = True
        self.signals.status_changed.emit("正在连接...")
        self.update_tray_menu()
        
        max_retries = 10  # 最大重试次数
        retry_delay = 2     # 重试延迟(秒)
        retry_count = 0
        
        while retry_count < max_retries and not self.stop_event.is_set():
            try:
                response = requests.get(self.EVENT_URL, stream=True, timeout=30)
                retry_count = 0  # 重置重试计数
                current_event = None
                
                self.signals.status_changed.emit("连接成功")
                
                for line in response.iter_lines():
                    if self.stop_event.is_set():
                        break
                        
                    if line:
                        line_str = line.decode('utf-8')
                        if line_str.startswith('event:'):
                            # 提取事件类型
                            current_event = line_str[6:].strip()
                        elif line_str.startswith('data:') and current_event == 'lyricLineText':
                            data = line_str[5:].strip()
                            if data and data != 'null':
                                # 移除可能的引号
                                if data.startswith('"') and data.endswith('"'):
                                    data = data[1:-1]
                                
                                # 发送信号更新UI
                                self.signals.text_received.emit(data)
                
                # 如果正常退出循环，则不需要重试
                break
                
            except requests.exceptions.RequestException as e:
                print(f"SSE连接错误: {e}")
                retry_count += 1
                
                # 发送信号更新UI显示连接状态
                self.signals.status_changed.emit(f"连接中断，尝试重连 ({retry_count}/{max_retries})")
                
                # 等待一段时间后重试
                for i in range(retry_delay * 10):
                    if self.stop_event.is_set():
                        break
                    time.sleep(0.1)
        
        # 如果达到最大重试次数仍未连接成功
        if retry_count >= max_retries and not self.stop_event.is_set():
            self.signals.status_changed.emit("连接失败，请检查网络")
        
        # 清理状态
        self.sse_running = False
        self.update_tray_menu()
        self.stop_event.clear()
    
    def start_sse(self):
        """启动SSE连接"""
        if not self.sse_running:
            self.stop_event.clear()
            self.sse_thread = threading.Thread(target=self.sse_listener, daemon=True)
            self.sse_thread.start()
    
    def stop_sse(self):
        """停止SSE连接"""
        if self.sse_running:
            self.stop_event.set()
            self.signals.text_received.emit("")
            self.signals.status_changed.emit("") #已停止
    
    def quit_app(self):
        """退出应用程序"""
        # 停止SSE连接
        self.stop_sse()
        
        # 隐藏托盘图标
        if self.tray_icon:
            self.tray_icon.hide()
            self.tray_icon.deleteLater()
        
        # 关闭主窗口
        self.close()
        
        # 强制退出应用程序
        QApplication.instance().quit()
        
        # 确保进程终止
        import os
        os._exit(0)

# 示例使用代码
if __name__ == "__main__":
    app = QApplication(sys.argv)
    # 设置应用程序的高DPI支持
    app.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    
    # 创建歌词窗口
    lyric_window = LyricWindow()
    lyric_window.show()
    
    # 设置窗口样式（需要在窗口显示后调用）
    lyric_window.setWindowStyles()
    
    sys.exit(app.exec_())
