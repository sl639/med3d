import vtk
import os
import numpy as np
import json
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
                             QSlider, QDialog, QPushButton, QDoubleSpinBox, QFormLayout)
from PyQt5.QtCore import Qt, pyqtSignal, pyqtSlot
from vtk.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from utils.logger import logger


class VolumeViewer3D(QWidget):
    """3D体数据查看器，用于显示三维模型和手术规划"""

    coordinateChanged = pyqtSignal(float, float, float)  # 世界坐标

    def __init__(self, parent=None):
        super().__init__(parent)

        # 先初始化变量，确保在init_ui和init_vtk之前
        self.init_variables()

        # 初始化VTK相关组件
        self.init_vtk()

        # 初始化UI
        self.init_ui()

    def init_variables(self):
        """初始化所有实例变量"""
        # 透明度 - 在UI初始化前定义
        self.opacity = 0.8

        # 其他变量
        self.volume = None
        self.volume_actor = None
        self.volume_property = None
        self.segmentation_actor = None
        self.probes = []
        self.slice_cutter = None
        self.enable_slice_cutting = False
        self.enable_probe_movement = False
        self.dragging_probe = None
        self.last_mouse_pos = None
        self.segmentation_mask = None  # 确保这个变量被定义

    def init_vtk(self):
        """初始化VTK渲染相关组件"""
        # 创建渲染窗口和交互器
        self.vtk_widget = QVTKRenderWindowInteractor(self)
        self.renderer = vtk.vtkRenderer()
        self.vtk_widget.GetRenderWindow().AddRenderer(self.renderer)
        self.interactor = self.vtk_widget.GetRenderWindow().GetInteractor()

        # 设置背景色为深灰色
        self.renderer.SetBackground(0.1, 0.1, 0.1)

        # 添加交互样式
        self.interactor_style = vtk.vtkInteractorStyleTrackballCamera()
        self.interactor.SetInteractorStyle(self.interactor_style)

        # 添加事件观察者
        self.interactor.AddObserver("LeftButtonPressEvent", self.on_left_button_press)
        self.interactor.AddObserver("MouseMoveEvent", self.on_mouse_move)
        self.interactor.AddObserver("LeftButtonReleaseEvent", self.on_left_button_release)

        # 添加比例尺 - 使用vtkScalarBarActor
        self.scale_bar = vtk.vtkScalarBarActor()
        self.scale_bar.SetOrientationToHorizontal()
        self.scale_bar.SetPosition(0.1, 0.1)
        self.scale_bar.SetPosition2(0.3, 0.05)

        # 创建一个简单的查找表
        self.scale_lut = vtk.vtkLookupTable()
        self.scale_lut.SetRange(0, 100)
        self.scale_lut.Build()
        self.scale_bar.SetLookupTable(self.scale_lut)

        # 创建比例尺刻度
        scale_bar_label = vtk.vtkTextProperty()
        scale_bar_label.SetFontSize(12)
        scale_bar_label.SetColor(1, 1, 1)  # 白色
        self.scale_bar.SetLabelTextProperty(scale_bar_label)
        self.scale_bar.SetTitleTextProperty(scale_bar_label)

        # 设置比例尺的标尺属性
        self.scale_bar.SetTitle("mm")
        self.scale_bar.SetLabelFormat("%g")
        self.scale_bar.SetBarRatio(0.05)
        self.scale_bar.SetNumberOfLabels(4)

        # 添加到渲染器
        self.renderer.AddActor(self.scale_bar)

        # 添加坐标轴
        self.axes = vtk.vtkAxesActor()
        self.axes.SetTotalLength(50, 50, 50)

        # 创建坐标轴的放置器
        self.axes_widget = vtk.vtkOrientationMarkerWidget()
        self.axes_widget.SetOrientationMarker(self.axes)
        self.axes_widget.SetInteractor(self.interactor)
        self.axes_widget.SetViewport(0.8, 0.0, 1.0, 0.2)  # 右下角
        self.axes_widget.SetEnabled(1)
        self.axes_widget.InteractiveOff()

        # 初始化交互器
        self.interactor.Initialize()

    def init_ui(self):
        """初始化UI布局"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # 添加VTK部件
        main_layout.addWidget(self.vtk_widget)

        # 添加控制面板
        control_layout = QHBoxLayout()

        # 体绘制质量控制
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["低质量", "中质量", "高质量"])
        self.quality_combo.setCurrentIndex(1)  # 默认中质量
        self.quality_combo.currentIndexChanged.connect(self.update_quality)
        control_layout.addWidget(QLabel("体绘制质量:"))
        control_layout.addWidget(self.quality_combo)

        # 透明度控制
        control_layout.addSpacing(20)
        control_layout.addWidget(QLabel("透明度:"))
        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(10, 100)
        self.opacity_slider.setValue(int(self.opacity * 100))  # 现在这里可以安全访问self.opacity了
        self.opacity_slider.valueChanged.connect(self.on_opacity_changed)
        control_layout.addWidget(self.opacity_slider)

        main_layout.addLayout(control_layout)

    def load_volume(self, file_path):
        """加载体数据并进行三维显示"""
        # 清除现有数据
        self.clear_volume()

        # 根据文件扩展名选择合适的读取器
        if file_path.endswith('.dcm') or file_path.endswith('.DCM'):
            reader = vtk.vtkDICOMImageReader()
            reader.SetFileName(file_path)
            # 如果是DICOM序列，需要设置目录
            dir_name = os.path.dirname(file_path)
            if os.path.isdir(dir_name):
                reader.SetDirectoryName(dir_name)
        elif file_path.endswith('.nii') or file_path.endswith('.nii.gz'):
            reader = vtk.vtkNIFTIImageReader()
            reader.SetFileName(file_path)
        elif file_path.endswith('.mha') or file_path.endswith('.mhd'):
            reader = vtk.vtkMetaImageReader()
            reader.SetFileName(file_path)
        elif file_path.endswith('.nrrd'):
            reader = vtk.vtkNrrdReader()
            reader.SetFileName(file_path)
        else:
            # 尝试使用通用图像读取器
            reader = vtk.vtkImageReader2Factory.CreateImageReader2(file_path)
            if not reader:
                raise Exception(f"不支持的文件格式: {file_path}")
            reader.SetFileName(file_path)

        reader.Update()
        self.volume = reader.GetOutput()

        # 更新比例尺
        spacing = self.volume.GetSpacing()
        self.scale_bar.SetUnitsToMillimeters()
        self.scale_bar.SetScale(spacing[0])  # 使用x方向的spacing作为比例尺

        # 创建体绘制
        volume_mapper = vtk.vtkSmartVolumeMapper()
        volume_mapper.SetInputData(self.volume)

        # 设置质量
        quality = self.quality_combo.currentIndex()
        if quality == 0:  # 低质量
            volume_mapper.SetRequestedRenderModeToFastest()
        elif quality == 1:  # 中质量
            volume_mapper.SetRequestedRenderModeToGPU()
        else:  # 高质量
            volume_mapper.SetRequestedRenderModeToBestQuality()

        # 创建体属性
        self.volume_property = vtk.vtkVolumeProperty()
        self.volume_property.ShadeOn()
        self.volume_property.SetInterpolationTypeToLinear()

        # 创建CT的传输函数
        composite_function = vtk.vtkVolumeRayCastCompositeFunction()

        # 设置CT的颜色和不透明度传输函数
        color = vtk.vtkColorTransferFunction()
        color.AddRGBPoint(-1000, 0.0, 0.0, 0.0)  # 空气
        color.AddRGBPoint(-500, 0.5, 0.5, 0.5)   # 脂肪
        color.AddRGBPoint(0, 1.0, 1.0, 1.0)      # 水
        color.AddRGBPoint(500, 1.0, 0.7, 0.7)    # 软组织
        color.AddRGBPoint(1000, 1.0, 0.3, 0.3)   # 骨骼

        opacity = vtk.vtkPiecewiseFunction()
        opacity.AddPoint(-1000, 0.0)
        opacity.AddPoint(-500, 0.1)
        opacity.AddPoint(0, 0.2)
        opacity.AddPoint(500, 0.3)
        opacity.AddPoint(1000, 0.8)

        self.volume_property.SetColor(color)
        self.volume_property.SetScalarOpacity(opacity)
        self.volume_property.SetOpacity(self.opacity)

        # 创建体演员
        self.volume_actor = vtk.vtkVolume()
        self.volume_actor.SetMapper(volume_mapper)
        self.volume_actor.SetProperty(self.volume_property)

        # 添加到渲染器
        self.renderer.AddVolume(self.volume_actor)

        # 添加切片平面（初始隐藏）
        self.create_slice_planes()

        # 重置相机
        self.renderer.ResetCamera()
        self.vtk_widget.GetRenderWindow().Render()

        logger.info(f"3D视图加载完成: {file_path}")

    def create_slice_planes(self):
        """创建三个正交的切片平面，用于与2D视图同步"""
        # 清除现有平面
        for plane in self.slice_planes:
            self.renderer.RemoveActor(plane)
        self.slice_planes.clear()

        if not self.volume:
            return

        # 获取体数据信息
        origin = self.volume.GetOrigin()
        extent = self.volume.GetExtent()
        spacing = self.volume.GetSpacing()

        # 计算中心位置
        center = [
            origin[0] + (extent[1] - extent[0]) * spacing[0] / 2,
            origin[1] + (extent[3] - extent[2]) * spacing[1] / 2,
            origin[2] + (extent[5] - extent[4]) * spacing[2] / 2
        ]

        # 创建三个平面（横断面、矢状面、冠状面）
        orientations = [
            ("横断面", 0, 1, 2),  # X-Y平面，Z轴法向
            ("矢状面", 0, 2, 1),  # X-Z平面，Y轴法向
            ("冠状面", 1, 2, 0)   # Y-Z平面，X轴法向
        ]

        colors = [(1, 0, 0, 0.3), (0, 1, 0, 0.3), (0, 0, 1, 0.3)]  # 红、绿、蓝，带透明度

        for i, (name, x_axis, y_axis, normal_axis) in enumerate(orientations):
            # 创建平面源
            plane_source = vtk.vtkPlaneSource()
            plane_source.SetOrigin(
                origin[0] - 100,
                origin[1] - 100,
                origin[2] - 100
            )
            plane_source.SetPoint1(
                origin[0] + (extent[1] - extent[0]) * spacing[0] + 100,
                origin[1] - 100,
                origin[2] - 100
            )
            plane_source.SetPoint2(
                origin[0] - 100,
                origin[1] + (extent[3] - extent[2]) * spacing[1] + 100,
                origin[2] - 100
            )

            # 创建变换
            transform = vtk.vtkTransform()
            if normal_axis == 0:  # X轴法向（冠状面）
                transform.RotateY(90)
                transform.Translate(center[0], 0, 0)
            elif normal_axis == 1:  # Y轴法向（矢状面）
                transform.RotateX(90)
                transform.Translate(0, center[1], 0)
            else:  # Z轴法向（横断面）
                transform.Translate(0, 0, center[2])

            # 应用变换
            transform_filter = vtk.vtkTransformPolyDataFilter()
            transform_filter.SetInputConnection(plane_source.GetOutputPort())
            transform_filter.SetTransform(transform)

            # 创建映射器和演员
            mapper = vtk.vtkPolyDataMapper()
            mapper.SetInputConnection(transform_filter.GetOutputPort())

            actor = vtk.vtkActor()
            actor.SetMapper(mapper)

            # 设置颜色和透明度
            prop = vtk.vtkProperty()
            prop.SetColor(colors[i][0], colors[i][1], colors[i][2])
            prop.SetOpacity(colors[i][3])
            actor.SetProperty(prop)

            # 默认隐藏
            actor.VisibilityOff()

            # 添加到渲染器和列表
            self.renderer.AddActor(actor)
            self.slice_planes.append({
                "actor": actor,
                "transform": transform,
                "normal_axis": normal_axis,
                "center_coord": center[normal_axis]
            })

    def update_slice_plane(self, plane_index, position):
        """更新切片平面的位置"""
        if not self.slice_planes or plane_index < 0 or plane_index >= len(self.slice_planes):
            return

        plane = self.slice_planes[plane_index]
        normal_axis = plane["normal_axis"]

        # 更新变换
        plane["transform"].Identity()
        if normal_axis == 0:  # X轴法向（冠状面）
            plane["transform"].RotateY(90)
            plane["transform"].Translate(position, 0, 0)
        elif normal_axis == 1:  # Y轴法向（矢状面）
            plane["transform"].RotateX(90)
            plane["transform"].Translate(0, position, 0)
        else:  # Z轴法向（横断面）
            plane["transform"].Translate(0, 0, position)

        plane["center_coord"] = position

        # 显示平面
        plane["actor"].VisibilityOn()

        # 渲染
        self.vtk_widget.GetRenderWindow().Render()

    @pyqtSlot(int)
    def update_quality(self, quality):
        """更新体绘制质量"""
        if not self.volume_actor:
            return

        volume_mapper = self.volume_actor.GetMapper()

        if quality == 0:  # 低质量
            volume_mapper.SetRequestedRenderModeToFastest()
        elif quality == 1:  # 中质量
            volume_mapper.SetRequestedRenderModeToGPU()
        else:  # 高质量
            volume_mapper.SetRequestedRenderModeToBestQuality()

        self.vtk_widget.GetRenderWindow().Render()

    @pyqtSlot(int)
    def on_opacity_changed(self, value):
        """更新透明度"""
        self.opacity = value / 100.0
        if self.volume_property:
            self.volume_property.SetOpacity(self.opacity)
            self.vtk_widget.GetRenderWindow().Render()

    def update_segmentation(self, segmentation_mask):
        """更新分割结果的3D显示"""
        self.segmentation_mask = segmentation_mask

        if not segmentation_mask or not self.volume:
            # 清除现有分割
            if self.segmentation_actor:
                self.renderer.RemoveActor(self.segmentation_actor)
                self.segmentation_actor = None
            return

        try:
            # 清除现有分割
            if self.segmentation_actor:
                self.renderer.RemoveActor(self.segmentation_actor)

            # 使用Marching Cubes算法提取表面
            contour = vtk.vtkMarchingCubes()
            contour.SetInputData(segmentation_mask)
            contour.SetValue(0, 0.5)  # 提取值为0.5的表面（二值掩码的边界）
            contour.Update()

            # 平滑表面
            smoother = vtk.vtkSmoothPolyDataFilter()
            smoother.SetInputData(contour.GetOutput())
            smoother.SetNumberOfIterations(50)
            smoother.SetRelaxationFactor(0.1)
            smoother.FeatureEdgeSmoothingOff()
            smoother.BoundarySmoothingOn()
            smoother.Update()

            # 减少三角形数量
            decimator = vtk.vtkDecimatePro()
            decimator.SetInputData(smoother.GetOutput())
            decimator.SetTargetReduction(0.5)  # 减少50%的三角形
            decimator.PreserveTopologyOn()
            decimator.Update()

            # 创建映射器和演员
            mapper = vtk.vtkPolyDataMapper()
            mapper.SetInputData(decimator.GetOutput())

            self.segmentation_actor = vtk.vtkActor()
            self.segmentation_actor.SetMapper(mapper)

            # 设置颜色和透明度
            property = vtk.vtkProperty()
            property.SetColor(1, 0, 0)  # 红色
            property.SetOpacity(0.7)    # 半透明
            self.segmentation_actor.SetProperty(property)

            # 添加到渲染器
            self.renderer.AddActor(self.segmentation_actor)

            # 确保分割在体绘制前面
            self.segmentation_actor.SetPosition(self.volume_actor.GetPosition())

            # 渲染
            self.renderer.ResetCamera()
            self.vtk_widget.GetRenderWindow().Render()

            logger.info("3D分割结果已更新")
        except Exception as e:
            logger.error(f"更新3D分割结果失败: {str(e)}")

    def toggle_segmentation(self, checked):
        """显示/隐藏分割结果"""
        if self.segmentation_actor:
            self.segmentation_actor.SetVisibility(checked)
            self.vtk_widget.GetRenderWindow().Render()

    def add_probe(self, position=None, angle=None):
        """添加消融探针"""
        if not self.volume:
            return

        # 如果没有指定位置，使用中心位置
        if not position:
            center = self.volume.GetCenter()
            position = (center[0], center[1], center[2])

        # 如果没有指定角度，使用默认角度
        if not angle:
            angle = (0, 0, 0)

        # 创建探针模型（简化为圆柱体）
        probe_length = 100  # 探针长度
        probe_radius = 3    # 探针半径

        # 创建圆柱体
        cylinder = vtk.vtkCylinderSource()
        cylinder.SetRadius(probe_radius)
        cylinder.SetHeight(probe_length)
        cylinder.SetResolution(20)

        # 创建变换
        transform = vtk.vtkTransform()
        transform.Translate(position[0], position[1], position[2])
        transform.RotateX(angle[0])
        transform.RotateY(angle[1])
        transform.RotateZ(angle[2])
        transform.Translate(0, 0, -probe_length / 2)  # 调整原点到一端

        # 创建变换过滤器
        transform_filter = vtk.vtkTransformPolyDataFilter()
        transform_filter.SetInputConnection(cylinder.GetOutputPort())
        transform_filter.SetTransform(transform)

        # 创建映射器和演员
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(transform_filter.GetOutputPort())

        actor = vtk.vtkActor()
        actor.SetMapper(mapper)

        # 设置探针颜色（蓝色）
        property = vtk.vtkProperty()
        property.SetColor(0, 0, 1)
        property.SetOpacity(0.9)
        actor.SetProperty(property)

        # 添加到渲染器
        self.renderer.AddActor(actor)

        # 保存探针数据
        probe_id = len(self.probes) + 1
        probe = {
            "id": probe_id,
            "actor": actor,
            "transform": transform,
            "position": position,
            "angle": angle,
            "length": probe_length,
            "radius": probe_radius
        }
        self.probes.append(probe)

        # 渲染
        self.vtk_widget.GetRenderWindow().Render()

        return probe_id

    def enable_probe_movement(self, enable):
        """启用/禁用探针移动"""
        self.enable_probe_movement = enable
        if enable:
            self.interactor.SetCurrentCursor(vtk.VTK_CURSOR_HAND)
            if self.parent and hasattr(self.parent, 'statusBar'):
                self.parent.statusBar.showMessage("已启用探针移动：点击并拖动可移动探针")
        else:
            self.interactor.SetCurrentCursor(vtk.VTK_CURSOR_DEFAULT)
            self.dragging_probe = None
            if self.parent and hasattr(self.parent, 'statusBar'):
                self.parent.statusBar.showMessage("已禁用探针移动")

    def simulate_ablation(self):
        """模拟消融效果"""
        if not self.probes:
            return

        try:
            # 为每个探针创建消融区域（球体）
            for probe in self.probes:
                position = probe["position"]
                ablation_radius = 15  # 消融半径

                # 创建球体
                sphere = vtk.vtkSphereSource()
                sphere.SetCenter(position)
                sphere.SetRadius(ablation_radius)
                sphere.SetThetaResolution(30)
                sphere.SetPhiResolution(30)

                # 创建映射器和演员
                mapper = vtk.vtkPolyDataMapper()
                mapper.SetInputConnection(sphere.GetOutputPort())

                actor = vtk.vtkActor()
                actor.SetMapper(mapper)

                # 设置消融区域颜色（半透明黄色）
                property = vtk.vtkProperty()
                property.SetColor(1, 1, 0)  # 黄色
                property.SetOpacity(0.3)    # 半透明
                actor.SetProperty(property)

                # 添加到渲染器
                self.renderer.AddActor(actor)

                # 保存消融区域引用
                probe["ablation_actor"] = actor

            # 渲染
            self.vtk_widget.GetRenderWindow().Render()
            logger.info(f"已模拟 {len(self.probes)} 个探针的消融效果")
        except Exception as e:
            logger.error(f"模拟消融失败: {str(e)}")

    def export_segmentation(self, file_path):
        """导出分割结果为STL或NIfTI格式"""
        if not self.segmentation_actor or not self.segmentation_mask:
            raise Exception("没有可导出的分割结果")

        # 根据文件扩展名选择导出格式
        if file_path.endswith('.stl'):
            # 导出为STL格式
            writer = vtk.vtkSTLWriter()
            # 使用Marching Cubes算法提取表面
            contour = vtk.vtkMarchingCubes()
            contour.SetInputData(self.segmentation_mask)
            contour.SetValue(0, 0.5)
            contour.Update()
            writer.SetInputData(contour.GetOutput())
        elif file_path.endswith('.vtk'):
            # 导出为VTK格式
            writer = vtk.vtkPolyDataWriter()
            contour = vtk.vtkMarchingCubes()
            contour.SetInputData(self.segmentation_mask)
            contour.SetValue(0, 0.5)
            contour.Update()
            writer.SetInputData(contour.GetOutput())
        elif file_path.endswith('.nii') or file_path.endswith('.nii.gz'):
            # 导出为NIfTI格式
            writer = vtk.vtkNIFTIImageWriter()
            writer.SetInputData(self.segmentation_mask)
        else:
            raise Exception(f"不支持的导出格式: {file_path}")

        writer.SetFileName(file_path)
        writer.Write()

    def export_3d_model(self, file_path):
        """导出3D模型"""
        if not self.volume:
            raise Exception("没有可导出的3D模型")

        # 创建体数据的表面提取
        contour = vtk.vtkMarchingCubes()
        contour.SetInputData(self.volume)
        contour.SetValue(0, 500)  # 提取骨骼表面
        contour.Update()

        # 根据文件扩展名选择导出格式
        if file_path.endswith('.stl'):
            writer = vtk.vtkSTLWriter()
        elif file_path.endswith('.vtk'):
            writer = vtk.vtkPolyDataWriter()
        elif file_path.endswith('.ply'):
            writer = vtk.vtkPLYWriter()
        else:
            raise Exception(f"不支持的导出格式: {file_path}")

        writer.SetInputData(contour.GetOutput())
        writer.SetFileName(file_path)
        writer.Write()

    def clear_volume(self):
        """清除当前体数据"""
        if self.volume_actor:
            self.renderer.RemoveVolume(self.volume_actor)
            self.volume_actor = None
            self.volume_property = None

        if self.segmentation_actor:
            self.renderer.RemoveActor(self.segmentation_actor)
            self.segmentation_actor = None
            self.segmentation_mask = None

        # 清除探针
        for probe in self.probes:
            self.renderer.RemoveActor(probe["actor"])
            if "ablation_actor" in probe:
                self.renderer.RemoveActor(probe["ablation_actor"])
        self.probes.clear()

        # 清除切片平面
        for plane in self.slice_planes:
            self.renderer.RemoveActor(plane["actor"])
        self.slice_planes.clear()

        self.volume = None
        self.vtk_widget.GetRenderWindow().Render()

    def on_left_button_press(self, obj, event):
        """左键按下事件处理"""
        if self.enable_probe_movement and self.probes:
            # 记录鼠标位置
            self.last_mouse_pos = self.interactor.GetEventPosition()

            # 检查是否点击了探针
            picker = vtk.vtkPropPicker()
            picker.Pick(self.last_mouse_pos[0], self.last_mouse_pos[1], 0, self.renderer)
            picked_actor = picker.GetActor()

            if picked_actor:
                # 查找被选中的探针
                for probe in self.probes:
                    if probe["actor"] == picked_actor:
                        self.dragging_probe = probe
                        break
        else:
            # 调用默认的交互处理
            self.interactor_style.OnLeftButtonDown()

    def on_mouse_move(self, obj, event):
        """鼠标移动事件处理"""
        if self.enable_probe_movement and self.dragging_probe and self.last_mouse_pos:
            # 获取当前鼠标位置
            current_pos = self.interactor.GetEventPosition()

            # 计算鼠标移动的差异
            dx = current_pos[0] - self.last_mouse_pos[0]
            dy = current_pos[1] - self.last_mouse_pos[1]

            # 更新最后鼠标位置
            self.last_mouse_pos = current_pos

            # 将2D鼠标移动转换为3D世界坐标移动
            # 获取相机
            camera = self.renderer.GetActiveCamera()

            # 简单的移动缩放因子
            scale = 0.5

            # 计算移动向量
            move_x = dx * scale
            move_y = -dy * scale  # Y轴方向相反
            move_z = 0

            # 应用相机方向调整
            if camera.GetPosition()[2] > camera.GetFocalPoint()[2]:
                # 相机在正Z方向
                move_z = -move_y
                move_y = 0
            else:
                # 相机在负Z方向
                move_z = move_y
                move_y = 0

            # 获取探针当前位置
            pos = list(self.dragging_probe["position"])

            # 更新位置
            pos[0] += move_x
            pos[1] += move_y
            pos[2] += move_z

            # 更新探针变换
            transform = self.dragging_probe["transform"]
            angle = self.dragging_probe["angle"]
            length = self.dragging_probe["length"]

            transform.Identity()
            transform.Translate(pos[0], pos[1], pos[2])
            transform.RotateX(angle[0])
            transform.RotateY(angle[1])
            transform.RotateZ(angle[2])
            transform.Translate(0, 0, -length / 2)

            # 更新探针位置记录
            self.dragging_probe["position"] = tuple(pos)

            # 如果有消融区域，也更新其位置
            if "ablation_actor" in self.dragging_probe:
                ablation_actor = self.dragging_probe["ablation_actor"]
                ablation_actor.SetPosition(pos)

            # 渲染
            self.vtk_widget.GetRenderWindow().Render()

            # 发射坐标变化信号
            self.coordinateChanged.emit(pos[0], pos[1], pos[2])
        else:
            # 调用默认的交互处理
            self.interactor_style.OnMouseMove()

            # 获取鼠标位置对应的世界坐标
            if self.volume:
                picker = vtk.vtkWorldPointPicker()
                event_pos = self.interactor.GetEventPosition()
                picker.Pick(event_pos[0], event_pos[1], 0, self.renderer)
                world_pos = picker.GetPickPosition()
                self.coordinateChanged.emit(world_pos[0], world_pos[1], world_pos[2])

    def on_left_button_release(self, obj, event):
        """左键释放事件处理"""
        if self.enable_probe_movement:
            self.dragging_probe = None
            self.last_mouse_pos = None
        else:
            # 调用默认的交互处理
            self.interactor_style.OnLeftButtonUp()

    def on_mouse_wheel(self, obj, event):
        """鼠标滚轮事件处理"""
        # 调用默认的交互处理（缩放）
        self.interactor_style.OnMouseWheel()
