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

from cslics_utilities import CaptureResult
from typing import Callable, List, Optional

class Session:
    __max_samples_with_images_in_memory: int = 10

    def __init__(self, code: str):
        self.__code: str = code
        self.__samples: List[CaptureResult] = []
        self.__on_data_updated_callbacks: List[Callable[[], None]] = []

        self.__corals_per_ml_target: float = 1.0
        self.__volume_source: float = 80000.0
        self.__volume_imaging: float = 2.0
        self.__volume_target: float = 500000.0

        self.__total_counted: int = 0
        self.__total_fertilised: int = 0
        self.__fertilisation_ratio: float = 0.0
        self.__total_eggs: int = 0
        self.__egg_ratio: float = 0.0
        self.__total_damaged: int = 0
        self.__damaged_ratio: float = 0.0
        self.__corals_per_ml_measured: float = 0.0
        self.__water_fertilisation_tank: float = 0.0

    @property
    def code(self) -> str:
        return self.__code

    @property
    def sample_count(self) -> int:
        return len(self.__samples)

    @property
    def has_sample(self) -> bool:
        return self.sample_count != 0

    @property
    def latest(self) -> Optional[CaptureResult]:
        return self.__samples[-1] if self.has_sample else None
    
    @property
    def samples(self) -> List[CaptureResult]:
        return self.__samples
    
    @property
    def mods(self) -> List[dict[str, int]]:
        mods: List[dict[str, int]] = []

        for sample in self.__samples:
            mods.append(sample.mods)

        return mods
    
    @property
    def corals_per_ml_target(self) -> float:
        return self.__corals_per_ml_target
    
    @corals_per_ml_target.setter
    def corals_per_ml_target(self, value: float) -> None:
        self.__corals_per_ml_target = value
        self.__on_data_updated()

    @property
    def volume_source(self) -> float:
        return self.__volume_source
    
    @volume_source.setter
    def volume_source(self, value: float) -> None:
        self.__volume_source = value
        self.__on_data_updated()

    @property
    def volume_imaging(self) -> float:
        return self.__volume_imaging
    
    @volume_imaging.setter
    def volume_imaging(self, value: float) -> None:
        self.__volume_imaging = value
        self.__on_data_updated()
        
    @property
    def volume_target(self) -> float:
        return self.__volume_target
    
    @volume_target.setter
    def volume_target(self, value: float) -> None:
        self.__volume_target = value
        self.__on_data_updated()

    @property
    def total_counted(self) -> int:
        return self.__total_counted
    
    @property
    def total_damaged(self) -> int:
        return self.__total_damaged
    
    @property
    def damaged_ratio(self) -> float:
        return self.__damaged_ratio
    
    @property
    def total_eggs(self) -> int:
        return self.__total_eggs
    
    @property
    def egg_ratio(self) -> float:
        return self.__egg_ratio
    
    @property
    def total_fertilised(self) -> int:
        return self.__total_fertilised
    
    @property
    def fertilisation_ratio(self) -> float:
        return self.__fertilisation_ratio
    
    @property
    def volume_imaged(self) -> float:
        return self.sample_count * self.__volume_imaging
    
    @property
    def corals_per_ml_measured(self) -> float:
        return self.__corals_per_ml_measured
    
    @property
    def water_fertilisation_tank(self) -> float:
        return self.__water_fertilisation_tank
    
    @property
    def water_additional(self) -> float:
        return self.__volume_target - self.__water_fertilisation_tank
    
    def __update_result_calculations(self) -> None:
        self.__total_counted = 0
        self.__total_damaged = 0
        self.__total_eggs = 0
        self.__total_fertilised = 0

        for result in self.__samples:
            self.__total_counted += result.counted
            self.__total_damaged += result.damaged
            self.__total_eggs += result.eggs
            self.__total_fertilised += result.fertilised

        self.__damaged_ratio = self.__total_damaged / self.__total_counted if self.__total_counted > 0 else 0.0
        self.__egg_ratio = self.__total_eggs / self.__total_counted if self.__total_counted > 0 else 0.0
        self.__fertilisation_ratio = self.__total_fertilised / self.__total_counted if self.__total_counted > 0 else 0.0
        self.__corals_per_ml_measured = self.__total_counted / self.volume_imaged if self.volume_imaged > 0.0 else 0.0
        self.__water_fertilisation_tank = (self.corals_per_ml_target * self.__volume_target) / self.__corals_per_ml_measured if self.__corals_per_ml_measured > 0.0 else 0.0

    def __on_data_updated(self) -> None:
        self.__update_result_calculations()
        
        for callback in self.__on_data_updated_callbacks:
            callback()

    def register_data_updated_callback(self, callback: Callable[[], None]) -> None:
        self.__on_data_updated_callbacks.append(callback)

    def unregister_data_updated_callback(self, callback: Callable[[], None]) -> None:
        self.__on_data_updated_callbacks.remove(callback)

    def add_sample(self, sample: CaptureResult) -> None:
        self.__samples.append(sample)

        result_count: int = len(self.__samples)
        if result_count > Session.__max_samples_with_images_in_memory:
            self.__samples[-1 - Session.__max_samples_with_images_in_memory].clear_images()

        self.__on_data_updated()

    def pop_sample(self) -> CaptureResult:
        result: CaptureResult = self.__samples.pop()
        self.__on_data_updated()

        return result
    
    def clear_samples(self) -> None:
        self.__samples.clear()
        self.__on_data_updated()

    def on_result_modified(self) -> None:
        self.__on_data_updated()
