"""The body of main of every node."""
import signal

import rclpy
from rclpy.executors import ExternalShutdownException


def spin(node_class):
    """Run one node until Ctrl+C."""
    spinning = False

    def on_ctrl_c(*_):
        """Raise only until the node spins; a second Ctrl+C always interrupts."""
        signal.signal(signal.SIGINT, signal.default_int_handler)
        # Then rclpy shuts down by itself, and a KeyboardInterrupt at any line, also while
        # rclpy builds a Task, would end in a traceback from rclpy.
        if not spinning:
            raise KeyboardInterrupt

    try:
        # rclpy.init calls this handler after its own.
        signal.signal(signal.SIGINT, on_ctrl_c)
        with rclpy.init():
            try:
                node = node_class()
                spinning = True
                rclpy.spin(node)
            except RuntimeError:
                # Ctrl+C may end the context while rclpy takes a message, which raises this.
                if rclpy.ok():
                    raise
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
