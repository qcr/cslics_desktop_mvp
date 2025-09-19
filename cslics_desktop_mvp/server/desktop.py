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
# Date:     2024-10-15

import cv2, logging, math, numpy, signal, time
from argparse import ArgumentParser
from cslics_desktop_mvp import software_version
from cslics_light_rpi.lumen_handler import LumenHandler
from cslics_mqtt import comms
from cslics_utilities import ArducamFocuser
from pathlib import Path
from logging import Logger
from paho.mqtt.client import Client as MQTTClient, MQTTMessage
from paho.mqtt.enums import CallbackAPIVersion
from pathlib import Path
from queue import Queue
from threading import Event, Thread
from typing import Callable, List, Optional, Tuple, Union
from .. import comms_desktop
from .camera_handler import CameraHandler
from .model_handler import ModelHandler
from .viewport_handler import Rect, ViewportHandler

SOFTWARE_NAME: str = 'cslics_desktop_mvp'
SOFTWARE_TAG: str = f'{SOFTWARE_NAME} {software_version}'

i2c_bus: int = 4
camera_auto_calibrate_time: float = 2.0

class Options:
    def __init__(self):
        self.__broker_host: str = 'localhost'
        self.__broker_port: int = 1883

        parser = ArgumentParser(SOFTWARE_TAG, description='Host for the Minimum Viable Product of CSLICS Desktop')
        parser.add_argument('-b', '--broker_host', metavar='host', default=self.__broker_host, help='URI for the MQTT broker host')
        parser.add_argument('-p', '--broker_port', metavar='port', default=self.__broker_port, type=int, help='Port for the MQTT broker host')
        parser.add_argument('-m', '--models-path', required=True, metavar='/path/to/model/directory/', help='Path to directory containing the models used by the system')
        args = parser.parse_args()

        self.__broker_host = args.broker_host
        self.__broker_port = args.broker_port
        self.__models_path = Path(args.models_path)
    
    @property
    def broker_host(self) -> str:
        return self.__broker_host
    
    @property
    def broker_port(self) -> int:
        return self.__broker_port
    
    @property
    def models_path(self) -> Path:
        return self.__models_path
    

class LightDemonstrator:
    def __init__(self, light_handler: LumenHandler, intensity_background: float):
        self.__light_handler: LumenHandler = light_handler
        self.__intensity_background: float = intensity_background
        self.__active_until: float = 0.0

        self.__is_shutdown: bool = False
        self.__shutdown_event = Event()
        self.__thread: Optional[Thread] = None

    def __loop(self) -> None:
        delta: float = self.__active_until - time.time()
        
        while delta > 0.0:
            self.__shutdown_event.wait(delta)
            delta = self.__active_until - time.time()

        if not self.__is_shutdown:
            self.__light_handler.update(self.__intensity_background)
        
        self.__thread = None

    def demonstrate(self, active_time: float, intensity: float) -> None:
        self.__light_handler.update(intensity)

        active_until: float = time.time() + active_time

        if self.__active_until < active_until:
            self.__active_until = active_until

            if self.__thread is None:
                self.__thread = Thread(target=self.__loop, name=f'{LightDemonstrator.__name__}.__loop')
                self.__thread.start()

    def shutdown(self) -> None:
        self.__is_shutdown = True
        self.__shutdown_event.set()


class CslicsDesktopMVP:
    def __init__(self, options: Options, logger: Logger):
        self.__logger: Logger = logger.getChild(CslicsDesktopMVP.__name__)
        self.__options: Options = options

        self.__shutdown_event = Event()
        self.__running: bool = True

        self.__state: comms_desktop.ServiceState = comms_desktop.ServiceState.UNINITIALISED

        self.__light_intensity_background: float = 0.1
        self.__light_intensity_capture: float = 0.2

        self.__stream_size: Tuple[int, int] = (1024, 768)
        self.__viewport_handler = ViewportHandler(self.__stream_size)

        self.__light_handler = LumenHandler()
        self.__light_demonstrator = LightDemonstrator(self.__light_handler, self.__light_intensity_background)
        self.__model_handler = ModelHandler(options.models_path, logger)
        self.__camera_handler = CameraHandler((self.__viewport_handler.size), self.__publish_stream, logger)
        self.__focuser = ArducamFocuser(i2c_bus)

        self.__processing_thread_queue = Queue[Callable[[], None]]()
        self.__processing_thread = Thread(target=self.__processing_thread_loop, name='processing_loop')

        self.__client = MQTTClient(CallbackAPIVersion.VERSION2, SOFTWARE_TAG)

    def __connect_to_mqtt(self) -> bool:
        self.__logger.info(f'Connecting to MQTT broker at {self.__options.broker_host}:{self.__options.broker_port}')

        connected: bool = False
        
        while self.__running and not connected:
            try:
                self.__client.connect(self.__options.broker_host, self.__options.broker_port)
                connected = True
            except:
                time.sleep(1.0)
        
        if connected:
            self.__subscribe()
            self.__client.publish(comms_desktop.topic_server_version, software_version, retain=True)
            self.__client.publish(comms_desktop.topic_model_metadata, None, retain=True)
            self.__client.loop_start()
        
        return connected
    
    def __subscribe(self) -> None:
        self.__subscribe_topic(comms_desktop.topic_client_connected, self.__on_message_client_connected, qos=2)
        self.__subscribe_topic(comms_desktop.topic_trigger, self.__on_message_trigger, qos=2)
        self.__subscribe_topic(comms_desktop.topic_config_light, self.__on_message_configure_light, qos=2)
        self.__subscribe_topic(comms_desktop.topic_config_camera, self.__on_message_configure_camera, qos=2)
        self.__subscribe_topic(comms_desktop.topic_config_model, self.__on_message_configure_model, qos=2)
        self.__subscribe_topic(comms_desktop.topic_viewport_size, self.__on_message_viewport_size, qos=2)
        self.__subscribe_topic(comms_desktop.topic_viewport_drag, self.__on_message_viewport_drag, qos=2)
        self.__subscribe_topic(comms_desktop.topic_viewport_zoom, self.__on_message_viewport_zoom, qos=2)
        self.__subscribe_topic(comms_desktop.topic_model_upload, self.__on_model_upload, qos=2)
        self.__subscribe_topic(comms_desktop.topic_model_delete, self.__on_model_delete, qos=2)

    def __subscribe_topic(self, topic: str, callback: Callable[[MQTTMessage], None], qos: int = 0) -> None:
        self.__client.subscribe(topic, qos=qos)
        self.__client.message_callback_add(topic, lambda client, user_data, message: callback(message))
    
    def __publish_stream(self, frame: Union[bytes, numpy.ndarray]) -> None:
        if isinstance(frame, bytes):
            self.__client.publish(comms_desktop.topic_stream, frame)

            return
        
        viewport_size: Tuple[int, int] = self.__viewport_handler.size

        height, width, _ = frame.shape
        rect: Rect = self.__viewport_handler.to_rect(width, height)
        result: numpy.ndarray = frame[rect.y_min : rect.y_max, rect.x_min : rect.x_max, :]

        if viewport_size != rect.size:
            rescale_size: Tuple[int, int]

            if viewport_size[1] > viewport_size[0]:
                rescale_size = (viewport_size[0], int(viewport_size[0] * (rect.height / rect.width)))
            else:
                rescale_size = (int(viewport_size[1] * (rect.width / rect.height)), viewport_size[1])

            result = cv2.resize(result, rescale_size)

        success, encoded = cv2.imencode('.jpg', result)

        if not success:
            self.__logger.warning('Unable to encode image!')
            return

        self.__client.publish(comms_desktop.topic_stream, encoded.tobytes())

    def __update_state(self, state: comms_desktop.ServiceState):
        if state == self.__state:
            return
        
        self.__state = state
        self.__client.publish(comms_desktop.topic_service_state, state.value, qos=2, retain=True)

    def __on_message_client_connected(self, message: MQTTMessage) -> None:
        try:
            connected: bool = comms.unpack_bool_message(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Invalid message Received', f'Server was unable to decode bool message!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return

        if connected:
            self.__light_handler.start(self.__light_intensity_background)
            self.__camera_handler.start()
        else:
            self.__light_handler.stop()
            self.__camera_handler.stop()

    def __on_message_configure_light(self, message: MQTTMessage) -> None:
        try:
            settings: comms.LightConfiguration = comms.LightConfiguration.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Invalid message Received', f'Server was unable to decode {comms.LightConfiguration.__name__} message!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return

        self.__light_intensity_capture = settings.intensity / 255.0
        self.__light_demonstrator.demonstrate(active_time=10.0, intensity=self.__light_intensity_capture)

    def __on_message_configure_camera(self, message: MQTTMessage) -> None:
        settings: comms.CameraSettings = comms.CameraSettings.from_buffer(message.payload)

        focus: int = int((settings.focus / 255.0) * 1000.0)

        self.__light_demonstrator.demonstrate(active_time=10.0, intensity=self.__light_intensity_capture)
        self.__focuser.set(ArducamFocuser.OPT_FOCUS, focus)

    def __on_message_configure_model(self, message: MQTTMessage) -> None:
        try:
            model_message = comms.ModelMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Invalid message Received', f'Server was unable to decode {comms.ModelMessage.__name__} message!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return
        
        self.__processing_thread_queue.put(lambda message=model_message: self.__load_model(message))

    def __on_message_trigger(self, message: MQTTMessage) -> None:
        if self.__state == comms_desktop.ServiceState.CAPTURING:
            return
        
        self.__update_state(comms_desktop.ServiceState.CAPTURING)
        self.__processing_thread_queue.put(self.__perform_capture)

    def __on_message_viewport_size(self, message: MQTTMessage) -> None:
        try:
            viewport_message: comms_desktop.ViewportSizeMessage = comms_desktop.ViewportSizeMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Invalid message Received', f'Server was unable to decode {comms_desktop.ViewportSizeMessage.__name__} message!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return
        
        self.__viewport_handler.width = viewport_message.width
        self.__viewport_handler.height = viewport_message.height

    def __on_message_viewport_drag(self, message: MQTTMessage) -> None:
        try:
            viewport_message: comms_desktop.ViewportDragMessage = comms_desktop.ViewportDragMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Invalid message Received', f'Server was unable to decode {comms_desktop.ViewportSizeMessage.__name__} message!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return

        sensor_size: Tuple[int, int] = self.__camera_handler.sensor_size
        crop_size: Tuple[float, float] = self.__viewport_handler.crop_size(sensor_size)
        remainder_size: Tuple[int, int] = (
            sensor_size[0] - math.ceil(crop_size[0]),
            sensor_size[1] - math.ceil(crop_size[1])
        )

        delta_viewport: Tuple[float, float] = viewport_message.delta

        delta_pixels: Tuple[float, float] = (
            delta_viewport[0] * crop_size[0],
            delta_viewport[1] * crop_size[1]
        )

        update_multiplier: Tuple[float, float] = (
            (1.0 / remainder_size[0]) if remainder_size[0] > 0.0 else 0.0,
            (1.0 / remainder_size[1]) if remainder_size[1] > 0.0 else 0.0
        )

        delta_update: Tuple[float, float] = (
            delta_pixels[0] * update_multiplier[0],
            delta_pixels[1] * update_multiplier[1]
        )

        self.__viewport_handler.x -= delta_update[0]
        self.__viewport_handler.y -= delta_update[1]

    def __on_message_viewport_zoom(self, message: MQTTMessage) -> None:
        try:
            viewport_message: comms_desktop.ViewportZoomMessage = comms_desktop.ViewportZoomMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Invalid message Received', f'Server was unable to decode {comms_desktop.ViewportZoomMessage.__name__} message!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return

        self.__viewport_handler.z += viewport_message.delta_z

        post_processing_required: bool = not self.__viewport_handler.is_full_frame
        self.__camera_handler.set_stream_with_builtin_encoder(not post_processing_required)

        if post_processing_required:
            self.__camera_handler.set_stream_dimensions(None)
        else:
            self.__camera_handler.set_stream_dimensions(self.__stream_size)

    def __on_model_upload(self, message: MQTTMessage) -> None:
        try:
            model_message: comms_desktop.ModelUploadMessage = comms_desktop.ModelUploadMessage.from_buffer(message.payload)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Invalid message Received', f'Server was unable to decode {comms_desktop.ModelUploadMessage.__name__} message!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return
        
        try:
            self.__model_handler.store_model(model_message)
        except Exception as e:
            error_message = comms_desktop.ErrorMessage('Uploaded Model Invalid', f'Model with name "{model_message.name}" was not a valid YOLO model!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return

        self.__publish_available_models()

    def __on_model_delete(self, message: MQTTMessage) -> None:
        try:
            name: str = message.payload.decode(encoding=comms.string_encoding, errors='strict')
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Invalid message Received', 'Unable to decode model name!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return
        
        try:
            self.__model_handler.delete_model(name)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Delete Model Failed', f'Unable to delete model with name: {name}')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())          

        self.__publish_available_models() 

    def __perform_capture(self) -> None:
        self.__light_handler.update(self.__light_intensity_capture)

        time.sleep(camera_auto_calibrate_time)

        try:
            frame: numpy.ndarray = self.__camera_handler.capture_image()
        except Exception as e:
            error_message = comms_desktop.ErrorMessage('Image Capture Failed', 'Server was unable to capture an image!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            raise e

        self.__light_handler.update(self.__light_intensity_background)

        self.__process_frame(frame)
        
    def __process_frame(self, frame: numpy.ndarray) -> None:
        try:
            boxes: List[comms.Box] = self.__model_handler.process_frame(frame)
        except Exception as e:
            self.__logger.exception(e)
            return
        
        frame_rgb: numpy.ndarray = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        success, encoded = cv2.imencode('.jpg', frame_rgb)

        if not success:
            self.__logger.warning('Unable to encode image!')
            return

        label_count: int = len(self.__model_handler.get_model_labels())

        message = comms.ResultMessage(encoded.tobytes(), 0.0, label_count, boxes)
        self.__client.publish(comms_desktop.topic_result, message.pack(), qos=2)

        self.__update_state(comms_desktop.ServiceState.STREAMING)
        
    def __load_model(self, message: comms.ModelMessage) -> None:
        try:
            model_loaded: bool = self.__model_handler.load_model(message.name)
        except Exception as e:
            self.__logger.exception(e)
            error_message = comms_desktop.ErrorMessage('Model Load Failed', f'Unable to load model with name "{message.name}"!')
            self.__client.publish(comms_desktop.topic_server_errors, error_message.pack())
            return

        self.__model_handler.update_settings(message.confidence_threshold, message.iou)

        if model_loaded:
            message = comms_desktop.ModelMetadataMessage(message.name, self.__model_handler.get_model_labels())
            self.__client.publish(comms_desktop.topic_model_metadata, message.pack(), retain=True)

    def __publish_available_models(self) -> None:
        message = comms_desktop.AvailableModelsMessage(self.__model_handler.get_available_models())
        self.__client.publish(comms_desktop.topic_models_available, message.pack(), retain=True)

    def __processing_thread_loop(self) -> None:
        while self.__running:
            item: Callable[[], None] = self.__processing_thread_queue.get()
            item()

    def run(self) -> None:
        self.__processing_thread.start()

        connected: bool = self.__connect_to_mqtt()

        if not connected:
            raise Exception('Unable to establish a connection to the MQTT broker!')
        
        self.__logger.info('Connection successful!')

        self.__publish_available_models()

        self.__update_state(comms_desktop.ServiceState.STREAMING)
        
        self.__shutdown_event.wait()
    
    def shutdown(self) -> None:
        self.__running = False
        self.__light_demonstrator.shutdown()
        self.__shutdown_event.set()
        self.__client.disconnect()
        self.__processing_thread_queue.put(lambda: self.__logger('Shutting down processing thread...'))


def main() -> None:
    logging.basicConfig()
    logger: Logger = logging.getLogger(SOFTWARE_NAME)
    logger.setLevel(logging.DEBUG)

    logger.info(f'Starting {SOFTWARE_TAG}')

    options: Options = Options()

    host = CslicsDesktopMVP(options, logger)

    signal.signal(signal.SIGINT, lambda signum, handler: host.shutdown())

    host.run()


if __name__ == '__main__':
    main()
