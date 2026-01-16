"""
Shadow Generator - PyQt6 GUI
Interactive interface for realistic shadow generation.
"""

import sys
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QSlider, QFileDialog, QGroupBox, QGridLayout
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap, QImage
import cv2
import numpy as np
from shadow_generator import ShadowGenerator


class ShadowGeneratorGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Realistic Shadow Generator")
        self.setGeometry(100, 100, 1200, 800)
        
        self.generator = None
        self.foreground_path = None
        self.background_path = None
        self.depth_map_path = None
        
        self.init_ui()
    
    def init_ui(self):
        # Main widget and layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QHBoxLayout(main_widget)
        
        # Left panel - Controls
        left_panel = self.create_control_panel()
        layout.addWidget(left_panel, 1)
        
        # Right panel - Preview
        right_panel = self.create_preview_panel()
        layout.addWidget(right_panel, 2)
    
    def create_control_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        
        # File selection group
        file_group = QGroupBox("Input Files")
        file_layout = QVBoxLayout()
        
        self.fg_btn = QPushButton("Select Foreground")
        self.fg_btn.clicked.connect(self.select_foreground)
        file_layout.addWidget(self.fg_btn)
        
        self.bg_btn = QPushButton("Select Background")
        self.bg_btn.clicked.connect(self.select_background)
        file_layout.addWidget(self.bg_btn)
        
        self.depth_btn = QPushButton("Select Depth Map (Optional)")
        self.depth_btn.clicked.connect(self.select_depth_map)
        file_layout.addWidget(self.depth_btn)
        
        file_group.setLayout(file_layout)
        layout.addWidget(file_group)
        
        # Light controls group
        light_group = QGroupBox("Light Controls")
        light_layout = QGridLayout()
        
        # Light angle
        light_layout.addWidget(QLabel("Light Angle (0-360°):"), 0, 0)
        self.angle_slider = QSlider(Qt.Orientation.Horizontal)
        self.angle_slider.setMinimum(0)
        self.angle_slider.setMaximum(360)
        self.angle_slider.setValue(135)
        self.angle_slider.valueChanged.connect(self.update_preview)
        light_layout.addWidget(self.angle_slider, 0, 1)
        self.angle_label = QLabel("135°")
        light_layout.addWidget(self.angle_label, 0, 2)
        
        # Light elevation
        light_layout.addWidget(QLabel("Light Elevation (0-90°):"), 1, 0)
        self.elevation_slider = QSlider(Qt.Orientation.Horizontal)
        self.elevation_slider.setMinimum(0)
        self.elevation_slider.setMaximum(90)
        self.elevation_slider.setValue(45)
        self.elevation_slider.valueChanged.connect(self.update_preview)
        light_layout.addWidget(self.elevation_slider, 1, 1)
        self.elevation_label = QLabel("45°")
        light_layout.addWidget(self.elevation_label, 1, 2)
        
        # Shadow intensity
        light_layout.addWidget(QLabel("Shadow Intensity:"), 2, 0)
        self.intensity_slider = QSlider(Qt.Orientation.Horizontal)
        self.intensity_slider.setMinimum(0)
        self.intensity_slider.setMaximum(100)
        self.intensity_slider.setValue(70)
        self.intensity_slider.valueChanged.connect(self.update_preview)
        light_layout.addWidget(self.intensity_slider, 2, 1)
        self.intensity_label = QLabel("0.70")
        light_layout.addWidget(self.intensity_label, 2, 2)
        
        light_group.setLayout(light_layout)
        layout.addWidget(light_group)
        
        # Action buttons
        action_layout = QVBoxLayout()
        
        self.generate_btn = QPushButton("Generate Shadow")
        self.generate_btn.clicked.connect(self.update_preview)
        self.generate_btn.setEnabled(False)
        action_layout.addWidget(self.generate_btn)
        
        self.save_btn = QPushButton("Save Outputs")
        self.save_btn.clicked.connect(self.save_outputs)
        self.save_btn.setEnabled(False)
        action_layout.addWidget(self.save_btn)
        
        layout.addLayout(action_layout)
        layout.addStretch()
        
        return panel
    
    def create_preview_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        
        # Preview label
        self.preview_label = QLabel("Load images to begin")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setStyleSheet("border: 2px dashed #ccc; min-height: 400px;")
        layout.addWidget(self.preview_label)
        
        # Status label
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)
        
        return panel
    
    def select_foreground(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Foreground Image", "",
            "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            self.foreground_path = path
            self.fg_btn.setText(f"✓ {Path(path).name}")
            self.check_ready()
    
    def select_background(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Background Image", "",
            "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            self.background_path = path
            self.bg_btn.setText(f"✓ {Path(path).name}")
            self.check_ready()
    
    def select_depth_map(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Depth Map", "",
            "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            self.depth_map_path = path
            self.depth_btn.setText(f"✓ {Path(path).name}")
    
    def check_ready(self):
        if self.foreground_path and self.background_path:
            try:
                self.generator = ShadowGenerator(
                    self.foreground_path,
                    self.background_path,
                    self.depth_map_path
                )
                self.generate_btn.setEnabled(True)
                self.save_btn.setEnabled(True)
                self.update_preview()
            except Exception as e:
                self.status_label.setText(f"Error: {str(e)}")
    
    def update_preview(self):
        if not self.generator:
            return
        
        try:
            # Update labels
            self.angle_label.setText(f"{self.angle_slider.value()}°")
            self.elevation_label.setText(f"{self.elevation_slider.value()}°")
            self.intensity_label.setText(f"{self.intensity_slider.value() / 100:.2f}")
            
            # Generate shadow
            self.status_label.setText("Generating...")
            QApplication.processEvents()
            
            composite, _, _ = self.generator.generate_shadow(
                light_angle=self.angle_slider.value(),
                light_elevation=self.elevation_slider.value(),
                shadow_intensity=self.intensity_slider.value() / 100
            )
            
            # Convert to QPixmap and display
            height, width, channel = composite.shape
            bytes_per_line = 3 * width
            q_img = QImage(
                composite.data, width, height,
                bytes_per_line, QImage.Format.Format_RGB888
            ).rgbSwapped()
            
            pixmap = QPixmap.fromImage(q_img)
            # Scale to fit preview
            scaled_pixmap = pixmap.scaled(
                800, 600,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.preview_label.setPixmap(scaled_pixmap)
            
            self.status_label.setText("✓ Preview updated")
            
        except Exception as e:
            self.status_label.setText(f"Error: {str(e)}")
    
    def save_outputs(self):
        if not self.generator:
            return
        
        try:
            # Select output directory
            output_dir = QFileDialog.getExistingDirectory(
                self, "Select Output Directory"
            )
            if not output_dir:
                return
            
            self.status_label.setText("Saving...")
            QApplication.processEvents()
            
            output_path = Path(output_dir)
            
            # Generate with current settings
            composite, shadow_only, mask_debug = self.generator.generate_shadow(
                light_angle=self.angle_slider.value(),
                light_elevation=self.elevation_slider.value(),
                shadow_intensity=self.intensity_slider.value() / 100
            )
            
            # Save files
            cv2.imwrite(str(output_path / 'composite.png'), composite)
            cv2.imwrite(str(output_path / 'shadow_only.png'), shadow_only)
            cv2.imwrite(str(output_path / 'mask_debug.png'), mask_debug)
            
            self.status_label.setText(f"✓ Saved to {output_dir}")
            
        except Exception as e:
            self.status_label.setText(f"Error: {str(e)}")


def main():
    app = QApplication(sys.argv)
    window = ShadowGeneratorGUI()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
