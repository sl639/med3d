import vtk
import numpy as np
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                            QLabel, QComboBox, QSlider, QMessageBox, QSplitter,QGroupBox, QFormLayout,QDoubleSpinBox)
from PyQt5.QtCore import Qt, pyqtSignal, pyqtSlot
from vtk.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from utils.logger import logger

class SegmentationTool(QWidget):
    """图像分割工具，支持阈值分割、区域生长等功能"""

    segmentationUpdated = pyqtSignal(object)  # 发送分割结果

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent

        # 初始化变量
        self.image_data = None
        self.segmentation_mask = None
        self.selected_label = 1
        self.brush_size = 5
        self.lower_threshold = 50  # 阈值下限
        self.upper_threshold = 200  # 阈值上限
        self.threshold_range = [self.lower_threshold, self.upper_threshold]
        self.is_dragging = False # 新增：标记是否正在拖拽

        # 初始化UI
        self.init_ui()

        # 初始化VTK
        self.init_vtk()

        # 连接信号槽
        self.connect_signals()

    def init_ui(self):
        """初始化UI布局，包括创建vtk_widget"""
        main_layout = QVBoxLayout(self)

        # 创建分割参数分组框
        self.params_group = QGroupBox("分割参数")
        params_layout = QFormLayout()

        # 分割方法选择
        self.method_combo = QComboBox()
        self.method_combo.addItems(["阈值分割", "区域生长", "手动绘制"])
        params_layout.addRow("分割方法:", self.method_combo)

        # 阈值最小值
        self.lower_threshold_spin = QDoubleSpinBox()
        self.lower_threshold_spin.setRange(0, 1000)
        self.lower_threshold_spin.setValue(self.lower_threshold)
        params_layout.addRow("阈值下限:", self.lower_threshold_spin)

        # 阈值最大值
        self.upper_threshold_spin = QDoubleSpinBox()
        self.upper_threshold_spin.setRange(0, 1000)
        self.upper_threshold_spin.setValue(self.upper_threshold)
        params_layout.addRow("阈值上限:", self.upper_threshold_spin)

        # 画笔大小
        self.brush_slider = QSlider(Qt.Horizontal)
        self.brush_slider.setRange(1, 20)
        self.brush_slider.setValue(self.brush_size)
        params_layout.addRow("画笔大小:", self.brush_slider)

        self.params_group.setLayout(params_layout)
        main_layout.addWidget(self.params_group)

        # 创建按钮布局
        button_layout = QHBoxLayout()

        self.apply_button = QPushButton("应用分割")
        self.reset_button = QPushButton("重置")
        self.save_button = QPushButton("保存分割结果")

        button_layout.addWidget(self.apply_button)
        button_layout.addWidget(self.reset_button)
        button_layout.addWidget(self.save_button)

        main_layout.addLayout(button_layout)

        # 创建VTK显示部件（关键：在这里创建vtk_widget）
        self.vtk_widget = QVTKRenderWindowInteractor(self)
        main_layout.addWidget(self.vtk_widget)

    def init_vtk(self):
        """初始化VTK相关组件"""
        # 创建渲染器和交互器
        self.renderer = vtk.vtkRenderer()
        self.vtk_widget.GetRenderWindow().AddRenderer(self.renderer)
        self.interactor = self.vtk_widget.GetRenderWindow().GetInteractor()

        # 设置背景色
        self.renderer.SetBackground(0.1, 0.1, 0.1)

        # 创建交互样式
        self.interactor_style = vtk.vtkInteractorStyleImage()
        self.interactor.SetInteractorStyle(self.interactor_style)

        # 添加事件观察者
        self.interactor.AddObserver("LeftButtonPressEvent", self.on_left_click)
        # self.interactor.AddObserver("MouseMoveEvent", self.on_mouse_drag)
        # self.interactor.AddObserver("LeftButtonReleaseEvent", self.on_left_release)

        # 创建图像映射器和演员
        self.image_mapper = vtk.vtkImageMapper2D()
        self.image_actor = vtk.vtkActor2D()
        self.image_actor.SetMapper(self.image_mapper)
        self.renderer.AddActor(self.image_actor)

        # 创建分割结果映射器和演员
        self.seg_mapper = vtk.vtkImageMapper2D()
        self.seg_actor = vtk.vtkActor2D()
        self.seg_actor.SetMapper(self.seg_mapper)

        # 关键修改：使用vtkImageProperty设置透明度，而非颜色
        seg_property = vtk.vtkImageProperty()
        seg_property.SetOpacity(0.5)  # 设置透明度
        self.seg_actor.SetProperty(seg_property)

        # 创建颜色映射表来设置分割区域的颜色
        self.seg_lut = vtk.vtkLookupTable()
        self.seg_lut.SetNumberOfTableValues(2)
        self.seg_lut.SetTableValue(0, 0, 0, 0, 0)  # 透明
        self.seg_lut.SetTableValue(1, 1, 0, 0, 0.5)  # 半透明红色
        self.seg_lut.Build()
        self.seg_mapper.SetLookupTable(self.seg_lut)
        self.seg_mapper.SetColorWindow(1)
        self.seg_mapper.SetColorLevel(0.5)

        self.renderer.AddActor(self.seg_actor)

        # 初始化交互器
        self.interactor.Initialize()

    def set_volume(self, volume):
        """设置要分割的体数据"""
        if not volume:
            return
            
        self.volume = volume
        
        # 设置图像映射器
        self.image_mapper.SetInputData(volume)
        self.image_mapper.SetOrientationToZ()  # 默认横断面
        
        # 获取体数据信息
        extent = volume.GetExtent()
        slice_count = extent[5] - extent[4] + 1
        self.image_mapper.SetSliceNumber(slice_count // 2)  # 显示中间切片
        
        # 初始化分割掩码
        self.segmentation_mask = vtk.vtkImageData()
        self.segmentation_mask.DeepCopy(volume)
        self.segmentation_mask.AllocateScalars(vtk.VTK_UNSIGNED_CHAR, 1)
        self.segmentation_mask.SetScalarRange(0, 1)
        
        # 设置分割结果映射器
        self.seg_mapper.SetInputData(self.segmentation_mask)
        self.seg_mapper.SetOrientationToZ()
        self.seg_mapper.SetSliceNumber(slice_count // 2)
        
        # 重置相机
        self.renderer.ResetCamera()
        self.preview_widget.GetRenderWindow().Render()
        
        logger.info("分割工具已加载体数据")

    def on_method_changed(self, method):
        """分割方法改变时的处理"""
        self.segmentation_method = method
        
        # 根据选择的方法启用/禁用相应的参数
        if method == "阈值分割":
            self.lower_threshold_spin.setEnabled(True)
            self.upper_threshold_spin.setEnabled(True)
            self.seed_threshold_spin.setEnabled(False)
            self.brush_size_spin.setEnabled(False)
        elif method == "区域生长":
            self.lower_threshold_spin.setEnabled(False)
            self.upper_threshold_spin.setEnabled(False)
            self.seed_threshold_spin.setEnabled(True)
            self.brush_size_spin.setEnabled(False)
        elif method == "手动绘制":
            self.lower_threshold_spin.setEnabled(False)
            self.upper_threshold_spin.setEnabled(False)
            self.seed_threshold_spin.setEnabled(False)
            self.brush_size_spin.setEnabled(True)

    def on_lower_threshold_changed(self, value):
        """下限阈值改变"""
        self.lower_threshold = value

    def on_upper_threshold_changed(self, value):
        """上限阈值改变"""
        self.upper_threshold = value

    def apply_segmentation(self):
        """应用分割算法"""
        if not self.volume:
            QMessageBox.warning(self, "警告", "请先加载体数据")
            return
            
        if self.segmentation_method == "阈值分割":
            self.apply_threshold_segmentation()
        elif self.segmentation_method == "区域生长":
            # 区域生长需要种子点，如果没有设置则提示
            if not hasattr(self, 'seed_points') or not self.seed_points:
                QMessageBox.information(self, "提示", "请在图像上点击设置区域生长的种子点")
                return
            self.apply_region_growing()
        elif self.segmentation_method == "手动绘制":
            # 手动绘制不需要额外处理，已经通过鼠标交互完成
            self.update_segmentation_preview()
        
        # 发射分割更新信号
        self.segmentationUpdated.emit(self.segmentation_mask)

    def apply_threshold_segmentation(self):
        """应用阈值分割"""
        # 创建阈值过滤器
        threshold = vtk.vtkImageThreshold()
        threshold.SetInputData(self.volume)
        threshold.ThresholdBetween(self.lower_threshold, self.upper_threshold)
        threshold.SetInValue(1)
        threshold.SetOutValue(0)
        threshold.Update()
        
        # 保存分割结果
        self.segmentation_mask.DeepCopy(threshold.GetOutput())
        
        # 更新预览
        self.update_segmentation_preview()
        
        logger.info(f"已应用阈值分割: [{self.lower_threshold}, {self.upper_threshold}]")

    def apply_region_growing(self):
        """应用区域生长分割"""
        # 创建区域生长过滤器
        region_grower = vtk.vtkConnectedThreshold()
        region_grower.SetInputData(self.volume)
        
        # 设置种子点
        for seed in self.seed_points:
            region_grower.AddSeed(seed)
        
        # 设置生长范围
        threshold = self.seed_threshold_spin.value()
        mean_intensity = self.calculate_mean_intensity()
        region_grower.SetLower(mean_intensity - threshold)
        region_grower.SetUpper(mean_intensity + threshold)
        
        region_grower.Update()
        
        # 保存分割结果
        self.segmentation_mask.DeepCopy(region_grower.GetOutput())
        
        # 二值化处理
        threshold = vtk.vtkImageThreshold()
        threshold.SetInputData(self.segmentation_mask)
        threshold.ThresholdByLower(0)
        threshold.SetInValue(0)
        threshold.SetOutValue(1)
        threshold.Update()
        
        self.segmentation_mask.DeepCopy(threshold.GetOutput())
        
        # 更新预览
        self.update_segmentation_preview()
        
        logger.info(f"已应用区域生长分割，种子点数量: {len(self.seed_points)}")

    def calculate_mean_intensity(self):
        """计算种子点区域的平均强度"""
        if not hasattr(self, 'seed_points') or not self.seed_points:
            return 0
            
        # 获取体数据的标量值
        scalars = self.volume.GetPointData().GetScalars()
        
        # 计算平均值
        total = 0
        for seed in self.seed_points:
            total += scalars.GetTuple1(self.volume.FindPoint(seed))
            
        return total / len(self.seed_points)

    def on_left_click(self, obj, event):
        """左键点击事件处理（用于区域生长和手动绘制）"""
        if not self.volume:
            return
            
        if self.segmentation_method == "区域生长":
            # 获取点击位置
            interactor = obj
            event_pos = interactor.GetEventPosition()
            
            # 将屏幕坐标转换为世界坐标
            picker = vtk.vtkWorldPointPicker()
            picker.Pick(event_pos[0], event_pos[1], 0, self.renderer)
            world_pos = picker.GetPickPosition()
            
            # 保存种子点
            if not hasattr(self, 'seed_points'):
                self.seed_points = []
            self.seed_points.append(world_pos)
            
            # 在图像上标记种子点
            self.mark_seed_point(world_pos)
            
            logger.info(f"添加区域生长种子点: {world_pos}")
            
        elif self.segmentation_method == "手动绘制":
            # 手动绘制逻辑
            pass  # 简化实现，实际应用中需要更复杂的绘制逻辑

    def mark_seed_point(self, world_pos):
        """在图像上标记种子点"""
        # 创建球体表示种子点
        sphere = vtk.vtkSphereSource()
        sphere.SetCenter(world_pos)
        sphere.SetRadius(2)
        sphere.SetThetaResolution(10)
        sphere.SetPhiResolution(10)
        
        # 创建映射器和演员
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(sphere.GetOutputPort())
        
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        
        # 设置颜色为绿色
        property = vtk.vtkProperty()
        property.SetColor(0, 1, 0)  # 绿色
        actor.SetProperty(property)
        
        # 添加到渲染器
        self.renderer.AddActor(actor)
        
        # 保存种子点演员以便清除
        if not hasattr(self, 'seed_actors'):
            self.seed_actors = []
        self.seed_actors.append(actor)
        
        # 渲染
        self.preview_widget.GetRenderWindow().Render()

    def clear_segmentation(self):
        """清除分割结果"""
        if self.segmentation_mask:
            # 重置分割掩码为全0
            extent = self.segmentation_mask.GetExtent()
            self.segmentation_mask.AllocateScalars(vtk.VTK_UNSIGNED_CHAR, 1)
            self.segmentation_mask.SetScalarRange(0, 1)
            
            # 更新预览
            self.update_segmentation_preview()
            
            # 清除种子点
            if hasattr(self, 'seed_actors'):
                for actor in self.seed_actors:
                    self.renderer.RemoveActor(actor)
                self.seed_actors = []
                self.seed_points = []
            
            # 发射分割更新信号（空分割）
            self.segmentationUpdated.emit(self.segmentation_mask)
            
            logger.info("已清除分割结果")

    def save_segmentation(self):
        """保存分割结果"""
        if not self.segmentation_mask:
            QMessageBox.warning(self, "警告", "没有可保存的分割结果")
            return
            
        from PyQt5.QtWidgets import QFileDialog
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存分割结果", "",
            "NIfTI文件 (*.nii *.nii.gz);;VTK文件 (*.vtk);;MetaImage文件 (*.mha)"
        )
        
        if file_path:
            # 根据文件扩展名选择合适的写入器
            if file_path.endswith('.nii') or file_path.endswith('.nii.gz'):
                writer = vtk.vtkNIFTIImageWriter()
            elif file_path.endswith('.vtk'):
                writer = vtk.vtkImageWriter()
            elif file_path.endswith('.mha'):
                writer = vtk.vtkMetaImageWriter()
            else:
                QMessageBox.warning(self, "警告", "不支持的文件格式")
                return
                
            writer.SetFileName(file_path)
            writer.SetInputData(self.segmentation_mask)
            writer.Write()
            
            QMessageBox.information(self, "成功", f"分割结果已保存到:\n{file_path}")
            logger.info(f"分割结果已保存: {file_path}")

    def update_segmentation_preview(self):
        """更新分割结果预览"""
        if self.segmentation_mask:
            self.seg_mapper.SetInputData(self.segmentation_mask)
            self.preview_widget.GetRenderWindow().Render()
    