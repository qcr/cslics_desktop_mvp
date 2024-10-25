#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-15

import numpy
from logging import Logger
from picamera2 import Picamera2
from picamera2.encoders import JpegEncoder
from picamera2.outputs import Output
from picamera2.request import CompletedRequest
from typing import Callable, List, Optional

def clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    
    if value > 1.0:
        return 1.0
    
    return value

def lerp(t: float, a: float, b: float) -> float:
    return a + t * (b - a)


class ViewportHandler:
    def __init__(self, width: int, height: int):
        self.width: int = width
        self.height: int = height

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

    def to_rect(self, image_width: int, image_height: int) -> List[int]:        
        image_ratio: float = image_height / image_width
        viewport_ratio: float = self.height / self.width

        crop_width_f: float = lerp(self.z, image_width, self.width)
        crop_width: int = round(crop_width_f)
        crop_height: int = round(crop_width_f * image_ratio)

        max_x: int = image_width - crop_width
        max_y: int = image_height - crop_height

        offset_x: int = int(lerp(self.__x, 0.0, max_x))
        offset_y: int = int(lerp(self.__y, 0.0, max_y))
        
        return [offset_x, offset_y, crop_width, crop_height]


class CallbackOutput(Output):
    def __init__(self, on_frame_encoded: Callable[[bytes], None]):
        self.on_frame_encoded: Callable[[bytes], None] = on_frame_encoded

    def outputframe(self, frame: bytes, keyframe=True, timestamp=None) -> None:
        self.on_frame_encoded(frame)


class CameraHandler:
    def __init__(self, on_frame_stream: Callable[[bytes], None], logger: Logger):
        self.__logger: Logger = logger.getChild(CameraHandler.__name__)

        self.__is_on: bool = False

        self.__on_frame_encoded: Callable[[bytes], None] = on_frame_stream

        self.__camera: Picamera2 = Picamera2()
        self.__encoder: JpegEncoder = JpegEncoder()
        self.__encoder.output = CallbackOutput(self.__on_frame_encoded)

        # Fetch the maximum size of the image output
        width, height = self.__camera.camera_properties['PixelArraySize']
        self.__sensor_width: int = width
        self.__sensor_height: int = height

        self.__configuration_still: str = self.__camera.create_still_configuration(main={'size': (width, height)})
        self.__configuration_stream: str = self.__camera.create_video_configuration(main={'size': (width, height)})
        self.__streaming_viewport: Optional[List[int]] = None

        self.__camera.configure(self.__configuration_stream)
        
        self.__camera.encode_stream_name = 'main'
        self.__logger.info('Initialised!')

    def __start_streaming(self) -> None:
        self.__logger.info('Entering streaming mode...')
        self.__camera.configure(self.__configuration_stream)
        
        if self.__streaming_viewport is not None:
            self.__camera.set_controls({'ScalerCrop': self.__streaming_viewport})
        
        self.__camera.start_encoder(self.__encoder)
        self.__camera.start()

    def __stop_streaming(self) -> None:
        self.__logger.info('Stopping streaming...')
        self.__camera.stop_encoder(self.__encoder)
        self.__camera.stop()

    def update_viewport(self, viewport_handler: ViewportHandler) -> None:
        self.__streaming_viewport = viewport_handler.to_rect(self.__sensor_width, self.__sensor_height)
        self.__camera.set_controls({'ScalerCrop': self.__streaming_viewport})

    def capture_image(self) -> numpy.ndarray:
        self.__logger.info('Taking still capture...')

        self.__stop_streaming()
        
        self.__camera.configure(self.__configuration_still)

        self.__camera.start()
        request: CompletedRequest = self.__camera.capture_request(wait=1.0, flush=True)
        self.__camera.stop()

        frame: numpy.ndarray = request.make_array('main')
        request.release()

        self.__start_streaming()
        
        return frame
    
    def start(self) -> None:
        if self.__is_on:
            return
        
        self.__is_on = True
        self.__start_streaming()

    def stop(self) -> None:
        if not self.__is_on:
            return
        
        self.__is_on = False
        self.__stop_streaming()

    def close(self) -> None:
        self.stop()
        
        self.__logger.info('Closing camera and releasing resources...')
        self.__camera.close()
