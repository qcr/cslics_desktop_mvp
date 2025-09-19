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
# Date:     2024-10-25

import math
from typing import Tuple

def clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    
    if value > 1.0:
        return 1.0
    
    return value

def lerp(t: float, a: float, b: float) -> float:
    return a + t * (b - a)


class Rect:
    def __init__(self, x_min: int, y_min: int, width: int, height: int):
        self.x_min: int = x_min
        self.y_min: int = y_min
        self.width: int = width
        self.height: int = height

    @property
    def x_max(self) -> int:
        return self.x_min + self.width
    
    @property
    def y_max(self) -> int:
        return self.y_min + self.height
    
    @property
    def size(self) -> Tuple[int, int]:
        return (self.width, self.height)


class ViewportHandler:
    def __init__(self, size: Tuple[int, int]):
        self.width: int = size[0]
        self.height: int = size[1]

        self.__x: float = 0.5
        self.__y: float = 0.5
        self.__z: float = 0.0

    @property
    def x(self) -> float:
        return self.__x
    
    @x.setter
    def x(self, value: float) -> None:
        self.__x = clamp01(value)

    @property
    def y(self) -> float:
        return self.__y
    
    @y.setter
    def y(self, value: float) -> None:
        self.__y = clamp01(value)

    @property
    def z(self) -> float:
        return self.__z
    
    @z.setter
    def z(self, value: float) -> None:
        self.__z = clamp01(value)

    @property
    def size(self) -> Tuple[int, int]:
        return (self.width, self.height)
    
    @property
    def is_full_frame(self) -> bool:
        return self.__z == 0.0

    def to_rect(self, image_width: int, image_height: int) -> Rect:        
        image_ratio: float = image_height / image_width
        #viewport_ratio: float = self.height / self.width

        crop_width_f: float = lerp(self.z, image_width, self.width)
        crop_width: int = math.ceil(crop_width_f)
        crop_height: int = math.ceil(crop_width_f * image_ratio)

        max_x: int = image_width - crop_width
        max_y: int = image_height - crop_height

        offset_x: int = int(lerp(self.__x, 0.0, max_x))
        offset_y: int = int(lerp(self.__y, 0.0, max_y))
        
        return Rect(offset_x, offset_y, crop_width, crop_height)
    
    def crop_size(self, image_size: Tuple[int, int]) -> Tuple[float, float]:
        return (
            lerp(self.z, image_size[0], self.width),
            lerp(self.z, image_size[1], self.height)
        )
    
    def scale_pan(self, pan_view_space_normalised: Tuple[int, int], image_size: Tuple[int, int]) -> Tuple[float, float]:
        view_size: Tuple[float, float] = (
            lerp(self.z, image_size[0], self.width),
            lerp(self.z, image_size[1], self.height)
        )

        pan_image_space_normalised: Tuple[float, float] = (
            (pan_view_space_normalised[0] * view_size[0]) / image_size[0],
            (pan_view_space_normalised[1] * view_size[1]) / image_size[0]
        )

        return pan_image_space_normalised
