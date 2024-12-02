#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-22

from logging import Logger
from PySide6 import QtWidgets
from PySide6.QtCore import QRegularExpression, QSettings, Qt, Signal, Slot
from PySide6.QtGui import QFontMetrics, QRegularExpressionValidator
from typing import Callable, List, Optional
from .widgets import ComboboxExtended, ImageDisplay, LineEditExtended, SliderExtended, QAlert, QRow
from .widget_results import ResultsWidget
from ..session import Session

class MainWindow(QtWidgets.QMainWindow):
    __signal_image_stream = Signal(bytes)
    __signal_set_output_directory = Signal(str)
    __signal_set_session = Signal(Session)
    __signal_set_capture_ready = Signal(bool)
    __signal_show_alert = Signal(str, str)

    def __init__(self, window_name: str, logger: Logger):
        super().__init__()

        self.__logger: Logger = logger

        self.__close_callbacks: List[Callable[[], None]] = []

        self.__on_output_directory_changed: Optional[Callable[[str], None]] = None
        self.__on_session_code_changed: Optional[Callable[[str], None]] = None
        self.__on_capture_callback: Optional[Callable[[], None]] = None
        self.__on_model_upload_selection: Optional[Callable[[str], None]] = None

        self.setWindowTitle(window_name)

        self.__base_widget = QtWidgets.QWidget()
        self.__layout_base = QtWidgets.QHBoxLayout(self.__base_widget)
        
        self.__stream_display = ImageDisplay(1024, 768)
        self.__layout_base.addWidget(self.__stream_display)

        self.__controls_column_widget = QtWidgets.QFrame()
        self.__controls_column_widget.setFrameStyle(QtWidgets.QFrame.Shape.StyledPanel | QtWidgets.QFrame.Shadow.Plain)
        self.__controls_column_widget.setFixedWidth(400)

        self.__controls_column = QtWidgets.QVBoxLayout(self.__controls_column_widget)

        self.__layout_base.addWidget(self.__controls_column_widget)

        self.__about_button = QtWidgets.QPushButton('About')
        self.__about_button.clicked.connect(self.__on_about)
        self.__controls_column.addWidget(self.__about_button)

        self.__controls_column.addSpacing(10)

        self.__directory_text = QtWidgets.QLabel('Please select a directory!')
        self.__directory_text.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        self.__directory_select_button = QtWidgets.QPushButton('Select')
        self.__directory_select_button.clicked.connect(self.__select_directory)
        self.__directory_selection_row = QRow([self.__directory_text, self.__directory_select_button])
        self.__add_labelled_widget('Output Directory', self.__directory_selection_row)

        self.__light_intensity_slider = SliderExtended()
        self.__add_labelled_widget('Light Intensity', self.__light_intensity_slider)

        self.__camera_focus_slider = SliderExtended()
        self.__add_labelled_widget('Camera Focus', self.__camera_focus_slider)

        self.__model_manage_button = QtWidgets.QPushButton('Upload')
        self.__model_manage_button.clicked.connect(self.__select_model_for_upload)
        self.__model_combobox = ComboboxExtended([])
        model_label = QtWidgets.QLabel('Model')
        model_label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        self.__controls_column.addWidget(QRow([model_label, self.__model_manage_button]))
        self.__controls_column.addWidget(self.__model_combobox)

        self.__controls_column.addStretch()

        session_code_regex = QRegularExpression('^[0-9A-z_-]+$')

        self.__session_code_input = LineEditExtended()
        self.__session_code_input.setEnabled(False)
        self.__session_code_input.setValidator(QRegularExpressionValidator(session_code_regex))

        self.__session_code_apply_button = QtWidgets.QPushButton('Apply')
        self.__session_code_apply_button.setEnabled(False)
        self.__session_code_apply_button.clicked.connect(self.__on_apply_session_code)

        self.__session_code_row = QRow([self.__session_code_input, self.__session_code_apply_button])

        self.__add_labelled_widget('Session Code', self.__session_code_row)

        self.__capture_ready: bool = False
        self.__output_path_set: bool = False
        self.__capture_button = QtWidgets.QPushButton('Capture!')
        self.__capture_button.setEnabled(False)
        self.__capture_button.clicked.connect(self.__on_capture)
        self.__controls_column.addWidget(self.__capture_button)

        self.__signal_image_stream.connect(self.__update_image)
        self.__signal_set_session.connect(self.__set_session)
        self.__signal_set_capture_ready.connect(self.__set_capture_ready)
        self.__signal_set_output_directory.connect(self.__set_output_directory)
        self.__signal_show_alert.connect(self.__show_alert)

        self.setCentralWidget(self.__base_widget)

        self.__results_window = ResultsWidget(window_name)

    def closeEvent(self, event) -> None:        
        for callback in self.__close_callbacks:
            try:
                callback()
            except Exception as e:
                self.__logger.exception(e)

        super().closeEvent(event)

    def __add_labelled_widget(self, label: str, widget: QtWidgets.QWidget) -> None:
        self.__controls_column.addWidget(QtWidgets.QLabel(label))
        self.__controls_column.addWidget(widget)
    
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
    
    @Slot()
    def __on_about(self) -> None:
        window_title: str = f'{self.windowTitle()} - About'

        text: str = '''
Developed for the Australian Institute of Marine Science (AIMS)
by the Queensland University of Technology (QUT)
Robotics and Autonomous Systems Group (RaAS-G)

Developer(s):
Alec Tutin - a.tutin@qut.edu.au
'''

        QtWidgets.QMessageBox.about(self, window_title, text)

    @Slot()
    def __select_directory(self) -> None:
        if self.__on_output_directory_changed is None:
            QAlert('Unable to Select Directory', 'Interface is not yet ready!').exec()
            return

        dialog = QtWidgets.QFileDialog(self, 'Select the output directory')
        dialog.setFileMode(QtWidgets.QFileDialog.FileMode.Directory)
        
        if not dialog.exec():
            return
        
        directory: str = dialog.selectedFiles()[0]
        self.__set_output_directory(directory)
        
        self.__on_output_directory_changed(directory)

    @Slot()
    def __select_model_for_upload(self) -> None:
        if self.__on_model_upload_selection is None:
            QAlert('Unable to Upload Model', 'Interface is not yet ready!').exec()
            return

        dialog = QtWidgets.QFileDialog(self, 'Select a model to upload')
        dialog.setFileMode(QtWidgets.QFileDialog.FileMode.ExistingFile)
        dialog.setNameFilter('*.pt')

        if not dialog.exec():
            return
        
        file: str = dialog.selectedFiles()[0]

        self.__logger.debug(f'Selected file: {file}')
        self.__on_model_upload_selection(file)

    @Slot()
    def __on_apply_session_code(self) -> None:
        if self.__on_session_code_changed is None:
            QAlert('Unable to Apply Session Code', 'Interface is not yet ready!').exec()
            return

        text: str = self.__session_code_input.text()

        if len(text) == 0:
            return

        self.__on_session_code_changed(text)

    @Slot()
    def __on_capture(self) -> None:
        if self.__on_capture_callback is None:
            self.__logger.warning('On capture callback not yet set!')
            QAlert('Unable to Capture', 'Interface is not yet ready!').exec()
            return

        self.__on_capture_callback()

    @Slot(bytes)
    def __update_image(self, frame: bytes) -> None:
        self.__stream_display.set_image(frame)

    @Slot(Session)
    def __set_session(self, session: Session) -> None:
        self.__results_window.set_session(session)
        self.__update_capture_enabled()

    @Slot(bool)
    def __set_capture_ready(self, value: bool) -> None:
        self.__capture_ready = value
        self.__update_capture_enabled()

    @Slot(str)
    def __set_output_directory(self, directory: str) -> None:
        metrics = QFontMetrics(self.__directory_text.font())
        elided_text: str = metrics.elidedText(directory, Qt.TextElideMode.ElideLeft, self.__directory_text.width())
        self.__directory_text.setText(elided_text)
        self.__output_path_set = True
        self.__session_code_input.setEnabled(True)
        self.__session_code_apply_button.setEnabled(True)

    @Slot(str, str)
    def __show_alert(self, title: str, message: str) -> None:
        QAlert(title, message).exec()

    def __update_capture_enabled(self) -> None:
        enabled: bool = self.__output_path_set and self.__capture_ready and self.__results_window.has_session
        self.__capture_button.setEnabled(enabled)

    def set_output_directory(self, directory: str) -> None:
        self.__signal_set_output_directory.emit(directory)

    def update_stream_image(self, frame: bytes) -> None:
        self.__signal_image_stream.emit(frame)

    def set_session(self, session: Session) -> None:
        self.__signal_set_session.emit(session)

    def set_capture_ready(self, value: bool) -> None:
        self.__signal_set_capture_ready.emit(value)

    def set_on_output_directory_changed(self, callback: Callable[[str], None]) -> None:
        self.__on_output_directory_changed = callback

    def set_on_session_code_changed(self, callback: Callable[[str], None]) -> None:
        self.__on_session_code_changed = callback

    def set_on_capture_callback(self, callback: Callable[[], None]) -> None:
        self.__on_capture_callback = callback

    def set_on_model_upload_selection(self, callback: Callable[[str], None]) -> None:
        self.__on_model_upload_selection = callback

    def show_alert(self, title: str, message: str) -> None:
        self.__signal_show_alert.emit(title, message)

    def register_close_callback(self, callback: Callable[[], None]) -> None:
        self.__close_callbacks.append(callback)
