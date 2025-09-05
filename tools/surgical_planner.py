import json
import numpy as np
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, 
                            QTableWidget, QTableWidgetItem, QGroupBox, QFormLayout, 
                            QDoubleSpinBox, QMessageBox, QTabWidget, QTextEdit)
from PyQt5.QtCore import Qt, pyqtSignal
from utils.logger import logger

class SurgicalPlanner(QWidget):
    """手术规划工具，用于规划手术路径和探针放置"""
    
    probeAdded = pyqtSignal(tuple, tuple)  # 位置，角度
    ablationSimulated = pyqtSignal()
    probeMovementToggled = pyqtSignal(bool)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # 初始化变量
        self.probes = []  # 存储探针信息
        self.current_probe_id = 0
        self.volume = None
        
        # 初始化UI
        self.init_ui()

    def init_ui(self):
        """初始化UI布局"""
        main_layout = QVBoxLayout(self)
        
        # 创建标签页
        self.tab_widget = QTabWidget()
        
        # 探针规划标签页
        self.probe_tab = QWidget()
        self.init_probe_tab()
        self.tab_widget.addTab(self.probe_tab, "探针规划")
        
        # 手术计划标签页
        self.plan_tab = QWidget()
        self.init_plan_tab()
        self.tab_widget.addTab(self.plan_tab, "手术计划")
        
        main_layout.addWidget(self.tab_widget)
        
        # 创建按钮布局
        button_layout = QHBoxLayout()
        
        self.add_probe_button = QPushButton("添加探针")
        self.add_probe_button.clicked.connect(self.add_probe)
        button_layout.addWidget(self.add_probe_button)
        
        self.remove_probe_button = QPushButton("移除选中探针")
        self.remove_probe_button.clicked.connect(self.remove_selected_probe)
        button_layout.addWidget(self.remove_probe_button)
        
        self.simulate_button = QPushButton("模拟消融")
        self.simulate_button.clicked.connect(self.simulate_ablation)
        button_layout.addWidget(self.simulate_button)
        
        self.move_probe_button = QPushButton("移动探针")
        self.move_probe_button.setCheckable(True)
        self.move_probe_button.clicked.connect(self.toggle_probe_movement)
        button_layout.addWidget(self.move_probe_button)
        
        self.export_button = QPushButton("导出手术计划")
        self.export_button.clicked.connect(self.export_plan_dialog)
        button_layout.addWidget(self.export_button)
        
        main_layout.addLayout(button_layout)

    def init_probe_tab(self):
        """初始化探针规划标签页"""
        layout = QHBoxLayout(self.probe_tab)
        
        # 左侧：探针参数设置
        param_group = QGroupBox("探针参数")
        param_layout = QFormLayout()
        
        # 位置参数
        self.x_spin = QDoubleSpinBox()
        self.x_spin.setRange(-1000, 1000)
        self.x_spin.setDecimals(2)
        param_layout.addRow("X坐标 (mm):", self.x_spin)
        
        self.y_spin = QDoubleSpinBox()
        self.y_spin.setRange(-1000, 1000)
        self.y_spin.setDecimals(2)
        param_layout.addRow("Y坐标 (mm):", self.y_spin)
        
        self.z_spin = QDoubleSpinBox()
        self.z_spin.setRange(-1000, 1000)
        self.z_spin.setDecimals(2)
        param_layout.addRow("Z坐标 (mm):", self.z_spin)
        
        # 角度参数
        self.angle_x_spin = QDoubleSpinBox()
        self.angle_x_spin.setRange(-180, 180)
        self.angle_x_spin.setDecimals(1)
        param_layout.addRow("X轴旋转 (°):", self.angle_x_spin)
        
        self.angle_y_spin = QDoubleSpinBox()
        self.angle_y_spin.setRange(-180, 180)
        self.angle_y_spin.setDecimals(1)
        param_layout.addRow("Y轴旋转 (°):", self.angle_y_spin)
        
        self.angle_z_spin = QDoubleSpinBox()
        self.angle_z_spin.setRange(-180, 180)
        self.angle_z_spin.setDecimals(1)
        param_layout.addRow("Z轴旋转 (°):", self.angle_z_spin)
        
        # 尺寸参数
        self.length_spin = QDoubleSpinBox()
        self.length_spin.setRange(10, 200)
        self.length_spin.setDecimals(1)
        self.length_spin.setValue(100)
        param_layout.addRow("探针长度 (mm):", self.length_spin)
        
        self.diameter_spin = QDoubleSpinBox()
        self.diameter_spin.setRange(1, 10)
        self.diameter_spin.setDecimals(1)
        self.diameter_spin.setValue(3)
        param_layout.addRow("探针直径 (mm):", self.diameter_spin)
        
        # 消融参数
        self.ablation_radius_spin = QDoubleSpinBox()
        self.ablation_radius_spin.setRange(5, 30)
        self.ablation_radius_spin.setDecimals(1)
        self.ablation_radius_spin.setValue(15)
        param_layout.addRow("消融半径 (mm):", self.ablation_radius_spin)
        
        param_group.setLayout(param_layout)
        layout.addWidget(param_group, 1)
        
        # 右侧：探针列表
        list_group = QGroupBox("探针列表")
        list_layout = QVBoxLayout()
        
        self.probe_table = QTableWidget()
        self.probe_table.setColumnCount(4)
        self.probe_table.setHorizontalHeaderLabels(["ID", "位置 (X,Y,Z)", "角度 (X,Y,Z)", "长度 (mm)"])
        self.probe_table.cellClicked.connect(self.on_probe_selected)
        list_layout.addWidget(self.probe_table)
        
        list_group.setLayout(list_layout)
        layout.addWidget(list_group, 2)

    def init_plan_tab(self):
        """初始化手术计划标签页"""
        layout = QVBoxLayout(self.plan_tab)
        
        # 手术信息
        info_group = QGroupBox("手术信息")
        info_layout = QFormLayout()
        
        self.patient_id_edit = QTextEdit()
        self.patient_id_edit.setMaximumHeight(30)
        info_layout.addRow("患者ID:", self.patient_id_edit)
        
        self.operation_date_edit = QTextEdit()
        self.operation_date_edit.setMaximumHeight(30)
        info_layout.addRow("手术日期:", self.operation_date_edit)
        
        self.surgeon_edit = QTextEdit()
        self.surgeon_edit.setMaximumHeight(30)
        info_layout.addRow("手术医生:", self.surgeon_edit)
        
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)
        
        # 手术描述
        desc_group = QGroupBox("手术描述")
        desc_layout = QVBoxLayout()
        
        self.description_edit = QTextEdit()
        self.description_edit.setPlaceholderText("请输入手术描述、步骤和注意事项...")
        desc_layout.addWidget(self.description_edit)
        
        desc_group.setLayout(desc_layout)
        layout.addWidget(desc_group)
        
        # 手术总结
        summary_group = QGroupBox("手术总结")
        summary_layout = QVBoxLayout()
        
        self.summary_edit = QTextEdit()
        self.summary_edit.setPlaceholderText("手术总结和预期结果...")
        summary_layout.addWidget(self.summary_edit)
        
        summary_group.setLayout(summary_layout)
        layout.addWidget(summary_group)

    def set_volume(self, volume):
        """设置体数据，用于获取中心位置等信息"""
        self.volume = volume
        
        if volume:
            # 获取体数据中心位置并设置为默认值
            center = volume.GetCenter()
            self.x_spin.setValue(center[0])
            self.y_spin.setValue(center[1])
            self.z_spin.setValue(center[2])

    def add_probe(self):
        """添加新探针"""
        # 获取参数
        position = (
            self.x_spin.value(),
            self.y_spin.value(),
            self.z_spin.value()
        )
        
        angle = (
            self.angle_x_spin.value(),
            self.angle_y_spin.value(),
            self.angle_z_spin.value()
        )
        
        length = self.length_spin.value()
        diameter = self.diameter_spin.value()
        ablation_radius = self.ablation_radius_spin.value()
        
        # 分配ID
        self.current_probe_id += 1
        probe_id = self.current_probe_id
        
        # 保存探针信息
        probe = {
            "id": probe_id,
            "position": position,
            "angle": angle,
            "length": length,
            "diameter": diameter,
            "ablation_radius": ablation_radius
        }
        self.probes.append(probe)
        
        # 更新表格
        self.update_probe_table()
        
        # 发射信号
        self.probeAdded.emit(position, angle)
        
        logger.info(f"添加新探针，ID: {probe_id}")

    def remove_selected_probe(self):
        """移除选中的探针"""
        selected_items = self.probe_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "警告", "请先选择要移除的探针")
            return
            
        # 获取选中探针的ID
        row = selected_items[0].row()
        probe_id = int(self.probe_table.item(row, 0).text())
        
        # 从列表中移除
        self.probes = [p for p in self.probes if p["id"] != probe_id]
        
        # 更新表格
        self.update_probe_table()
        
        logger.info(f"移除探针，ID: {probe_id}")

    def on_probe_selected(self, row, column):
        """选中探针时更新参数面板"""
        if not self.probes or row >= len(self.probes):
            return
            
        probe = self.probes[row]
        
        # 更新参数
        self.x_spin.setValue(probe["position"][0])
        self.y_spin.setValue(probe["position"][1])
        self.z_spin.setValue(probe["position"][2])
        
        self.angle_x_spin.setValue(probe["angle"][0])
        self.angle_y_spin.setValue(probe["angle"][1])
        self.angle_z_spin.setValue(probe["angle"][2])
        
        self.length_spin.setValue(probe["length"])
        self.diameter_spin.setValue(probe["diameter"])
        self.ablation_radius_spin.setValue(probe["ablation_radius"])

    def update_probe_table(self):
        """更新探针表格"""
        self.probe_table.setRowCount(len(self.probes))
        
        for row, probe in enumerate(self.probes):
            # ID
            self.probe_table.setItem(row, 0, QTableWidgetItem(str(probe["id"])))
            
            # 位置
            pos_str = f"({probe['position'][0]:.1f}, {probe['position'][1]:.1f}, {probe['position'][2]:.1f})"
            self.probe_table.setItem(row, 1, QTableWidgetItem(pos_str))
            
            # 角度
            angle_str = f"({probe['angle'][0]:.0f}, {probe['angle'][1]:.0f}, {probe['angle'][2]:.0f})"
            self.probe_table.setItem(row, 2, QTableWidgetItem(angle_str))
            
            # 长度
            self.probe_table.setItem(row, 3, QTableWidgetItem(f"{probe['length']:.1f}"))
        
        # 自动调整列宽
        self.probe_table.resizeColumnsToContents()

    def simulate_ablation(self):
        """模拟消融效果"""
        if not self.probes:
            QMessageBox.warning(self, "警告", "请先添加探针")
            return
            
        # 发射信号通知3D视图模拟消融
        self.ablationSimulated.emit()
        
        logger.info(f"模拟消融，探针数量: {len(self.probes)}")

    def toggle_probe_movement(self, checked):
        """启用/禁用探针移动"""
        self.probeMovementToggled.emit(checked)

    def get_plan_data(self):
        """获取手术计划数据"""
        return {
            "patient_id": self.patient_id_edit.toPlainText(),
            "operation_date": self.operation_date_edit.toPlainText(),
            "surgeon": self.surgeon_edit.toPlainText(),
            "description": self.description_edit.toPlainText(),
            "summary": self.summary_edit.toPlainText(),
            "probes": self.probes,
            "ablation_parameters": {
                "default_radius": self.ablation_radius_spin.value()
            }
        }

    def export_plan(self, file_path, plan_data):
        """导出手术计划"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(plan_data, f, ensure_ascii=False, indent=4)
            return True
        except Exception as e:
            logger.error(f"导出手术计划失败: {str(e)}")
            return False

    def export_plan_dialog(self):
        """导出手术计划对话框"""
        if not self.probes:
            QMessageBox.warning(self, "警告", "请先添加探针")
            return
            
        from PyQt5.QtWidgets import QFileDialog
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出手术计划", "",
            "JSON文件 (*.json);;文本文件 (*.txt)"
        )
        
        if file_path:
            plan_data = self.get_plan_data()
            if self.export_plan(file_path, plan_data):
                QMessageBox.information(self, "成功", f"手术计划已导出到:\n{file_path}")
                logger.info(f"手术计划已导出: {file_path}")
            else:
                QMessageBox.error(self, "失败", "导出手术计划失败")
    