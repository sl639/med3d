import sys
from PyQt5.QtWidgets import QApplication, QMainWindow, QTabWidget, QAction, QFileDialog, QMessageBox, QToolBar, QStatusBar
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
import vtk
import os

# 导入自定义组件
from viewers.volume_viewer_3d import VolumeViewer3D
from viewers.slice_viewer_2d import SliceViewer2D
from tools.segmentation_tool import SegmentationTool
from tools.surgical_planner import SurgicalPlanner
from utils.logger import logger
from utils.settings import SettingsManager

class Med3DVision(QMainWindow):
    """医学影像三维可视化与手术规划系统主窗口"""
    
    def __init__(self):
        super().__init__()
        
        # 初始化设置管理器
        self.settings = SettingsManager()
        
        # 初始化UI
        self.init_ui()
        
        # 初始化工具
        self.init_tools()
        
        # 加载最近打开的文件
        self.recent_files = self.settings.get_recent_files()
        
        logger.info("Med3DVision系统启动完成")

    def init_ui(self):
        """初始化用户界面"""
        # 设置窗口标题和大小
        self.setWindowTitle("Med3DVision - 医学影像三维可视化与手术规划系统")
        self.resize(1200, 800)
        
        # 创建中心部件（标签页）
        self.central_widget = QTabWidget()
        self.setCentralWidget(self.central_widget)
        
        # 添加2D和3D视图
        self.slice_viewer = SliceViewer2D(self)
        self.volume_viewer = VolumeViewer3D(self)
        
        self.central_widget.addTab(self.slice_viewer, "2D切片视图")
        self.central_widget.addTab(self.volume_viewer, "3D体数据视图")
        
        # 连接视图间的信号
        self.slice_viewer.sliceChanged.connect(self.volume_viewer.update_slice_plane)
        self.volume_viewer.coordinateChanged.connect(self.slice_viewer.set_crosshair_position)
        
        # 创建菜单栏
        self.create_menu_bar()
        
        # 创建工具栏
        self.create_tool_bar()
        
        # 创建状态栏
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.statusBar.showMessage("就绪")

    def init_tools(self):
        """初始化工具面板"""
        # 创建分割工具
        self.segmentation_tool = SegmentationTool(self)
        self.segmentation_tool.segmentationUpdated.connect(self.update_segmentation)
        self.central_widget.addTab(self.segmentation_tool, "图像分割")
        
        # 创建手术规划工具
        self.surgical_planner = SurgicalPlanner(self)
        self.surgical_planner.probeAdded.connect(self.volume_viewer.add_probe)
        self.surgical_planner.ablationSimulated.connect(self.volume_viewer.simulate_ablation)
        self.surgical_planner.probeMovementToggled.connect(self.volume_viewer.enable_probe_movement)
        self.central_widget.addTab(self.surgical_planner, "手术规划")

    def create_menu_bar(self):
        """创建菜单栏"""
        # 文件菜单
        file_menu = self.menuBar().addMenu("文件")
        
        # 打开文件动作
        open_action = QAction("打开文件", self)
        open_action.setShortcut("Ctrl+O")
        open_action.triggered.connect(self.open_file)
        file_menu.addAction(open_action)
        
        # 最近文件子菜单
        self.recent_menu = file_menu.addMenu("最近文件")
        self.update_recent_files_menu()
        
        # 导出菜单
        export_menu = file_menu.addMenu("导出")
        
        # 导出分割结果
        export_seg_action = QAction("导出分割结果", self)
        export_seg_action.triggered.connect(self.export_segmentation)
        export_menu.addAction(export_seg_action)
        
        # 导出3D模型
        export_model_action = QAction("导出3D模型", self)
        export_model_action.triggered.connect(self.export_3d_model)
        export_menu.addAction(export_model_action)
        
        # 导出手术计划
        export_plan_action = QAction("导出手术计划", self)
        export_plan_action.triggered.connect(self.export_surgical_plan)
        export_menu.addAction(export_plan_action)
        
        # 分隔线
        file_menu.addSeparator()
        
        # 退出动作
        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 视图菜单
        view_menu = self.menuBar().addMenu("视图")
        
        # 显示/隐藏工具栏
        tool_bar_action = QAction("工具栏", self, checkable=True)
        tool_bar_action.setChecked(True)
        tool_bar_action.triggered.connect(self.toggle_tool_bar)
        view_menu.addAction(tool_bar_action)
        
        # 显示/隐藏状态栏
        status_bar_action = QAction("状态栏", self, checkable=True)
        status_bar_action.setChecked(True)
        status_bar_action.triggered.connect(self.toggle_status_bar)
        view_menu.addAction(status_bar_action)
        
        # 工具菜单
        tool_menu = self.menuBar().addMenu("工具")
        
        # 分割工具
        seg_action = QAction("分割工具", self)
        seg_action.triggered.connect(lambda: self.central_widget.setCurrentWidget(self.segmentation_tool))
        tool_menu.addAction(seg_action)
        
        # 手术规划
        plan_action = QAction("手术规划", self)
        plan_action.triggered.connect(lambda: self.central_widget.setCurrentWidget(self.surgical_planner))
        tool_menu.addAction(plan_action)
        
        # 帮助菜单
        help_menu = self.menuBar().addMenu("帮助")
        
        # 使用帮助
        help_action = QAction("使用帮助", self)
        help_action.triggered.connect(self.show_help)
        help_menu.addAction(help_action)
        
        # 关于
        about_action = QAction("关于", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def create_tool_bar(self):
        """创建工具栏"""
        self.tool_bar = QToolBar("主工具栏")
        self.addToolBar(self.tool_bar)
        
        # 打开文件按钮
        open_btn = QAction("打开", self)
        open_btn.triggered.connect(self.open_file)
        self.tool_bar.addAction(open_btn)
        
        # 分隔线
        self.tool_bar.addSeparator()
        
        # 2D视图按钮
        view2d_btn = QAction("2D视图", self)
        view2d_btn.triggered.connect(lambda: self.central_widget.setCurrentWidget(self.slice_viewer))
        self.tool_bar.addAction(view2d_btn)
        
        # 3D视图按钮
        view3d_btn = QAction("3D视图", self)
        view3d_btn.triggered.connect(lambda: self.central_widget.setCurrentWidget(self.volume_viewer))
        self.tool_bar.addAction(view3d_btn)
        
        # 分隔线
        self.tool_bar.addSeparator()
        
        # 分割按钮
        seg_btn = QAction("分割", self)
        seg_btn.triggered.connect(lambda: self.central_widget.setCurrentWidget(self.segmentation_tool))
        self.tool_bar.addAction(seg_btn)
        
        # 手术规划按钮
        plan_btn = QAction("手术规划", self)
        plan_btn.triggered.connect(lambda: self.central_widget.setCurrentWidget(self.surgical_planner))
        self.tool_bar.addAction(plan_btn)

    def update_recent_files_menu(self):
        """更新最近文件菜单"""
        # 清除现有动作
        for action in self.recent_menu.actions():
            self.recent_menu.removeAction(action)
            
        # 添加最近文件
        self.recent_files = self.settings.get_recent_files()
        if self.recent_files:
            for file_path in self.recent_files:
                action = QAction(file_path, self)
                action.triggered.connect(lambda checked, path=file_path: self.open_recent_file(path))
                self.recent_menu.addAction(action)
        else:
            # 没有最近文件
            no_recent_action = QAction("无最近文件", self)
            no_recent_action.setEnabled(False)
            self.recent_menu.addAction(no_recent_action)

    def open_file(self):
        """打开医学影像文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "打开医学影像文件", 
            self.settings.get_last_open_dir(),
            "医学影像文件 (*.dcm *.nii *.nii.gz *.mha *.mhd *.nrrd);;所有文件 (*)"
        )
        
        if file_path:
            try:
                # 加载文件到2D和3D视图
                self.slice_viewer.load_volume(file_path)
                self.volume_viewer.load_volume(file_path)
                
                # 更新最近文件列表
                self.settings.add_recent_file(file_path)
                self.update_recent_files_menu()
                
                # 更新状态栏
                self.statusBar.showMessage(f"已加载: {os.path.basename(file_path)}")
                
                logger.info(f"已加载文件: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "加载失败", f"无法加载文件: {str(e)}")
                logger.error(f"文件加载失败: {str(e)}")

    def open_recent_file(self, file_path):
        """打开最近的文件"""
        if os.path.exists(file_path):
            try:
                self.slice_viewer.load_volume(file_path)
                self.volume_viewer.load_volume(file_path)
                self.statusBar.showMessage(f"已加载: {os.path.basename(file_path)}")
                logger.info(f"已加载最近文件: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "加载失败", f"无法加载文件: {str(e)}")
                logger.error(f"最近文件加载失败: {str(e)}")
                # 从最近文件列表中移除无效文件
                self.settings.remove_recent_file(file_path)
                self.update_recent_files_menu()
        else:
            QMessageBox.warning(self, "文件不存在", f"文件不存在或已被删除: {file_path}")
            # 从最近文件列表中移除不存在的文件
            self.settings.remove_recent_file(file_path)
            self.update_recent_files_menu()

    def update_segmentation(self, segmentation_mask):
        """更新分割结果到视图"""
        self.slice_viewer.update_segmentation(segmentation_mask)
        self.volume_viewer.update_segmentation(segmentation_mask)
        self.statusBar.showMessage("分割结果已更新")

    def export_segmentation(self):
        """导出分割结果"""
        try:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "导出分割结果",
                self.settings.get_last_save_dir(),
                "NIfTI文件 (*.nii *.nii.gz);;VTK文件 (*.vtk);;STL文件 (*.stl)"
            )
            
            if file_path:
                self.volume_viewer.export_segmentation(file_path)
                self.settings.set_last_save_dir(os.path.dirname(file_path))
                self.statusBar.showMessage(f"分割结果已导出到: {file_path}")
                logger.info(f"分割结果已导出: {file_path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"无法导出分割结果: {str(e)}")
            logger.error(f"分割结果导出失败: {str(e)}")

    def export_3d_model(self):
        """导出3D模型"""
        try:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "导出3D模型",
                self.settings.get_last_save_dir(),
                "STL文件 (*.stl);;VTK文件 (*.vtk);;PLY文件 (*.ply)"
            )
            
            if file_path:
                self.volume_viewer.export_3d_model(file_path)
                self.settings.set_last_save_dir(os.path.dirname(file_path))
                self.statusBar.showMessage(f"3D模型已导出到: {file_path}")
                logger.info(f"3D模型已导出: {file_path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"无法导出3D模型: {str(e)}")
            logger.error(f"3D模型导出失败: {str(e)}")

    def export_surgical_plan(self):
        """导出手术计划"""
        try:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "导出手术计划",
                self.settings.get_last_save_dir(),
                "JSON文件 (*.json);;文本文件 (*.txt)"
            )
            
            if file_path:
                plan_data = self.surgical_planner.get_plan_data()
                self.surgical_planner.export_plan(file_path, plan_data)
                self.settings.set_last_save_dir(os.path.dirname(file_path))
                self.statusBar.showMessage(f"手术计划已导出到: {file_path}")
                logger.info(f"手术计划已导出: {file_path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"无法导出手术计划: {str(e)}")
            logger.error(f"手术计划导出失败: {str(e)}")

    def toggle_tool_bar(self, state):
        """显示/隐藏工具栏"""
        if state:
            self.tool_bar.show()
        else:
            self.tool_bar.hide()

    def toggle_status_bar(self, state):
        """显示/隐藏状态栏"""
        if state:
            self.statusBar.show()
        else:
            self.statusBar.hide()

    def show_help(self):
        """显示帮助信息"""
        QMessageBox.information(
            self, "使用帮助",
            "Med3DVision 使用指南:\n\n"
            "1. 打开文件: 使用菜单栏的'文件->打开'或工具栏的'打开'按钮\n"
            "2. 2D视图: 查看医学影像的横断面、矢状面和冠状面\n"
            "3. 3D视图: 查看医学影像的三维体绘制效果\n"
            "4. 图像分割: 对感兴趣区域进行分割标记\n"
            "5. 手术规划: 添加手术探针并模拟手术效果\n"
            "6. 导出功能: 可导出分割结果、3D模型和手术计划"
        )

    def show_about(self):
        """显示关于信息"""
        QMessageBox.about(
            self, "关于 Med3DVision",
            "Med3DVision v1.0\n\n"
            "医学影像三维可视化与手术规划系统\n"
            "用于医学影像的三维可视化、分割和手术规划\n\n"
            "版权所有 © 2023"
        )

    def closeEvent(self, event):
        """窗口关闭事件"""
        logger.info("Med3DVision系统关闭")
        event.accept()

if __name__ == "__main__":
    # 确保中文显示正常
    import matplotlib
    matplotlib.rcParams["font.family"] = ["SimHei", "WenQuanYi Micro Hei", "Heiti TC"]
    
    app = QApplication(sys.argv)
    window = Med3DVision()
    window.show()
    sys.exit(app.exec_())
    