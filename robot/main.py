"""
Runs when the Pico boots.
"""

import time

from robot import Robot

LOOP_DELAY_MS = 5


def main() -> None:
    robot = Robot()
    try:
        while True:
            robot.update()
            time.sleep_ms(LOOP_DELAY_MS)
    finally:
        robot.shutdown()  # try to stop the motors on a crash or Ctrl-C


if __name__ == "__main__":
    main()
