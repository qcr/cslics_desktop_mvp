#!/usr/bin/env python3

# Author:   Alec Tutin
# Date:     2024-10-15

import numpy
from logging import Logger
from picamera2 import Picamera2
from picamera2.encoders import JpegEncoder
from picamera2.job import Job
from picamera2.outputs import Output
from threading import Event, Lock, Thread
from typing import Callable, Optional, Tuple, Union


class CallbackOutput(Output):
    def __init__(self, on_frame_encoded: Callable[[bytes], None]):
        self.on_frame_encoded: Callable[[bytes], None] = on_frame_encoded

    def outputframe(self, frame: bytes, keyframe=True, timestamp=None) -> None:
        self.on_frame_encoded(frame)


class RawStreamHandler:
    def __init__(self, camera: Picamera2, on_frame_stream: Callable[[numpy.ndarray], None]):
        self.__camera = camera
        self.__on_frame_stream: Callable[[numpy.ndarray], None] = on_frame_stream
        self.__running: bool = False
        self.__thread: Optional[Thread] = None
        self.__wait_completed_event = Event()

    def __on_capture_ready(self, job: Job) -> None:
        self.__wait_completed_event.set()

    def __loop(self) -> None:
        while self.__running:
            self.__wait_completed_event.clear()
            job: Job = self.__camera.capture_array(wait=False, signal_function=self.__on_capture_ready)
            self.__wait_completed_event.wait()
            
            try:
                result: numpy.ndarray = job.get_result(0.0)
            except Exception as e:
                # We are probably being asked to shut down the thread...
                continue

            self.__on_frame_stream(result)

    def start(self) -> None:
        if self.__running:
            return
        
        self.__running = True
        self.__thread = Thread(target=self.__loop, name=RawStreamHandler.__name__)
        self.__thread.start()

    def stop(self) -> None:
        if not self.__running:
            return
        
        self.__running = False
        self.__wait_completed_event.set()
        self.__thread.join()
        self.__thread = None


class CameraHandler:
    def __init__(self, stream_dimensions: Tuple[int, int], on_frame_stream: Callable[[Union[bytes, numpy.ndarray]], None], logger: Logger):
        self.__logger: Logger = logger.getChild(CameraHandler.__name__)

        self.__is_on: bool = False
        self.__is_streaming: bool = False

        self.__stream_with_builtin_encoder: bool = True

        self.__camera = Picamera2()
        self.__raw_stream_handler = RawStreamHandler(self.__camera, on_frame_stream)
        self.__encoder = JpegEncoder()
        self.__encoder.output = CallbackOutput(on_frame_stream)

        # Fetch the maximum size of the image output
        width, height = self.__camera.camera_properties['PixelArraySize']
        self.__sensor_width: int = width
        self.__sensor_height: int = height

        self.__configuration_stream: dict
        self.__stream_dimensions: Tuple[int, int] = (0, 0)

        self.set_stream_dimensions(stream_dimensions)

        self.__configuration_still: dict = self.__camera.create_still_configuration(main={'size': (width, height)})

        self.__camera.configure(self.__configuration_stream)

        self.__control_lock = Lock()

        self.__logger.info('Initialised!')

    @property
    def sensor_size(self) -> Tuple[int, int]:
        return (self.__sensor_width, self.__sensor_height)

    def __start_streaming(self, start_camera: bool = True) -> None:
        if self.__is_streaming:
            return

        self.__logger.info('Entering streaming mode...')

        self.__is_streaming = True

        if self.__stream_with_builtin_encoder:    
            self.__camera.encode_stream_name = 'main'
            self.__camera.start_encoder(self.__encoder)
        else:
            self.__raw_stream_handler.start()

        if start_camera:
            self.__camera.start(self.__configuration_stream)

    def __stop_streaming(self, stop_camera: bool = True) -> None:
        if not self.__is_streaming:
            return

        self.__logger.info('Stopping streaming...')

        self.__is_streaming = False

        if self.__stream_with_builtin_encoder:
            self.__camera.stop_encoder(self.__encoder)
        else:
            self.__raw_stream_handler.stop()

        if stop_camera:
            self.__camera.stop()        

    def set_stream_with_builtin_encoder(self, value: bool) -> None:
        if self.__stream_with_builtin_encoder == value:
            return

        if not self.__is_on:
            self.__stream_with_builtin_encoder = value

            return
        
        with self.__control_lock:
            self.__stop_streaming()
            self.__stream_with_builtin_encoder = value
            self.__start_streaming()

    def set_stream_dimensions(self, size: Optional[Tuple[int, int]]) -> None:
        if size is None:
            size = (self.__sensor_width, self.__sensor_height)

        if size == self.__stream_dimensions:
            return

        self.__logger.info(f'Updating streaming dimensions to: {size}')

        self.__stream_dimensions = size
        self.__configuration_stream = self.__camera.create_video_configuration(main={'size': size, 'format': 'RGB888'})

        if not self.__is_on:
            return
        
        with self.__control_lock:
            self.__camera.stop()
            self.__camera.start(self.__configuration_stream)

    def capture_image(self) -> numpy.ndarray:
        self.__logger.info('Taking still capture...')
        attempts: int = 0

        with self.__control_lock:
            # Stop the streaming to prevent failed images leaking out to the encoder
            self.__stop_streaming(stop_camera=False)

            # There is a bug in the camera library which can occasionally cause an illegal access during deallocation of memory. Allow a number of attempts.
            while attempts < 9:
                try:
                    # The delay=1 parameter causes the system to skip the first frame it captures after the configuration change.
                    # This is included to prevent issues where some sensors were often producing a terrible image immediately following a configuration change.
                    result: numpy.ndarray = self.__camera.switch_mode_and_capture_array(self.__configuration_still, wait=10.0, delay=1)

                    if attempts != 0:
                        self.__logger.warning(f'Image captured after {attempts + 1} attempts.')

                    # Start the stream again
                    self.__start_streaming(start_camera=False)

                    return result 
                except Exception as e:
                    self.__logger.exception(e)
                    attempts += 1
        
        raise Exception(f'Unable to capture image after {attempts} attempts!')

    def start(self) -> None:
        if self.__is_on:
            return
        
        with self.__control_lock:
            self.__is_on = True
            self.__start_streaming()

    def stop(self) -> None:
        if not self.__is_on:
            return
        
        with self.__control_lock:
            self.__is_on = False
            self.__stop_streaming()

    def close(self) -> None:
        self.stop()
        
        self.__logger.info('Closing camera and releasing resources...')

        with self.__control_lock:
            self.__camera.close()
