"""The body of main of every node."""
import signal

import rclpy
from rclpy.executors import ExternalShutdownException


def _first_ctrl_c(*_):
    """Leave the first Ctrl+C to rclpy, which shuts down; a second one interrupts at once."""
    signal.signal(signal.SIGINT, signal.default_int_handler)


def spin(node_class):
    """Run one node until Ctrl+C."""
    # Not Python's own handler: a KeyboardInterrupt at any line, also while rclpy builds a
    # Task, ends in a traceback from rclpy. rclpy.init calls this handler after its own.
    signal.signal(signal.SIGINT, _first_ctrl_c)
    try:
        with rclpy.init():
            try:
                rclpy.spin(node_class())
            except RuntimeError:
                # Ctrl+C may end the context while rclpy takes a message, which raises this.
                if rclpy.ok():
                    raise
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
