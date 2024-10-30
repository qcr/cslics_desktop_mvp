#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-22

from logging import Logger
from PySide6 import QtWidgets
from PySide6.QtCore import QRegularExpression, QSettings
from PySide6.QtGui import QRegularExpressionValidator
from typing import Callable, List, Optional
from .widgets import ComboboxExtended, ImageDisplay, LineEditExtended, SliderExtended, QRow
from .widget_results import ResultsWidget
from ..session import Session


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, window_name: str, logger: Logger):
        super().__init__()

        self.__logger: Logger = logger

        self.__close_callbacks: List[Callable[[], None]] = []

        self.__on_session_code_changed: Optional[Callable[[str], None]] = None
        self.__on_capture_callback: Optional[Callable[[], None]] = None

        self.setWindowTitle(window_name)

        self.__base_widget = QtWidgets.QWidget()
        self.__layout_base = QtWidgets.QHBoxLayout(self.__base_widget)
        
        self.__stream_display = ImageDisplay(1024, 768)
        self.__layout_base.addWidget(self.__stream_display)

        self.__controls_column_widget = QtWidgets.QWidget()
        self.__controls_column_widget.setFixedWidth(400)

        self.__controls_column = QtWidgets.QVBoxLayout(self.__controls_column_widget)

        self.__layout_base.addWidget(self.__controls_column_widget)

        self.__about_button = QtWidgets.QPushButton('About')
        self.__about_button.clicked.connect(self.__on_about)
        self.__controls_column.addWidget(self.__about_button)

        self.__controls_column.addSpacing(10)

        self.__light_intensity_slider = SliderExtended()
        self.__add_labelled_widget('Light Intensity', self.__light_intensity_slider)

        self.__camera_focus_slider = SliderExtended()
        self.__add_labelled_widget('Camera Focus', self.__camera_focus_slider)

        self.__model_combobox = ComboboxExtended([])
        self.__add_labelled_widget('Model', self.__model_combobox)
        self.__controls_column.addWidget(self.__model_combobox)

        self.__controls_column.addStretch()

        session_code_regex = QRegularExpression('^[0-9A-z_-]+$')

        self.__session_code_input = LineEditExtended()
        self.__session_code_input.setValidator(QRegularExpressionValidator(session_code_regex))

        self.__session_code_apply_button = QtWidgets.QPushButton('Apply')
        self.__session_code_apply_button.clicked.connect(self.__on_apply_session_code)

        self.__session_code_row = QRow([self.__session_code_input, self.__session_code_apply_button])

        self.__add_labelled_widget('Session Code', self.__session_code_row)

        self.__capture_ready: bool = False
        self.__capture_button = QtWidgets.QPushButton('Capture!')
        self.__capture_button.setEnabled(False)
        self.__capture_button.clicked.connect(self.__on_capture)
        self.__controls_column.addWidget(self.__capture_button)

        self.setCentralWidget(self.__base_widget)

        self.__results_window = ResultsWidget(window_name)

    def closeEvent(self, event) -> None:        
        for callback in self.__close_callbacks:
            try:
                callback()
            except Exception as e:
                self.__logger.exception(e)

        super().closeEvent(event)
    
    @property
    def settings(self) -> QSettings:
        return QSettings()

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
    def stream_display(self) -> ImageDisplay:
        return self.__stream_display
    
    def __on_about(self) -> None:
        window_title: str = f'{self.windowTitle()} - About'

        text: str = '\
Developed for the Australian Institute of Marine Science (AIMS)\n\
by the Queensland University of Technology (QUT)\n\
Robotics and Autonomous Systems Group (RaAS-G)\n\
\n\
Developer(s):\n\
Alec Tutin - a.tutin@qut.edu.au\
'

        QtWidgets.QMessageBox.about(self, window_title, text)

    def __add_labelled_widget(self, label: str, widget: QtWidgets.QWidget) -> None:
        self.__controls_column.addWidget(QtWidgets.QLabel(label))
        self.__controls_column.addWidget(widget)

    def __on_apply_session_code(self) -> None:
        if self.__on_session_code_changed is None:
            return

        text: str = self.__session_code_input.text()

        if len(text) == 0:
            return

        self.__on_session_code_changed(text)

    def __on_capture(self) -> None:
        if self.__on_capture_callback is None:
            self.__logger.warning('On capture callback not yet set!')
            return

        self.__on_capture_callback()

    def __update_capture_enabled(self) -> None:
        self.__capture_button.setEnabled(self.__capture_ready and self.__results_window.has_session)

    def set_on_session_code_changed(self, callback: Callable[[str], None]) -> None:
        self.__on_session_code_changed = callback

    def set_on_capture_callback(self, callback: Callable[[], None]) -> None:
        self.__on_capture_callback = callback

    def register_close_callback(self, callback: Callable[[], None]) -> None:
        self.__close_callbacks.append(callback)

    def update_stream_image(self, frame: bytes) -> None:
        self.__stream_display.set_image(frame)

    def set_session(self, session: Session) -> None:
        self.__results_window.set_session(session)
        self.__update_capture_enabled()

    def set_capture_ready(self, value: bool) -> None:
        self.__capture_ready = value
        self.__update_capture_enabled()
