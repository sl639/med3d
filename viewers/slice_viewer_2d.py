import vtk
import numpy as np
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider, 
                            QComboBox, QGridLayout, QGroupBox)
from PyQt5.QtCore import Qt, pyqtSignal, pyqtSlot
from vtk.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
from utils.logger import logger

class SliceViewer2D(QWidget):
    """2D切片视图，用于显示医学影像的横断面、矢状面和冠状面"""
    
    sliceChanged = pyqtSignal(int, float)  # 平面索引，位置
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # 初始化变量
        self.volume = None
        self.volume_reader = None
        self.slice_mappers = []
        self.slice_actors = []
        self.slice_text_actors = []
        self.crosshair_actors = []
        self.segmentation_actors = []
        self.current_slice_indices = [0, 0, 0]  # 三个平面当前切片索引
        self.slice_orientations = ["横断面", "矢状面", "冠状面"]
        
        # 初始化UI
        self.init_ui()
        
        # 初始化VTK组件
        self.init_vtk()

    def init_ui(self):
        """初始化UI布局"""
        main_layout = QVBoxLayout(self)
        
        # 创建三个视图的网格布局
        grid_layout = QGridLayout()
        
        # 创建三个切片视图
        self.vtk_widgets = []
        self.renderers = []
        self.interactors = []
        
        for i in range(3):
            # 创建VTK部件
            vtk_widget = QVTKRenderWindowInteractor(self)
            self.vtk_widgets.append(vtk_widget)
            
            # 创建渲染器
            renderer = vtk.vtkRenderer()
            renderer.SetBackground(0.2, 0.2, 0.2)  # 深灰色背景
            vtk_widget.GetRenderWindow().AddRenderer(renderer)
            self.renderers.append(renderer)
            
            # 创建交互器
            interactor = vtk_widget.GetRenderWindow().GetInteractor()
            interactor_style = vtk.vtkInteractorStyleImage()
            interactor.SetInteractorStyle(interactor_style)
            
            # 添加事件观察者
            interactor.AddObserver("MouseMoveEvent", lambda obj, evt, idx=i: self.on_mouse_move(obj, evt, idx))
            interactor.AddObserver("LeftButtonPressEvent", lambda obj, evt, idx=i: self.on_left_button_press(obj, evt, idx))
            
            interactor.Initialize()
            self.interactors.append(interactor)
            
            # 添加到网格布局
            row, col = divmod(i, 2)
            grid_layout.addWidget(vtk_widget, row, col)
            
            # 添加标题
            title_label = QLabel(self.slice_orientations[i])
            title_label.setAlignment(Qt.AlignCenter)
            title_label.setStyleSheet("font-weight: bold; color: white; background-color: #333; padding: 5px;")
            grid_layout.addWidget(title_label, row, col, Qt.AlignTop)
        
        main_layout.addLayout(grid_layout)
        
        # 创建切片控制滑块
        controls_layout = QHBoxLayout()
        
        self.slice_sliders = []
        self.slice_labels = []
        
        for i in range(3):
            group = QGroupBox(self.slice_orientations[i])
            group_layout = QVBoxLayout()
            
            slider = QSlider(Qt.Horizontal)
            slider.setEnabled(False)
            slider.valueChanged.connect(lambda value, idx=i: self.on_slice_changed(idx, value))
            self.slice_sliders.append(slider)
            
            label = QLabel("切片: 0/0")
            self.slice_labels.append(label)
            
            group_layout.addWidget(slider)
            group_layout.addWidget(label)
            group.setLayout(group_layout)
            
            controls_layout.addWidget(group)
        
        main_layout.addLayout(controls_layout)
        
        # 添加窗宽窗位控制
        window_layout = QHBoxLayout()
        
        window_layout.addWidget(QLabel("窗宽:"))
        self.window_width_slider = QSlider(Qt.Horizontal)
        self.window_width_slider.setRange(100, 3000)
        self.window_width_slider.setValue(1500)
        self.window_width_slider.valueChanged.connect(self.update_window_level)
        window_layout.addWidget(self.window_width_slider)
        
        window_layout.addWidget(QLabel("窗位:"))
        self.window_level_slider = QSlider(Qt.Horizontal)
        self.window_level_slider.setRange(-1000, 1000)
        self.window_level_slider.setValue(0)
        self.window_level_slider.valueChanged.connect(self.update_window_level)
        window_layout.addWidget(self.window_level_slider)
        
        main_layout.addLayout(window_layout)

    def init_vtk(self):
        """初始化VTK相关组件"""
        # 为每个视图创建切片映射器和演员
        for i in range(3):
            # 创建切片映射器
            slice_mapper = vtk.vtkImageSliceMapper()
            self.slice_mappers.append(slice_mapper)
            
            # 创建切片演员
            slice_actor = vtk.vtkImageSlice()
            slice_actor.SetMapper(slice_mapper)
            self.slice_actors.append(slice_actor)
            self.renderers[i].AddActor(slice_actor)
            
            # 创建切片信息文本演员
            text_actor = vtk.vtkTextActor()
            text_property = vtk.vtkTextProperty()
            text_property.SetColor(1, 1, 0)  # 黄色
            text_property.SetFontSize(12)
            text_actor.SetTextProperty(text_property)
            text_actor.SetPosition(10, 10)
            self.slice_text_actors.append(text_actor)
            self.renderers[i].AddActor2D(text_actor)
            
            # 创建十字准星
            crosshair = vtk.vtkActor2D()
            self.crosshair_actors.append(crosshair)
            self.renderers[i].AddActor2D(crosshair)
            
            # 创建分割结果演员
            seg_actor = vtk.vtkImageSlice()
            seg_mapper = vtk.vtkImageSliceMapper()
            seg_actor.SetMapper(seg_mapper)
            seg_property = vtk.vtkImageProperty()
            seg_property.SetColorWindow(1)
            seg_property.SetColorLevel(0.5)
            seg_property.SetOpacity(0.5)  # 半透明显示
            seg_actor.SetProperty(seg_property)
            self.segmentation_actors.append(seg_actor)
            self.renderers[i].AddActor(seg_actor)

    def load_volume(self, file_path):
        """加载医学影像数据并显示"""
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
        self.volume_reader = reader
        
        # 获取体数据信息
        extent = self.volume.GetExtent()
        spacing = self.volume.GetSpacing()
        origin = self.volume.GetOrigin()
        
        # 计算每个方向的切片数量
        slice_counts = [
            extent[1] - extent[0] + 1,  # X方向
            extent[3] - extent[2] + 1,  # Y方向
            extent[5] - extent[4] + 1   # Z方向
        ]
        
        # 设置每个视图的切片映射器
        for i in range(3):
            # 设置输入数据
            self.slice_mappers[i].SetInputData(self.volume)
            
            # 设置切片方向
            if i == 0:  # 横断面 (XY平面，Z轴)
                self.slice_mappers[i].SetOrientationToZ()
                self.slice_mappers[i].SetSliceNumber(slice_counts[2] // 2)  # 中间切片
                self.current_slice_indices[i] = slice_counts[2] // 2
                self.slice_sliders[i].setRange(extent[4], extent[5])
                self.slice_sliders[i].setValue(extent[4] + slice_counts[2] // 2)
            elif i == 1:  # 矢状面 (XZ平面，Y轴)
                self.slice_mappers[i].SetOrientationToY()
                self.slice_mappers[i].SetSliceNumber(slice_counts[1] // 2)  # 中间切片
                self.current_slice_indices[i] = slice_counts[1] // 2
                self.slice_sliders[i].setRange(extent[2], extent[3])
                self.slice_sliders[i].setValue(extent[2] + slice_counts[1] // 2)
            else:  # 冠状面 (YZ平面，X轴)
                self.slice_mappers[i].SetOrientationToX()
                self.slice_mappers[i].SetSliceNumber(slice_counts[0] // 2)  # 中间切片
                self.current_slice_indices[i] = slice_counts[0] // 2
                self.slice_sliders[i].setRange(extent[0], extent[1])
                self.slice_sliders[i].setValue(extent[0] + slice_counts[0] // 2)
            
            # 更新切片标签
            self.slice_labels[i].setText(f"切片: {self.current_slice_indices[i]}/{slice_counts[i]-1}")
            
            # 启用滑块
            self.slice_sliders[i].setEnabled(True)
            
            # 重置相机
            self.renderers[i].ResetCamera()
            self.vtk_widgets[i].GetRenderWindow().Render()
        
        # 初始化十字准星
        self.update_crosshairs()
        
        # 更新窗宽窗位
        self.update_window_level()
        
        logger.info(f"2D视图加载完成: {file_path}")

    @pyqtSlot(int, int)
    def on_slice_changed(self, plane_index, value):
        """切片滑块变化时更新显示"""
        if not self.volume:
            return
            
        # 设置切片
        self.slice_mappers[plane_index].SetSliceNumber(value)
        self.current_slice_indices[plane_index] = value
        
        # 更新标签
        extent = self.volume.GetExtent()
        slice_counts = [
            extent[1] - extent[0] + 1,
            extent[3] - extent[2] + 1,
            extent[5] - extent[4] + 1
        ]
        self.slice_labels[plane_index].setText(f"切片: {value}/{slice_counts[plane_index]-1}")
        
        # 更新十字准星
        self.update_crosshairs()
        
        # 渲染
        self.vtk_widgets[plane_index].GetRenderWindow().Render()
        
        # 计算世界坐标位置并发射信号
        origin = self.volume.GetOrigin()
        spacing = self.volume.GetSpacing()
        
        if plane_index == 0:  # 横断面 (Z轴)
            world_pos = origin[2] + value * spacing[2]
        elif plane_index == 1:  # 矢状面 (Y轴)
            world_pos = origin[1] + value * spacing[1]
        else:  # 冠状面 (X轴)
            world_pos = origin[0] + value * spacing[0]
            
        self.sliceChanged.emit(plane_index, world_pos)
        
        # 更新切片信息文本
        self.update_slice_info(plane_index)

    def update_window_level(self):
        """更新窗宽窗位"""
        window_width = self.window_width_slider.value()
        window_level = self.window_level_slider.value()
        
        for actor in self.slice_actors:
            property = actor.GetProperty()
            property.SetColorWindow(window_width)
            property.SetColorLevel(window_level)
        
        # 重新渲染
        for widget in self.vtk_widgets:
            widget.GetRenderWindow().Render()

    def update_crosshairs(self):
        """更新所有视图中的十字准星"""
        if not self.volume:
            return
            
        # 获取体数据信息
        extent = self.volume.GetExtent()
        spacing = self.volume.GetSpacing()
        origin = self.volume.GetOrigin()
        
        # 计算三个平面的当前位置（世界坐标）
        positions = [
            origin[2] + self.current_slice_indices[0] * spacing[2],  # Z轴 (横断面)
            origin[1] + self.current_slice_indices[1] * spacing[1],  # Y轴 (矢状面)
            origin[0] + self.current_slice_indices[2] * spacing[0]   # X轴 (冠状面)
        ]
        
        # 为每个视图更新十字准星
        for i in range(3):
            # 创建十字准星的线条
            crosshair_source = vtk.vtkCrosshairSource()
            
            # 设置十字准星位置和大小
            if i == 0:  # 横断面 (XY平面)
                # 十字准星位置对应其他两个平面的位置
                x = positions[2]  # X位置来自冠状面
                y = positions[1]  # Y位置来自矢状面
                crosshair_source.SetCenter(x, y)
                crosshair_source.SetRadius(10)  # 十字准星大小
            elif i == 1:  # 矢状面 (XZ平面)
                x = positions[2]  # X位置来自冠状面
                z = positions[0]  # Z位置来自横断面
                crosshair_source.SetCenter(x, z)
                crosshair_source.SetRadius(10)
            else:  # 冠状面 (YZ平面)
                y = positions[1]  # Y位置来自矢状面
                z = positions[0]  # Z位置来自横断面
                crosshair_source.SetCenter(y, z)
                crosshair_source.SetRadius(10)
            
            # 创建映射器和设置演员
            mapper = vtk.vtkPolyDataMapper2D()
            mapper.SetInputConnection(crosshair_source.GetOutputPort())
            self.crosshair_actors[i].SetMapper(mapper)
            
            # 设置十字准星颜色和线宽
            property = vtk.vtkProperty2D()
            property.SetColor(1, 0, 0)  # 红色
            property.SetLineWidth(2)
            self.crosshair_actors[i].SetProperty(property)
        
        # 重新渲染
        for widget in self.vtk_widgets:
            widget.GetRenderWindow().Render()

    def set_crosshair_position(self, x, y, z):
        """根据3D坐标设置十字准星位置"""
        if not self.volume:
            return
            
        origin = self.volume.GetOrigin()
        spacing = self.volume.GetSpacing()
        extent = self.volume.GetExtent()
        
        # 将世界坐标转换为体数据索引
        i = int((x - origin[0]) / spacing[0])
        j = int((y - origin[1]) / spacing[1])
        k = int((z - origin[2]) / spacing[2])
        
        # 确保索引在有效范围内
        i = max(extent[0], min(extent[1], i))
        j = max(extent[2], min(extent[3], j))
        k = max(extent[4], min(extent[5], k))
        
        # 更新切片位置
        if self.current_slice_indices[2] != i:
            self.current_slice_indices[2] = i
            self.slice_mappers[2].SetSliceNumber(i)
            self.slice_sliders[2].setValue(i)
            self.slice_labels[2].setText(f"切片: {i}/{extent[1]-extent[0]}")
            
        if self.current_slice_indices[1] != j:
            self.current_slice_indices[1] = j
            self.slice_mappers[1].SetSliceNumber(j)
            self.slice_sliders[1].setValue(j)
            self.slice_labels[1].setText(f"切片: {j}/{extent[3]-extent[2]}")
            
        if self.current_slice_indices[0] != k:
            self.current_slice_indices[0] = k
            self.slice_mappers[0].SetSliceNumber(k)
            self.slice_sliders[0].setValue(k)
            self.slice_labels[0].setText(f"切片: {k}/{extent[5]-extent[4]}")
        
        # 更新十字准星
        self.update_crosshairs()
        
        # 重新渲染
        for widget in self.vtk_widgets:
            widget.GetRenderWindow().Render()

    def update_segmentation(self, segmentation_mask):
        """更新分割结果显示"""
        if not segmentation_mask or not self.volume:
            # 清除分割显示
            for seg_actor in self.segmentation_actors:
                seg_actor.GetMapper().SetInputData(None)
            return
            
        # 确保分割掩码与原始图像有相同的尺寸和方向
        # 这里简化处理，实际应用中可能需要更复杂的配准
        
        for i in range(3):
            seg_mapper = self.segmentation_actors[i].GetMapper()
            seg_mapper.SetInputData(segmentation_mask)
            
            # 设置与图像相同的切片方向和位置
            if i == 0:  # 横断面
                seg_mapper.SetOrientationToZ()
                seg_mapper.SetSliceNumber(self.current_slice_indices[0])
            elif i == 1:  # 矢状面
                seg_mapper.SetOrientationToY()
                seg_mapper.SetSliceNumber(self.current_slice_indices[1])
            else:  # 冠状面
                seg_mapper.SetOrientationToX()
                seg_mapper.SetSliceNumber(self.current_slice_indices[2])
        
        # 重新渲染
        for widget in self.vtk_widgets:
            widget.GetRenderWindow().Render()

    def update_slice_info(self, plane_index):
        """更新切片信息文本"""
        if not self.volume:
            return
            
        # 获取当前切片的信息
        extent = self.volume.GetExtent()
        spacing = self.volume.GetSpacing()
        origin = self.volume.GetOrigin()
        slice_idx = self.current_slice_indices[plane_index]
        
        # 计算世界坐标
        if plane_index == 0:  # 横断面
            z_coord = origin[2] + slice_idx * spacing[2]
            info_text = f"Z: {z_coord:.2f} mm"
        elif plane_index == 1:  # 矢状面
            y_coord = origin[1] + slice_idx * spacing[1]
            info_text = f"Y: {y_coord:.2f} mm"
        else:  # 冠状面
            x_coord = origin[0] + slice_idx * spacing[0]
            info_text = f"X: {x_coord:.2f} mm"
        
        # 更新文本演员
        self.slice_text_actors[plane_index].SetInput(info_text)

    def on_mouse_move(self, obj, event, plane_index):
        """鼠标移动事件处理"""
        # 调用默认的交互处理
        style = obj.GetInteractorStyle()
        style.OnMouseMove()
        
        # 获取鼠标位置
        interactor = obj
        event_pos = interactor.GetEventPosition()
        
        # 将鼠标位置转换为世界坐标
        picker = vtk.vtkWorldPointPicker()
        picker.Pick(event_pos[0], event_pos[1], 0, self.renderers[plane_index])
        world_pos = picker.GetPickPosition()
        
        # 更新所有视图的十字准星
        self.set_crosshair_position(world_pos[0], world_pos[1], world_pos[2])

    def on_left_button_press(self, obj, event, plane_index):
        """左键按下事件处理"""
        # 调用默认的交互处理（平移）
        style = obj.GetInteractorStyle()
        style.OnLeftButtonDown()
    