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

from enum import Enum
from PySide6 import QtWidgets
from PySide6.QtCore import QPoint, QSize, Qt, Signal, Slot
from PySide6.QtGui import QFontMetrics, QIcon, QImage, QMouseEvent, QPixmap, QResizeEvent, QWheelEvent
from typing import Callable, List, Optional, Tuple, Union

def default_image(width: int, height: int) -> QImage:
    channels: int = 3
    return QImage(bytes(width * height * channels), width, height, width * channels, QImage.Format.Format_BGR888)

def to_qimage(frame: bytes) -> QImage:
    image = QImage()
    image.loadFromData(frame)
    return image

class QSliderExtended(QtWidgets.QSlider):
    __signal_set_value = Signal(int)

    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)

        self.__value: int = 0

        self.__on_edit: Optional[Callable[[int], None]] = None
        self.__on_end_edit: Optional[Callable[[int], None]] = None

        self.setMaximum(255)

        self.valueChanged.connect(self.__on_value_changed)
        self.sliderReleased.connect(self.__on_released)

        self.__signal_set_value.connect(self.__set_value)

    @Slot(int)
    def __on_value_changed(self, value: int) -> None:
        self.__value = value

        if self.__on_edit is None:
            return

        self.__on_edit(value)

    @Slot()
    def __on_released(self) -> None:
        if self.__on_end_edit is None:
            return

        self.__on_end_edit(self.__value)

    @Slot(int)
    def __set_value(self, value: int) -> None:
        self.__value = value
        self.setValue(value)

    def set_value(self, value: int) -> None:
        self.__signal_set_value.emit(value)

    def set_on_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_edit = callback

    def set_on_end_edit(self, callback: Callable[[int], None]) -> None:
        self.__on_end_edit = callback


class QRow(QtWidgets.QWidget):
    def __init__(self, contents: List[QtWidgets.QWidget]):
        super().__init__()

        self.__layout = QtWidgets.QHBoxLayout()
        margins: Tuple[int, int, int, int] = self.__layout.getContentsMargins()
        self.__layout.setContentsMargins(0, margins[1], 0, margins[3])

        for widget in contents:
            self.__layout.addWidget(widget)
        
        self.setLayout(self.__layout)


class QImageDisplay(QtWidgets.QLabel):
    __signal_set_image = Signal(QImage)
    __signal_set_image_data = Signal(bytes)
    __signal_clear_image = Signal()

    def __init__(self, min_width: int, min_height: int):
        super().__init__()

        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.__image: Optional[QImage] = None
        self.__drag_last_position: QPoint = QPoint()

        # width: int, height: int -> None
        self.on_viewport_changed_listener: Optional[Callable[[int, int], None]] = None

        # delta_x: float, delta_y: float -> None
        self.on_drag_listener: Optional[Callable[[float, float], None]] = None

        # x: float, y: float, delta_z: int -> None
        self.on_zoom_listener: Optional[Callable[[float, float, int], None]] = None

        self.setMinimumSize(min_width, min_height)
        self.__signal_set_image.connect(self.__set_image)
        self.__signal_set_image_data.connect(self.__set_image_data)
        self.__signal_clear_image.connect(self.__clear_image)
        self.__redraw()
    
    @Slot(QResizeEvent)
    def resizeEvent(self, event: QResizeEvent):
        if self.on_viewport_changed_listener is not None:
            size: QSize = event.size()
            self.on_viewport_changed_listener(size.width(), size.height())
        else:
            self.__redraw()
        
        return super().resizeEvent(event)

    @Slot(QWheelEvent)
    def wheelEvent(self, event: QWheelEvent):
        if self.on_zoom_listener is not None:
            delta: int = event.angleDelta().y()
            position: QPoint = event.position().toPoint()

            self.on_zoom_listener(position.x() / self.width(), position.y() / self.height(), delta)

        return super().wheelEvent(event)
    
    @Slot(QMouseEvent)
    def mousePressEvent(self, event: QMouseEvent):
        self.__drag_last_position = event.position().toPoint()
        return super().mousePressEvent(event)
    
    @Slot(QMouseEvent)
    def mouseReleaseEvent(self, event: QMouseEvent):
        return super().mouseReleaseEvent(event)
    
    @Slot(QMouseEvent)
    def mouseMoveEvent(self, event: QMouseEvent):
        new_position: QPoint = event.position().toPoint()
        delta: QPoint = new_position - self.__drag_last_position
        self.__drag_last_position = new_position

        if self.on_drag_listener is not None:
            self.on_drag_listener(delta.x() / self.width(), delta.y() / self.height())

        return super().mouseMoveEvent(event)
    
    @Slot(bytes)
    def __set_image(self, image: Union[bytes | QImage | None]) -> None:
        self.__image = image
        self.__redraw()

    @Slot(bytes)
    def __set_image_data(self, data: bytes) -> None:
        self.__set_image(to_qimage(data))

    @Slot()
    def __clear_image(self) -> None:
        self.__image = None
        self.__redraw()

    def __redraw(self) -> None:
        image: QImage

        if self.__image is None:
            image = default_image(self.width(), self.height())
        else:
            image = self.__image.scaled(self.width(), self.height(), Qt.AspectRatioMode.KeepAspectRatio)
            
        self.setPixmap(QPixmap.fromImageInPlace(image))

    def set_image(self, data: Union[bytes | QImage | None]) -> None:
        if isinstance(data, bytes):
            self.__signal_set_image_data.emit(data)
        elif isinstance(data, QImage):
            self.__signal_set_image.emit(data)
        elif data is None:
            self.__signal_clear_image.emit()
        else:
            raise TypeError(f'Parameter "data" must be of type bytes or QImage')


class QHLine(QtWidgets.QFrame):
    def __init__(self):
        super(QHLine, self).__init__()

        self.setFrameShape(QtWidgets.QFrame.Shape.HLine)
        self.setFrameShadow(QtWidgets.QFrame.Shadow.Sunken)


class QVLine(QtWidgets.QFrame):
    def __init__(self):
        super(QVLine, self).__init__()

        self.setFrameShape(QtWidgets.QFrame.Shape.VLine)
        self.setFrameShadow(QtWidgets.QFrame.Shadow.Sunken)


class StatusType(Enum):
    OK = 0
    Information = 1
    Warning = 2
    Alert = 3


class QStatusRow(QRow):
    __icon_map: dict[StatusType, str] = {
        StatusType.OK: 'SP_MessageBoxInformation',
        StatusType.Information: 'SP_MessageBoxInformation',
        StatusType.Warning: 'SP_MessageBoxWarning',
        StatusType.Alert: 'SP_MessageBoxCritical'
    }

    def __init__(self):
        self.__icon = QtWidgets.QLabel()
        self.__label = QtWidgets.QLabel()
        self.__label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)

        super().__init__([self.__icon, self.__label])

        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Minimum)
        self.set_status(StatusType.Warning, 'Uninitialised!')

    def set_status(self, type: StatusType, message: str):
        pixmap = getattr(QtWidgets.QStyle, self.__icon_map[type])
        icon = self.style().standardIcon(pixmap)
        self.__icon.setPixmap(icon.pixmap(32, QIcon.Mode.Normal, QIcon.State.On))

        metrics = QFontMetrics(self.__label.font())
        elided_text: str = metrics.elidedText(message, Qt.TextElideMode.ElideLeft, self.__label.width())
        self.__label.setText(elided_text)


class QAlert(QtWidgets.QDialog):
    def __init__(self, title: str, message: str):
        super().__init__()

        self.setWindowTitle(title)
        self.setMinimumSize(300, 180)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        critical_pixmap = getattr(QtWidgets.QStyle, 'SP_MessageBoxCritical')
        critical_icon = self.style().standardIcon(critical_pixmap)
        icon_widget = QtWidgets.QLabel()
        icon_widget.setPixmap(critical_icon.pixmap(64, QIcon.Mode.Normal, QIcon.State.On))

        message_label = QtWidgets.QLabel(message)
        message_label.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
        message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message_label.setWordWrap(True)
        
        row = QRow([icon_widget, message_label])
        layout.addWidget(row)
        
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class QConfirmationDialog(QtWidgets.QDialog):
    def __init__(self, title: str, message: str):
        super().__init__()

        self.setWindowTitle(title)
        self.setMinimumSize(300, 180)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        message_label = QtWidgets.QLabel(message)
        message_label.setWordWrap(True)
        layout.addWidget(message_label)

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Yes | QtWidgets.QDialogButtonBox.StandardButton.No)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
