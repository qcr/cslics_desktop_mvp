#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-17

import numpy
from logging import Logger
from PySide6 import QtGui, QtWidgets
from PySide6.QtCore import Qt
from typing import Callable, List, Optional

class LabeledSlider(QtWidgets.QWidget):
    def __init__(self, label: str):
        super().__init__()

        self.__value: int = 0

        self.__on_edit: Optional[Callable[[int], None]] = None
        self.__on_end_edit: Optional[Callable[[int], None]] = None

        self.__layout = QtWidgets.QVBoxLayout(self)

        self.__label = QtWidgets.QLabel(label)
        self.__layout.addWidget(self.__label)

        self.__slider = QtWidgets.QSlider(Qt.Orientation.Horizontal)
        self.__layout.addWidget(self.__slider)

        self.__slider.setMaximum(255)

        self.__slider.valueChanged.connect(self.__on_value_changed)
        self.__slider.sliderReleased.connect(self.__on_released)

    def __on_value_changed(self, value: int) -> None:
        self.__value = value

        if self.__on_edit is None:
            return

        self.__on_edit(value)

    def __on_released(self) -> None:
        if self.__on_end_edit is None:
            return

        self.__on_end_edit(self.__value)

    def set_value(self, value: int) -> None:
        self.__value = value
        self.__slider.setValue(value)

    def set_on_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_edit = callback

    def set_on_end_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_end_edit = callback

    def set_layout(self, layout: QtWidgets.QLayout) -> None:
        layout.addWidget(self.__label)
        layout.addWidget(self.__slider)


class LabeledCombobox(QtWidgets.QWidget):
    def __init__(self, label: str, items: List[str]):
        super().__init__()

        self.__items: List[str] = []
        self.__on_edit: Optional[Callable[[str], None]] = None

        self.__layout = QtWidgets.QVBoxLayout(self)

        self.__label = QtWidgets.QLabel(label)
        self.__layout.addWidget(self.__label)

        self.__combobox = QtWidgets.QComboBox()
        self.__layout.addWidget(self.__combobox)

        self.set_items(items)
        self.__combobox.currentIndexChanged.connect(self.__on_value_changed)

    @property
    def items(self) -> List[str]:
        return self.__items

    def __on_value_changed(self, value: int) -> None:
        if self.__on_edit is None:
            return
        
        self.__on_edit(self.__items[value])

    def set_items(self, items: List[str]) -> None:
        self.__combobox.clear()
        self.__items = items
        self.__combobox.addItems(items)

    def set_value(self, value: int) -> None:
        if value >= len(self.__items):
            raise IndexError(f'Index {value} was out of range! Must be < {len(self.__items)}')
        
        self.__combobox.setCurrentIndex(value)

    def set_value(self, value: str) -> None:
        index: int = self.__items.index(value)
        self.__combobox.setCurrentIndex(index)

    def set_on_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_edit = callback


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, logger: Logger):
        super().__init__()

        self.__logger: Logger = logger
        self.__close_callbacks: List[Callable[[], None]] = []

        self.__on_capture_callback: Optional[Callable[[], None]] = None

        self.setWindowTitle('CSLICS Desktop MVP')

        self.__base_widget = QtWidgets.QWidget()
        self.__layout_base = QtWidgets.QHBoxLayout(self.__base_widget)
        
        self.__stream_display = QtWidgets.QLabel()
        self.__layout_base.addWidget(self.__stream_display)

        self.__controls_column_widget = QtWidgets.QWidget()
        self.__controls_column_widget.setFixedWidth(400)

        self.__controls_column = QtWidgets.QVBoxLayout(self.__controls_column_widget)

        self.__layout_base.addWidget(self.__controls_column_widget)

        self.__light_intensity_slider = LabeledSlider('Light Intensity')
        self.__controls_column.addWidget(self.__light_intensity_slider)

        self.__camera_focus_slider = LabeledSlider('Camera Focus')
        self.__controls_column.addWidget(self.__camera_focus_slider)

        self.__model_combobox = LabeledCombobox('Model', [])
        self.__controls_column.addWidget(self.__model_combobox)

        self.__controls_column.addStretch()

        self.__capture_button = QtWidgets.QPushButton('Capture!')
        self.__capture_button.clicked.connect(self.__on_capture)
        self.__controls_column.addWidget(self.__capture_button)

        self.setCentralWidget(self.__base_widget)

        self.__results_window: Optional[ResultsWidget] = None

    def closeEvent(self, event):
        for callback in self.__close_callbacks:
            try:
                callback()
            except Exception as e:
                self.__logger.exception(e)

        super().closeEvent(event)

    @property
    def light_intensity_slider(self) -> LabeledSlider:
        return self.__light_intensity_slider

    @property
    def camera_focus_slider(self) -> LabeledSlider:
        return self.__camera_focus_slider
    
    @property
    def model_combobox(self) -> LabeledCombobox:
        return self.__model_combobox

    def __on_capture(self) -> None:
        if self.__on_capture_callback is None:
            self.__logger.warning('On capture callback not yet set!')
            return

        self.__on_capture_callback()

    def set_on_capture_callback(self, on_capture: Callable[[], None]) -> None:
        self.__on_capture_callback = on_capture

    def register_close_callback(self, on_close: Callable[[], None]) -> None:
        self.__close_callbacks.append(on_close)

    def update_stream_image(self, frame: numpy.ndarray) -> None:
        self.__stream_display.setPixmap(AppHandler.to_qpixmap(frame, 1024))

    def __on_results_window_closed(self) -> None:
        self.__results_window = None

    def on_results(self, rendered_frame: numpy.ndarray) -> None:
        if self.__results_window is None:
            self.__results_window = ResultsWidget(self.__on_results_window_closed)

        self.__results_window.on_results(rendered_frame)
        self.__results_window.show()


class ResultsWidget(QtWidgets.QWidget):
    def __init__(self, on_close: Callable[[], None]):
        super().__init__()
        
        self.__on_close: Callable[[], None] = on_close

        self.setWindowTitle('CSLICS Desktop MVP - Results')

        self.__layout_base = QtWidgets.QHBoxLayout(self)
        
        self.__results_display = QtWidgets.QLabel()
        self.__layout_base.addWidget(self.__results_display)

    def closeEvent(self, event):
        self.__on_close()
        super().closeEvent(event)

    def on_results(self, frame: numpy.ndarray) -> None:
        self.__results_display.setPixmap(AppHandler.to_qpixmap(frame, 1024))
        self.repaint()


class AppHandler:
    def __init__(self, logger: Logger):
        self.__app = QtWidgets.QApplication([])
        self.__app.setStyle('adwaita')

        self.__main_window = MainWindow(logger)
        self.__main_window.register_close_callback(self.close)
        self.__main_window.show()

    @property
    def main_window(self) -> MainWindow:
        return self.__main_window

    def start(self) -> None:
        self.__app.exec()

    def close(self) -> None:
        self.__app.closeAllWindows()

    @staticmethod
    def to_qpixmap(frame: numpy.ndarray, desired_width: int) -> QtGui.QPixmap:
        height, width, channels = frame.shape
        image = QtGui.QImage(frame.data, width, height, width * channels, QtGui.QImage.Format.Format_BGR888)
        return QtGui.QPixmap.fromImage(image.scaledToWidth(desired_width))
