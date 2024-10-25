#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-22

from PySide6 import QtWidgets
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from typing import Callable, List, Optional, Tuple

def default_qpixmap(width: int) -> QPixmap:
    height = int(width * 0.75)
    channels: int = 3
    image = QImage(bytes(width * height * channels), width, height, width * channels, QImage.Format.Format_BGR888)
    return QPixmap.fromImage(image)

def to_qpixmap(frame: bytes, desired_width: int) -> QPixmap:
    image = QImage()
    image.loadFromData(frame)
    return QPixmap.fromImage(image.scaledToWidth(desired_width))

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

class QRow(QtWidgets.QWidget):
    def __init__(self, contents: List[QtWidgets.QWidget]):
        super().__init__()

        self.__layout = QtWidgets.QHBoxLayout()
        margins: Tuple[int, int, int, int] = self.__layout.getContentsMargins()
        self.__layout.setContentsMargins(0, margins[1], 0, margins[3])

        for widget in contents:
            self.__layout.addWidget(widget)
        
        self.setLayout(self.__layout)


class ImageDisplayInteractable(QtWidgets.QLabel):
    def __init__(self, width: int, height: int):
        super().__init__()

        self.setFixedSize(width, height)
        sel