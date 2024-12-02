#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-22

from PySide6 import QtWidgets
from PySide6.QtCore import QPoint, QSize, Qt, Slot
from PySide6.QtGui import QIcon, QImage, QMouseEvent, QPixmap, QResizeEvent, QWheelEvent
from typing import Callable, List, Optional, Tuple, Union

def default_image(width: int, height: int) -> QImage:
    channels: int = 3
    return QImage(bytes(width * height * channels), width, height, width * channels, QImage.Format.Format_BGR888)

def to_qimage(frame: bytes) -> QImage:
    image = QImage()
    image.loadFromData(frame)
    return image

class SliderExtended(QtWidgets.QSlider):
    def __init__(self):
        super().__init__(Qt.Orientation.Horizontal)

        self.__value: int = 0

        self.__on_edit: Optional[Callable[[int], None]] = None
        self.__on_end_edit: Optional[Callable[[int], None]] = None

        self.setMaximum(255)

        self.valueChanged.connect(self.__on_value_changed)
        self.sliderReleased.connect(self.__on_released)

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

    @Slot(int)
    def __on_value_changed(self, value: int) -> None:
        if self.__on_edit is None:
            return
        
        self.__on_edit(self.__items[value])

    def set_items(self, items: List[str]) -> None:
        selection: str = self.currentText()
        
        self.clear()
        self.__items = items
        self.addItems(items)

        if selection in items:
            self.set_value(selection)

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
    
    @Slot()
    def __on_value_changed(self) -> None:
        if self.__on_end_edit is None:
            return
        
        self.__on_end_edit(self.text())

    def set_on_end_edit(self, callback: Callable[[str], None]) -> None:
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


class ImageDisplay(QtWidgets.QLabel):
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
        self.redraw()
    
    @Slot(QResizeEvent)
    def resizeEvent(self, event: QResizeEvent):
        if self.on_viewport_changed_listener is not None:
            size: QSize = event.size()
            self.on_viewport_changed_listener(size.width(), size.height())
        else:
            self.redraw()
        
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

    def clear_image(self) -> None:
        self.__image = None
        self.redraw()

    def set_image(self, data: Union[bytes | QImage]) -> None:
        if isinstance(data, bytes):
            self.__image = to_qimage(data)
        elif isinstance(data, QImage):
            self.__image = data
        else:
            raise TypeError(f'Parameter "data" must be of type bytes or QImage')
        
        self.redraw()

    def redraw(self) -> None:
        image: QImage

        if self.__image is None:
            image = default_image(self.width(), self.height())
        else:
            image = self.__image.scaled(self.width(), self.height(), Qt.AspectRatioMode.KeepAspectRatio)
            
        self.setPixmap(QPixmap.fromImageInPlace(image))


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
