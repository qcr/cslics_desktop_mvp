#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-17

import numpy
from cslics_utilities import CaptureResult
from logging import Logger
from PySide6 import QtGui, QtWidgets
from PySide6.QtCore import Qt
from typing import Callable, List, Optional


class SliderExtended(QtWidgets.QSlider):
    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)

        self.__value: int = 0

        self.__on_edit: Optional[Callable[[int], None]] = None
        self.__on_end_edit: Optional[Callable[[int], None]] = None

        self.setMaximum(255)

        self.valueChanged.connect(self.__on_value_changed)
        self.sliderReleased.connect(self.__on_released)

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
        self.setValue(value)

    def set_on_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_edit = callback

    def set_on_end_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_end_edit = callback


class ComboboxExtended(QtWidgets.QComboBox):
    def __init__(self, items: List[str]):
        super().__init__()

        self.__items: List[str] = []
        self.__on_edit: Optional[Callable[[str], None]] = None

        self.set_items(items)
        self.currentIndexChanged.connect(self.__on_value_changed)

    @property
    def items(self) -> List[str]:
        return self.__items

    def __on_value_changed(self, value: int) -> None:
        if self.__on_edit is None:
            return
        
        self.__on_edit(self.__items[value])

    def set_items(self, items: List[str]) -> None:
        self.clear()
        self.__items = items
        self.addItems(items)

    def set_value(self, value: int) -> None:
        if value >= len(self.__items):
            raise IndexError(f'Index {value} was out of range! Must be < {len(self.__items)}')
        
        self.setCurrentIndex(value)

    def set_value(self, value: str) -> None:
        index: int = self.__items.index(value)
        self.setCurrentIndex(index)

    def set_on_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_edit = callback


class LineEditExtended(QtWidgets.QLineEdit):
    def __init__(self):
        super().__init__()

        self.__on_end_edit: Optional[Callable[[str], None]] = None

        self.editingFinished.connect(self.__on_value_changed)
        
    def __on_value_changed(self) -> None:
        if self.__on_end_edit is None:
            return
        
        self.__on_end_edit(self.text())

    def set_on_end_edit(self, callback: Callable[[str], None]) -> None:
        self.__on_end_edit = callback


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

        self.__light_intensity_slider = SliderExtended()
        self.__add_labelled_widget('Light Intensity', self.__light_intensity_slider)

        self.__camera_focus_slider = SliderExtended()
        self.__add_labelled_widget('Camera Focus', self.__camera_focus_slider)

        self.__model_combobox = ComboboxExtended([])
        self.__add_labelled_widget('Model', self.__model_combobox)
        self.__controls_column.addWidget(self.__model_combobox)

        self.__controls_column.addStretch()

        self.__species_code_input = LineEditExtended()
        self.__add_labelled_widget('Species Code', self.__species_code_input)

        self.__capture_button = QtWidgets.QPushButton('Capture!')
        self.__capture_button.clicked.connect(self.__on_capture)
        self.__controls_column.addWidget(self.__capture_button)

        self.setCentralWidget(self.__base_widget)

        self.__results_window = ResultsWidget()

    def closeEvent(self, event) -> None:
        for callback in self.__close_callbacks:
            try:
                callback()
            except Exception as e:
                self.__logger.exception(e)

        super().closeEvent(event)

    @property
    def light_intensity_slider(self) -> SliderExtended:
        return self.__light_intensity_slider

    @property
    def camera_focus_slider(self) -> SliderExtended:
        return self.__camera_focus_slider
    
    @property
    def model_combobox(self) -> ComboboxExtended:
        return self.__model_combobox
    
    @property
    def species_code_input(self) -> QtWidgets.QLineEdit:
        return self.__species_code_input

    def __add_labelled_widget(self, label: str, widget: QtWidgets.QWidget) -> None:
        self.__controls_column.addWidget(QtWidgets.QLabel(label))
        self.__controls_column.addWidget(widget)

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

    def on_results(self, result: CaptureResult) -> None:
        self.__results_window.add_result(result)
        self.__results_window.show()


class ResultsWidget(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        
        self.__results: List[CaptureResult] = []

        self.setWindowTitle('CSLICS Desktop MVP - Results')

        self.__layout_base = QtWidgets.QHBoxLayout(self)
        
        self.__results_display = QtWidgets.QLabel()
        self.__layout_base.addWidget(self.__results_display)

        self.__right_panel = QtWidgets.QWidget()
        self.__right_panel.setFixedWidth(300)

        self.__layout_base.addWidget(self.__right_panel)

        self.__right_panel_layout = QtWidgets.QVBoxLayout(self.__right_panel)

        # Inputs:
        # - Volume of Fertilisation Tank (Default 80L)
        # - Volume of well in tray (Default 2mL)
        # - Volume of Rearing Tank (Default 500L)
        # - Target density of Rearing Tank (Default 1/mL)
        
        self.__input_fertilisation_tank_volume = QtWidgets.QSpinBox()
        self.__add_labelled_widget('Fertilisation Tank Volume (Litres)', self.__input_fertilisation_tank_volume)
        self.__input_fertilisation_tank_volume.setMinimum(1)
        self.__input_fertilisation_tank_volume.setMaximum(1000)
        self.__input_fertilisation_tank_volume.setSingleStep(10)
        self.__input_fertilisation_tank_volume.setValue(80)
        self.__input_fertilisation_tank_volume.valueChanged.connect(self.__update_result_calculations)

        self.__input_imaging_volume = QtWidgets.QDoubleSpinBox()
        self.__add_labelled_widget('Tray Well Volume (Millilitres)', self.__input_imaging_volume)
        self.__input_imaging_volume.setMinimum(0.1)
        self.__input_imaging_volume.setMaximum(100.0)
        self.__input_imaging_volume.setSingleStep(0.1)
        self.__input_imaging_volume.setValue(2.0)
        self.__input_imaging_volume.valueChanged.connect(self.__update_result_calculations)

        self.__input_rearing_tank_volume = QtWidgets.QSpinBox()
        self.__add_labelled_widget('Rearing Tank Volume (Litres)', self.__input_rearing_tank_volume)
        self.__input_rearing_tank_volume.setMinimum(1)
        self.__input_rearing_tank_volume.setMaximum(10000)
        self.__input_rearing_tank_volume.setSingleStep(50)
        self.__input_rearing_tank_volume.setValue(500)
        self.__input_rearing_tank_volume.valueChanged.connect(self.__update_result_calculations)

        self.__input_target_density = QtWidgets.QDoubleSpinBox()
        self.__add_labelled_widget('Target Density (Corals per mL)', self.__input_target_density)
        self.__input_target_density.setMinimum(0.01)
        self.__input_target_density.setMaximum(10.0)
        self.__input_target_density.setSingleStep(0.1)
        self.__input_target_density.setValue(1.0)
        self.__input_target_density.valueChanged.connect(self.__update_result_calculations)

        self.__right_panel_layout.addStretch()

        # Outputs:
        # - Number of samples taken
        # - Total corals counted -> Sum(corals)
        # - Total fluid imaged -> sample count * volume of well
        # - Corals per mL
        # - Average fertilisation ratio -> Sum(classes which aren't egg or damaged) / Sum(total corals counted)
        # - Volume of fluid required to make Rearing Tank at target density

        self.__label_sample_count = self.__add_labelled_output('No. of Samples')
        self.__label_coral_total = self.__add_labelled_output('Total Corals')
        self.__label_fluid_volume_imaged = self.__add_labelled_output('Fluid Volume Imaged')
        self.__label_corals_per_ml = self.__add_labelled_output('Corals per mL')
        self.__label_fertilisation_ratio = self.__add_labelled_output('Fertilisation Ratio')
        self.__label_required_from_fertilisation_tank = self.__add_labelled_output('Volume from Fert Tank (mL)')
        self.__label_required_empty_water = self.__add_labelled_output('Volume empty water (L)')

        # Button to remove last sample from count

        self.__button_undo_last_sample = QtWidgets.QPushButton('Undo (Last Sample)')
        self.__button_undo_last_sample.clicked.connect(self.__undo_result)
        self.__right_panel_layout.addWidget(self.__button_undo_last_sample)

        # Button clear the existing results
        
        self.__button_clear = QtWidgets.QPushButton('Clear Results')
        self.__button_clear.clicked.connect(self.__clear_results)
        self.__right_panel_layout.addWidget(self.__button_clear)

    @property
    def fertilisation_tank_volume(self) -> int:
        return self.__input_fertilisation_tank_volume.value()
    
    @property
    def imaging_volume(self) -> float:
        return self.__input_imaging_volume.value()
    
    @property
    def rearing_tank_volume(self) -> int:
        return self.__input_rearing_tank_volume.value()
    
    @property
    def target_density(self) -> float:
        return self.__input_target_density.value()

    def closeEvent(self, event) -> None:
        event.ignore()
        self.__clear_results()
        self.hide()

    def __add_labelled_widget(self, label: str, widget: QtWidgets.QWidget) -> None:
        self.__right_panel_layout.addWidget(QtWidgets.QLabel(label))
        self.__right_panel_layout.addWidget(widget)

    def __add_labelled_output(self, label: str) -> QtWidgets.QLabel:
        layout = QtWidgets.QHBoxLayout()
        layout.addWidget(QtWidgets.QLabel(f'{label}:'), 0)

        output = QtWidgets.QLabel()
        output.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(output, 1)

        self.__right_panel_layout.addLayout(layout)

        return output

    def __update_result_image(self) -> None:
        if len(self.__results) == 0:
            return
        
        self.__results_display.setPixmap(AppHandler.to_qpixmap(self.__results[-1].render, 1024))

    def __update_result_calculations(self) -> None:
        sample_count: int = len(self.__results)

        total_counted: int = 0
        total_alive: int = 0

        for result in self.__results:
            total_counted += result.counted
            total_alive += result.alive

        fertilisation_ratio: float = total_alive / total_counted if total_counted > 0 else 0.0

        volume_imaged: float = sample_count * self.imaging_volume
        corals_per_ml: float = total_alive / volume_imaged if volume_imaged > 0.0 else 0.0

        rearing_tank_volume_ml: float = self.rearing_tank_volume * 1000.0

        from_fertilisation_tank: float = (self.target_density * rearing_tank_volume_ml) / corals_per_ml if corals_per_ml > 0.0 else 0.0
        clean_water: float = rearing_tank_volume_ml - from_fertilisation_tank

        self.__label_sample_count.setText(f'{sample_count}')
        self.__label_coral_total.setText(f'{total_counted}')
        self.__label_fluid_volume_imaged.setText(f'{volume_imaged:.2f}')
        self.__label_corals_per_ml.setText(f'{corals_per_ml:.2f}')
        self.__label_fertilisation_ratio.setText(f'{fertilisation_ratio:.2f}')
        self.__label_required_from_fertilisation_tank.setText(f'{from_fertilisation_tank:.2f}')
        self.__label_required_empty_water.setText(f'{clean_water / 1000.0:.2f}')

    def __clear_results(self):
        self.__results.clear()
        self.__update_result_calculations()

    def __undo_result(self) -> None:
        if len(self.__results) == 0:
            return
        
        self.__results.pop()
        self.__update_result_image()
        self.__update_result_calculations()

    def add_result(self, result: CaptureResult) -> None:
        self.__results.append(result)
        self.__update_result_image()
        self.__update_result_calculations()


class AppHandler:
    def __init__(self, logger: Logger):
        self.__app = QtWidgets.QApplication()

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
