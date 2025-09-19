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

from PySide6 import QtWidgets
from PySide6.QtCore import Qt, Signal, Slot
from typing import Callable, List, Optional
from .widgets import QConfirmationDialog, QHLine, QImageDisplay
from ..session import CaptureResult, Session

class ResultInspectorRow(QtWidgets.QWidget):
    def __init__(self, name: str, value: int, value_changed_callback: Callable[[str, int], None]):
        super().__init__()

        self.__name: str = name
        self.__value_changed_callback: Callable[[int], None] = value_changed_callback

        self.__layout = QtWidgets.QHBoxLayout(self)
        self.__layout.setContentsMargins(0, 0, 0, 0)

        self.__label = QtWidgets.QLabel(name)
        self.__layout.addWidget(self.__label)

        self.__input = QtWidgets.QSpinBox()
        self.__input.setMinimum(0)
        self.__input.setMaximum(1000)
        self.__input.setValue(value)
        self.__input.valueChanged.connect(self.__on_value_changed)
        self.__layout.addWidget(self.__input)

    @property
    def name(self) -> str:
        return self.__name

    @Slot(int)
    def __on_value_changed(self, value: int) -> None:
        self.__value_changed_callback(self.__name, value)


class ResultInspector(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()

        self.__layout = QtWidgets.QVBoxLayout(self)
        self.__layout.setContentsMargins(0, 0, 0, 0)

        self.__message = QtWidgets.QLabel('Capture an image to begin!')
        self.__layout.addWidget(self.__message)
        
        self.__loaded_sample: Optional[CaptureResult] = None
        self.__children: List[ResultInspectorRow] = []
    
    def retarget_result(self, session: Session):
        sample: Optional[CaptureResult] = session.latest

        if self.__loaded_sample is sample:
            return
        
        self.__loaded_sample = sample
        
        for child in self.__children:
            self.__layout.removeWidget(child)
            child.deleteLater()

        self.__children.clear()

        has_sample: bool = sample is not None

        self.__message.setHidden(has_sample)

        if not has_sample:
            return

        for label in sample.labels:
            def apply_mod(label: str, value: int) -> None:
                sample.apply_mod(label, value)
                session.on_result_modified()

            value: int = sample.results[label] if label not in sample.mods else sample.mods[label]

            row = ResultInspectorRow(label, value, apply_mod)
            self.__children.append(row)
            self.__layout.addWidget(row)


class ResultsWidget(QtWidgets.QWidget):
    __session_updated = Signal()

    def __init__(self, window_name: str):
        super().__init__()

        self.__session: Optional[Session] = None

        self.setWindowTitle(f'{window_name} - Results')

        self.__layout_base = QtWidgets.QHBoxLayout(self)
        
        self.__results_display = QImageDisplay(1024, 768)
        self.__layout_base.addWidget(self.__results_display)

        self.__panel_scroll = QtWidgets.QScrollArea()
        self.__panel_widget = QtWidgets.QWidget()
        self.__panel = QtWidgets.QVBoxLayout(self.__panel_widget)

        self.__panel_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.__panel_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.__panel_scroll.setWidgetResizable(True)
        self.__panel_scroll.setFixedWidth(300)
        self.__panel_scroll.setWidget(self.__panel_widget)

        self.__layout_base.addWidget(self.__panel_scroll)

        # Inputs:
        # - Volume of Fertilisation Tank (Default 80L)
        # - Volume of well in tray (Default 2mL)
        # - Volume of Rearing Tank (Default 500L)
        # - Target density of Rearing Tank (Default 1/mL)
        
        self.__input_fertilisation_tank_volume = QtWidgets.QDoubleSpinBox()
        self.__add_labelled_widget('Fertilisation Tank Volume (Litres)', self.__input_fertilisation_tank_volume)
        self.__input_fertilisation_tank_volume.setMinimum(0.01)
        self.__input_fertilisation_tank_volume.setMaximum(1000.0)
        self.__input_fertilisation_tank_volume.setSingleStep(10.0)
        self.__input_fertilisation_tank_volume.setValue(80.0)
        self.__input_fertilisation_tank_volume.valueChanged.connect(self.__on_fertilisation_tank_volume_changed)

        self.__input_imaging_volume = QtWidgets.QDoubleSpinBox()
        self.__add_labelled_widget('Tray Well Volume (Millilitres)', self.__input_imaging_volume)
        self.__input_imaging_volume.setMinimum(0.1)
        self.__input_imaging_volume.setMaximum(100.0)
        self.__input_imaging_volume.setSingleStep(0.1)
        self.__input_imaging_volume.setValue(2.0)
        self.__input_imaging_volume.valueChanged.connect(self.__on_tray_well_volume_changed)

        self.__input_rearing_tank_volume = QtWidgets.QSpinBox()
        self.__add_labelled_widget('Rearing Tank Volume (Litres)', self.__input_rearing_tank_volume)
        self.__input_rearing_tank_volume.setMinimum(1)
        self.__input_rearing_tank_volume.setMaximum(10000)
        self.__input_rearing_tank_volume.setSingleStep(50)
        self.__input_rearing_tank_volume.setValue(500)
        self.__input_rearing_tank_volume.valueChanged.connect(self.__on_rearing_tank_volume_changed)

        self.__input_target_density = QtWidgets.QDoubleSpinBox()
        self.__add_labelled_widget('Target Density (Corals per mL)', self.__input_target_density)
        self.__input_target_density.setMinimum(0.01)
        self.__input_target_density.setMaximum(10.0)
        self.__input_target_density.setSingleStep(0.1)
        self.__input_target_density.setValue(1.0)
        self.__input_target_density.valueChanged.connect(self.__on_target_density_changed)

        self.__panel.addStretch()
        self.__panel.addWidget(QHLine())

        self.__result_inspector = ResultInspector()
        self.__panel.addWidget(self.__result_inspector)

        self.__panel.addWidget(QHLine())

        # Outputs:
        # - Number of samples taken
        # - Total corals counted -> Sum(corals)
        # - Total fluid imaged -> sample count * volume of well
        # - Corals per mL
        # - Average fertilisation ratio -> Sum(classes which aren't egg or damaged) / Sum(total corals counted)
        # - Volume of fluid required to make Rearing Tank at target density

        self.__label_session = self.__add_labelled_output('Session')
        self.__label_sample_count = self.__add_labelled_output('No. of Samples')
        self.__label_coral_total = self.__add_labelled_output('Total Corals')
        self.__label_fertilisation_count = self.__add_labelled_output('Fertilised Count')
        self.__label_fertilisation_ratio = self.__add_labelled_output('Fertilisation Ratio (%)')
        self.__label_damaged_count = self.__add_labelled_output('Damaged Count')
        self.__label_damaged_ratio = self.__add_labelled_output('Damaged Ratio (%)')
        self.__label_fluid_volume_imaged = self.__add_labelled_output('Fluid Volume Imaged (mL)')
        self.__label_corals_per_ml = self.__add_labelled_output('Imaged Corals per mL')
        self.__label_corals_in_fert_tank = self.__add_labelled_output('Corals in Fert Tank')
        self.__label_required_from_fertilisation_tank = self.__add_labelled_output('Volume from Fert Tank (L)')
        self.__label_required_additional_water = self.__add_labelled_output('Additional Water (L)')

        # Button to remove last sample from count

        self.__button_undo_last_sample = QtWidgets.QPushButton('Undo (Last Sample)')
        self.__button_undo_last_sample.clicked.connect(self.__undo_result)
        self.__panel.addWidget(self.__button_undo_last_sample)

        # Button clear the existing results
        
        self.__button_clear = QtWidgets.QPushButton('Clear Results')
        self.__button_clear.clicked.connect(self.__clear_results)
        self.__panel.addWidget(self.__button_clear)

        self.__session_updated.connect(self.__update_display)

    @property
    def has_session(self) -> bool:
        return self.__session is not None

    def closeEvent(self, event) -> None:
        event.ignore()
        self.hide()

    def __add_labelled_widget(self, label: str, widget: QtWidgets.QWidget) -> None:
        self.__panel.addWidget(QtWidgets.QLabel(label))
        self.__panel.addWidget(widget)

    def __add_labelled_output(self, label: str) -> QtWidgets.QLabel:
        layout = QtWidgets.QHBoxLayout()
        layout.addWidget(QtWidgets.QLabel(f'{label}:'), 0)

        output = QtWidgets.QLabel()
        output.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(output, 1)

        self.__panel.addLayout(layout)

        return output
    
    @Slot(float)
    def __on_fertilisation_tank_volume_changed(self, value: float) -> None:
        self.__session.volume_source = value * 1000.0

    @Slot(float)
    def __on_tray_well_volume_changed(self, value: float) -> None:
        self.__session.volume_imaging = value

    @Slot(float)
    def __on_rearing_tank_volume_changed(self, value: float) -> None:
        self.__session.volume_target = value * 1000.0

    @Slot(float)
    def __on_target_density_changed(self, value: float) -> None:
        self.__session.corals_per_ml_target = value

    @Slot()
    def __update_display(self) -> None:
        self.__button_undo_last_sample.setEnabled(self.__session.has_sample)
        self.__button_clear.setEnabled(self.__session.has_sample)
        
        self.__result_inspector.retarget_result(self.__session)

        self.__label_session.setText(self.__session.code)

        self.__label_sample_count.setText(f'{self.__session.sample_count:,}')
        self.__label_coral_total.setText(f'{self.__session.total_counted:,}')
        self.__label_fertilisation_count.setText(f'{self.__session.total_fertilised:,}')
        self.__label_fertilisation_ratio.setText(f'{self.__session.fertilisation_ratio * 100.0:,.2f}')
        self.__label_damaged_count.setText(f'{self.__session.total_damaged:,}')
        self.__label_damaged_ratio.setText(f'{self.__session.damaged_ratio * 100.0:,.2f}')
        self.__label_fluid_volume_imaged.setText(f'{self.__session.volume_imaged:,.2f}')
        self.__label_corals_per_ml.setText(f'{self.__session.corals_per_ml_measured:,.2f}')
        self.__label_corals_in_fert_tank.setText(f'{self.__session.corals_per_ml_measured * self.__session.volume_source:,.0f}')

        if self.__session.water_fertilisation_tank <= self.__session.volume_target:
            self.__label_required_from_fertilisation_tank.setText(f'{self.__session.water_fertilisation_tank / 1000.0:,.3f}')
            self.__label_required_additional_water.setText(f'{self.__session.water_additional / 1000.0:,.3f}')
        else:
            self.__label_required_from_fertilisation_tank.setText('')
            self.__label_required_additional_water.setText('Density too low!')

        if self.__session.has_sample and self.__session.latest.image_rendered is not None:
            self.__results_display.set_image(self.__session.latest.image_rendered)
        else:
            self.__results_display.set_image(None)

        self.show()

    def __clear_results(self):
        confirmation_dialog = QConfirmationDialog('Confirm Clear Results', 'Are you sure you want to clear all results for this session?')

        if confirmation_dialog.exec():
            self.__session.clear_samples()

    def __undo_result(self) -> None:
        confirmation_dialog = QConfirmationDialog('Confirm Undo Capture', 'Are you sure you want to undo the latest capture?')

        if confirmation_dialog.exec():
            self.__session.pop_sample()

    def set_session(self, session: Session) -> None:
        if self.has_session:
            self.__session.unregister_data_updated_callback(self.__session_updated.emit)

        session.corals_per_ml_target = self.__input_target_density.value()
        session.volume_source = self.__input_fertilisation_tank_volume.value() * 1000.0
        session.volume_imaging = self.__input_imaging_volume.value()
        session.volume_target = self.__input_rearing_tank_volume.value() * 1000.0
        session.register_data_updated_callback(self.__session_updated.emit)

        self.__session = session
        self.__session_updated.emit()
