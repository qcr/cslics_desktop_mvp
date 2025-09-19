#!/usr/bin/env python3

# Public licence for commercial/non-commercial use RRA (internationally)
# 
# Each Project IP Owner grants to, or must obtain for, each other Party and any member of the public a perpetual, irrevocable, worldwide, non-exclusive, royalty-free, non-transferable licence (including a right of sub-license to any person (in the case of GBRF including, but not limited to, the Department)) to Use the Project IP and Project Improvements, in the field of reef restoration and adaptation, for:
# 
#   (a) non-commercial purposes, educational and/or research purposes (including for the performance of Core Commonwealth Functions by the Department); and/or
#   (b) commercial purposes, whether in Australia or elsewhere.
# 
# Each Project IP Owner acknowledges that any licence granted to the Department for Core Commonwealth Functions will not be restricted to use in the field of reef restoration and adaptation.
# 
# Derivative works must be distributed with a copy of this licence which does not further restrict the rights of licensees.
# 
# Amendment providing additional Limitation of Liability for QUT
# 
# QUT does not warrant that:
# 
#   (a) software/code is fit for the Approved Purpose, or that it has any particular qualities or characteristics;
#   (b) the software/code is free from errors, viruses, worms, or similar defects;
#   (c) the use of the software/code by the Licensee will lead to any particular result; or
#   (d) the use of the software/code will not infringe the rights (including Intellectual Property rights) of any person.
# 
# Copyright (C) 2025 Queensland University of Technology
# 

# Author:   Alec Tutin
# Date:     2024-10-22

from logging import Logger
from PySide6 import QtWidgets
from PySide6.QtCore import QRegularExpression, QSettings, Qt, Signal, Slot
from PySide6.QtGui import QFontMetrics, QRegularExpressionValidator
from typing import Callable, List, Optional
from .widgets import StatusType, QAlert, QConfirmationDialog, QImageDisplay, QRow, QSliderExtended, QStatusRow
from .widget_results import ResultsWidget
from ..session import Session

class MainWindow(QtWidgets.QMainWindow):
    __signal_set_output_directory = Signal(str)
    __signal_set_available_models = Signal(list)
    __signal_set_session = Signal(Session)
    __signal_set_capture_ready = Signal(bool)
    __signal_show_alert = Signal(str, str)
    __signal_set_connection_state = Signal(bool)

    def __init__(self, window_name: str, logger: Logger):
        super().__init__()

        self.__logger: Logger = logger

        self.__close_callbacks: List[Callable[[], None]] = []

        self.__on_output_directory_changed: Optional[Callable[[str], None]] = None
        self.__on_session_code_changed: Optional[Callable[[str], None]] = None
        self.__on_capture_callback: Optional[Callable[[], None]] = None
        self.__on_model_upload_selection: Optional[Callable[[str], None]] = None
        self.__on_model_selection: Optional[Callable[[str], None]] = None
        self.__on_model_delete: Optional[Callable[[str], None]] = None

        self.setWindowTitle(window_name)

        base_widget = QtWidgets.QWidget()
        layout_base = QtWidgets.QHBoxLayout(base_widget)
        
        self.__stream_display = QImageDisplay(1024, 768)
        layout_base.addWidget(self.__stream_display)

        controls_column_widget = QtWidgets.QFrame()
        controls_column_widget.setFrameStyle(QtWidgets.QFrame.Shape.StyledPanel | QtWidgets.QFrame.Shadow.Plain)
        controls_column_widget.setFixedWidth(400)

        controls_column = QtWidgets.QVBoxLayout(controls_column_widget)

        layout_base.addWidget(controls_column_widget)

        self.__connection_status = QStatusRow()
        controls_column.addWidget(self.__connection_status)

        about_button = QtWidgets.QPushButton('About')
        about_button.clicked.connect(self.__on_about)
        controls_column.addWidget(about_button)

        controls_column.addSpacing(10)

        self.__directory_text = QtWidgets.QLabel('Please select a directory!')
        self.__directory_text.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        directory_select_button = QtWidgets.QPushButton('Select')
        directory_select_button.clicked.connect(self.__select_directory)
        self.__add_labelled_widget(controls_column, 'Output Directory', QRow([self.__directory_text, directory_select_button]))

        self.__light_intensity_slider = QSliderExtended()
        self.__add_labelled_widget(controls_column, 'Light Intensity', self.__light_intensity_slider)

        self.__camera_focus_slider = QSliderExtended()
        self.__add_labelled_widget(controls_column, 'Camera Focus', self.__camera_focus_slider)

        model_label = QtWidgets.QLabel('Model')
        model_label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        self.__model_upload_button = QtWidgets.QPushButton('Upload')
        self.__model_upload_button.clicked.connect(self.__select_model_for_upload)
        controls_column.addWidget(QRow([model_label, self.__model_upload_button]))

        self.__model_combobox = QtWidgets.QComboBox()
        self.__model_combobox.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        self.__model_combobox.currentTextChanged.connect(self.__on_model_selected)
        self.__model_delete_button = QtWidgets.QPushButton('Delete')
        self.__model_delete_button.clicked.connect(self.__delete_selected_model)
        controls_column.addWidget(QRow([self.__model_combobox, self.__model_delete_button]))

        controls_column.addStretch()

        session_code_regex = QRegularExpression('^[0-9A-z_-]+$')

        self.__session_code_input = QtWidgets.QLineEdit()
        self.__session_code_input.setEnabled(False)
        self.__session_code_input.setValidator(QRegularExpressionValidator(session_code_regex))

        self.__session_code_apply_button = QtWidgets.QPushButton('Apply')
        self.__session_code_apply_button.setEnabled(False)
        self.__session_code_apply_button.clicked.connect(self.__on_apply_session_code)

        self.__add_labelled_widget(controls_column, 'Session Code', QRow([self.__session_code_input, self.__session_code_apply_button]))

        self.__server_connected: bool = False
        self.__capture_ready: bool = False
        self.__output_path_set: bool = False
        self.__capture_button = QtWidgets.QPushButton('Capture!')
        self.__capture_button.clicked.connect(self.__on_capture)
        controls_column.addWidget(self.__capture_button)

        self.__signal_set_session.connect(self.__set_session)
        self.__signal_set_capture_ready.connect(self.__set_capture_ready)
        self.__signal_set_output_directory.connect(self.__set_output_directory)
        self.__signal_set_available_models.connect(self.__set_available_models)
        self.__signal_show_alert.connect(self.__show_alert)
        self.__signal_set_connection_state.connect(self.__set_connection_state)

        self.__set_connection_state(False)

        self.setCentralWidget(base_widget)

        self.__results_window = ResultsWidget(window_name)

    def closeEvent(self, event) -> None:        
        for callback in self.__close_callbacks:
            try:
                callback()
            except Exception as e:
                self.__logger.exception(e)

        super().closeEvent(event)

    def __add_labelled_widget(self, layout: QtWidgets.QLayout, label: str, widget: QtWidgets.QWidget) -> None:
        layout.addWidget(QtWidgets.QLabel(label))
        layout.addWidget(widget)
    
    @property
    def settings(self) -> QSettings:
        return QSettings()
    
    @property
    def stream_display(self) -> QImageDisplay:
        return self.__stream_display
    
    @Slot()
    def __on_about(self) -> None:
        text: str = f'''
{self.windowTitle()}

Developed for the Australian Institute of Marine Science (AIMS)
by the Queensland University of Technology (QUT)
Robotics and Autonomous Systems Group (RaAS-G)

Developer(s):
Alec Tutin - a.tutin@qut.edu.au
'''

        QtWidgets.QMessageBox.about(self, 'About', text)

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

    @Slot(str)
    def __on_model_selected(self, value: str) -> None:
        if self.__on_model_selection is None:
            QAlert('Unable to Select Model', 'Interface is not yet ready!').exec()
            return
        
        self.__model_delete_button.setEnabled(value != '')
        self.__on_model_selection(value)

    @Slot()
    def __delete_selected_model(self) -> None:
        if self.__on_model_delete is None:
            QAlert('Unable to Delete Model', 'Interface is not yet ready!').exec()
            return
        
        if self.__model_combobox.count() == 0:
            return
        
        selected_model: str = self.__model_combobox.currentText()

        if selected_model == '':
            return

        confirmation_dialog = QConfirmationDialog('Confirm Delete Model', f'Are you sure you want to delete:\n{selected_model}')

        if confirmation_dialog.exec():
            self.__on_model_delete(selected_model)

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

    @Slot(list)
    def __set_available_models(self, models: List[str]) -> None:
        selection: str = self.__model_combobox.currentText()
        self.__model_combobox.clear()
        self.__model_combobox.addItems(models)

        if selection in models:
            self.__model_combobox.setCurrentText(selection)
        
        self.__update_model_features_enabled()

    @Slot(str, str)
    def __show_alert(self, title: str, message: str) -> None:
        QAlert(title, message).exec()

    @Slot(bool)
    def __set_connection_state(self, connected: bool) -> None:
        self.__server_connected = connected

        if connected:
            self.__connection_status.set_status(StatusType.OK, 'Connected to Server!')
        else:
            self.__connection_status.set_status(StatusType.Warning, 'Attempting to connect to server...')

        self.__light_intensity_slider.setEnabled(connected)
        self.__camera_focus_slider.setEnabled(connected)

        self.__update_model_features_enabled()
        self.__update_capture_enabled()

    def __update_capture_enabled(self) -> None:
        enabled: bool = self.__server_connected and self.__output_path_set and self.__capture_ready and self.__results_window.has_session
        self.__capture_button.setEnabled(enabled)

    def __update_model_features_enabled(self) -> None:
        self.__model_upload_button.setEnabled(self.__server_connected)
        self.__model_delete_button.setEnabled(self.__server_connected and self.__model_combobox.currentText() != '')
        self.__model_combobox.setEnabled(self.__server_connected and self.__model_combobox.count() > 0)

    def set_output_directory(self, directory: str) -> None:
        self.__signal_set_output_directory.emit(directory)

    def set_available_models(self, models: List[str]) -> None:
        self.__signal_set_available_models.emit(models)

    def set_session(self, session: Session) -> None:
        self.__signal_set_session.emit(session)

    def set_capture_ready(self, value: bool) -> None:
        self.__signal_set_capture_ready.emit(value)

    def set_light_intensity_value(self, value: int) -> None:
        self.__light_intensity_slider.set_value(value)

    def set_light_intensity_callbacks(self, on_edit: Callable[[int], None], on_end_edit: Callable[[int], None]) -> None:
        self.__light_intensity_slider.set_on_edit(on_edit)
        self.__light_intensity_slider.set_on_end_edit(on_end_edit)

    def set_camera_focus_value(self, value: int) -> None:
        self.__camera_focus_slider.set_value(value)

    def set_camera_focus_callbacks(self, on_edit: Callable[[int], None], on_end_edit: Callable[[int], None]) -> None:
        self.__camera_focus_slider.set_on_edit(on_edit)
        self.__camera_focus_slider.set_on_end_edit(on_end_edit)

    def set_on_output_directory_changed(self, callback: Callable[[str], None]) -> None:
        self.__on_output_directory_changed = callback

    def set_on_session_code_changed(self, callback: Callable[[str], None]) -> None:
        self.__on_session_code_changed = callback

    def set_on_capture_callback(self, callback: Callable[[], None]) -> None:
        self.__on_capture_callback = callback

    def set_on_model_upload_selection(self, callback: Callable[[str], None]) -> None:
        self.__on_model_upload_selection = callback

    def set_on_model_selection(self, callback: Callable[[str], None]) -> None:
        self.__on_model_selection = callback

    def set_on_model_delete(self, callback: Callable[[str], None]) -> None:
        self.__on_model_delete = callback

    def show_alert(self, title: str, message: str) -> None:
        self.__signal_show_alert.emit(title, message)

    def set_connected_state(self, connected: bool) -> None:
        self.__signal_set_connection_state.emit(connected)

    def register_close_callback(self, callback: Callable[[], None]) -> None:
        self.__close_callbacks.append(callback)
