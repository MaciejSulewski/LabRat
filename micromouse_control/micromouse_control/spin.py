"""The body of main of every node."""
import rclpy
from rclpy.executors import ExternalShutdownException


def spin(node_class):
    """Run one node until Ctrl+C."""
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
