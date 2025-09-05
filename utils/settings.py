import json
import os
from PyQt5.QtCore import QSettings

class SettingsManager:
    """系统设置管理器，用于保存和加载用户设置"""
    
    def __init__(self):
        # 使用Qt的QSettings保存应用程序设置
        self.settings = QSettings("Med3DVision", "MedicalImaging")
        
        # 最近文件列表的最大数量
        self.MAX_RECENT_FILES = 10
        
    def get_last_open_dir(self):
        """获取最后打开文件的目录"""
        return self.settings.value("last_open_dir", os.path.expanduser("~"))
        
    def set_last_open_dir(self, dir_path):
        """设置最后打开文件的目录"""
        self.settings.setValue("last_open_dir", dir_path)
        
    def get_last_save_dir(self):
        """获取最后保存文件的目录"""
        return self.settings.value("last_save_dir", os.path.expanduser("~"))
        
    def set_last_save_dir(self, dir_path):
        """设置最后保存文件的目录"""
        self.settings.setValue("last_save_dir", dir_path)
        
    def get_recent_files(self):
        """获取最近打开的文件列表"""
        return self.settings.value("recent_files", [])
        
    def add_recent_file(self, file_path):
        """添加文件到最近打开列表"""
        recent_files = self.get_recent_files()
        
        # 如果文件已在列表中，先移除
        if file_path in recent_files:
            recent_files.remove(file_path)
            
        # 添加到列表开头
        recent_files.insert(0, file_path)
        
        # 限制列表长度
        if len(recent_files) > self.MAX_RECENT_FILES:
            recent_files = recent_files[:self.MAX_RECENT_FILES]
            
        # 保存更新后的列表
        self.settings.setValue("recent_files", recent_files)
        
    def remove_recent_file(self, file_path):
        """从最近打开列表中移除文件"""
        recent_files = self.get_recent_files()
        
        if file_path in recent_files:
            recent_files.remove(file_path)
            self.settings.setValue("recent_files", recent_files)
            
    def get_window_geometry(self):
        """获取窗口几何信息"""
        return self.settings.value("window_geometry")
        
    def set_window_geometry(self, geometry):
        """设置窗口几何信息"""
        self.settings.setValue("window_geometry", geometry)
        
    def get_volume_rendering_quality(self):
        """获取体绘制质量设置"""
        return self.settings.value("volume_rendering_quality", 1)  # 0:低, 1:中, 2:高
        
    def set_volume_rendering_quality(self, quality):
        """设置体绘制质量"""
        self.settings.setValue("volume_rendering_quality", quality)
    