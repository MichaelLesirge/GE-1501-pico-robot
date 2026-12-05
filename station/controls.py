import enum
from collections.abc import Callable

import pygame

TRIGGERS = (4, 5)  # XboxAxis.LEFT_TRIGGER, RIGHT_TRIGGER
TRIGGER_DEADBAND = 0.05


class XboxHat(enum.Enum):
    CENTER = (0, 0)
    UP = (0, 1)
    DOWN = (0, -1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)

    UP_LEFT = (-1, 1)
    UP_RIGHT = (1, 1)
    DOWN_LEFT = (-1, -1)
    DOWN_RIGHT = (1, -1)


class XboxAxis(enum.Enum):
    LEFT_X = 0
    LEFT_Y = 1
    RIGHT_X = 2
    RIGHT_Y = 3
    LEFT_TRIGGER = 4
    RIGHT_TRIGGER = 5


class XboxButton(enum.Enum):
    A = 0
    B = 1
    X = 2
    Y = 3
    LEFT_BUMPER = 4
    RIGHT_BUMPER = 5
    BACK = 6
    START = 7
    LEFT_STICK = 8
    RIGHT_STICK = 9
    GUIDE = 10


type Callback = Callable[[], object]  # any return value is ignored
type EventCallback = Callable[[pygame.event.Event], object]

def _run_all(actions: list[Callback]) -> None:
    for action in actions:
        action()


class DriverControls:
    def __init__(self) -> None:
        self._joystick: pygame.joystick.JoystickType | None = None
        self._joystick_id: int | None = None
        self._key_bindings: dict[int, list[Callback]] = {}
        self._button_bindings: dict[int, list[Callback]] = {}
        self._hat_bindings: dict[tuple[int, int], list[Callback]] = {}
        self._event_bindings: dict[int, list[EventCallback]] = {}
        self._triggers_moved: set[int] = set()  # see trigger()

    def is_joystick_connected(self) -> bool:
        return self._joystick is not None

    def bind(
        self,
        action: Callback,
        key: int | None = None,
        button: XboxButton | None = None,
        hat: XboxHat | None = None,
    ) -> None:
        if key is not None:
            self._key_bindings.setdefault(key, []).append(action)
        if button is not None:
            self._button_bindings.setdefault(button.value, []).append(action)
        if hat is not None:
            self._hat_bindings.setdefault(hat.value, []).append(action)

    def bind_event(self, action: EventCallback, event_type: int) -> None:
        self._event_bindings.setdefault(event_type, []).append(action)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.JOYDEVICEADDED and self._joystick is None:
            self._joystick = pygame.joystick.Joystick(event.device_index)
            self._joystick_id = self._joystick.get_instance_id()
            self._triggers_moved.clear()
        elif event.type == pygame.JOYDEVICEREMOVED and event.instance_id == self._joystick_id:
            self._joystick = None
            self._joystick_id = None
        elif event.type == pygame.JOYBUTTONDOWN and event.instance_id == self._joystick_id:
            _run_all(self._button_bindings.get(event.button, []))
        elif event.type == pygame.JOYAXISMOTION and event.instance_id == self._joystick_id:
            if event.axis in TRIGGERS:
                self._triggers_moved.add(event.axis)
        elif event.type == pygame.JOYHATMOTION and event.instance_id == self._joystick_id:
            _run_all(self._hat_bindings.get(event.value, []))
        elif event.type == pygame.KEYDOWN:
            _run_all(self._key_bindings.get(event.key, []))

    def axis(self, axis: XboxAxis) -> float:
        if self._joystick is not None:
            return self._joystick.get_axis(axis.value)
        return 0.0

    def trigger(self, axis: XboxAxis) -> float:
        """How far a trigger is pulled, 0 (released) to 1 (all the way).

        SDL reports triggers as -1 at rest to +1 pulled, but some drivers read 0
        until the trigger is first touched, so it counts as released until then.
        """
        if self._joystick is None or axis.value not in self._triggers_moved:
            return 0.0
        pulled = max(0.0, min(1.0, (self._joystick.get_axis(axis.value) + 1) / 2))
        return pulled if pulled > TRIGGER_DEADBAND else 0.0

    def is_pressed(self, key: int | None = None, button: XboxButton | None = None, hat: XboxHat | None = None) -> bool:
        if key is not None:
            return pygame.key.get_pressed()[key]
        if self._joystick is not None:
            if button is not None:
                return self._joystick.get_button(button.value) != 0
            if hat is not None:
                return self._joystick.get_hat(0) == hat.value
        return False

