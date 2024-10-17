#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-15

import numpy
from logging import Logger
from picamera2 import Picamera2
from picamera2.encoders import JpegEncoder
from picamera2.outputs import Output
from picamera2.request import CompletedRequest
from typing import Callable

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

        self.__configuration_still: str = self.__camera.create_still_configuration(main={'size': (width, height)})
        self.__configuration_stream: str = self.__camera.create_video_configuration(main={'size': (1024, 768)})

        self.__camera.configure(self.__configuration_stream)
        
        self.__camera.encode_stream_name = 'main'
        self.__logger.info('Initialised!')

    def __start_streaming(self) -> None:
        self.__logger.info('Entering streaming mode...')
        self.__camera.configure(self.__configuration_stream)
        self.__camera.start_encoder(self.__encoder)
        self.__camera.start()

    def __stop_streaming(self) -> None:
        self.__logger.info('Stopping streaming...')
        self.__camera.stop_encoder(self.__encoder)
        self.__camera.stop()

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
