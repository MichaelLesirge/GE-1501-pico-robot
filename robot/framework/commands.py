"""
A tiny WPILib-style command framework.
"""


class Command:
    def __init__(self, name: str, *requirements: object) -> None:
        self.name = name
        self.requirements = requirements

    def requires(self, resource: object) -> bool:
        return resource in self.requirements

    def setup(self) -> None:
        """Called once when the command starts."""

    def execute(self) -> None:
        """Called every loop while the command runs."""

    def is_finished(self) -> bool:
        return False

    def teardown(self) -> None:
        """Called once when the command ends, whether it finished or was interrupted."""


class Sequence(Command):
    def __init__(self, name: str, *commands: Command) -> None:
        requirements = []
        for command in commands:
            for resource in command.requirements:
                if resource not in requirements:
                    requirements.append(resource)
        super().__init__(name, *requirements)
        self.commands = commands
        self._index = 0

    def setup(self) -> None:
        self._index = 0
        self._start_current()

    def execute(self) -> None:
        if self.is_finished():
            return
        current = self.commands[self._index]
        current.execute()
        if current.is_finished():
            current.teardown()
            self._index += 1
            self._start_current()

    def is_finished(self) -> bool:
        return self._index >= len(self.commands)

    def teardown(self) -> None:
        if not self.is_finished():  # interrupted
            self.commands[self._index].teardown()

    def _start_current(self) -> None:
        if not self.is_finished():
            self.commands[self._index].setup()


class CommandScheduler:
    def __init__(self) -> None:
        self._running: list[Command] = []  # in the order they started
        self._defaults: dict[object, Command] = {}  # resource -> its default command

    def set_default(self, resource: object, command: Command) -> None:
        """Run `command` whenever nothing else is using `resource`."""
        if not command.requires(resource):
            raise ValueError("a default command must require its resource")
        self._defaults[resource] = command

    def schedule(self, command: Command) -> None:
        """Start a command, interrupting anything using the same hardware."""
        if self.is_scheduled(command):
            return
        for other in self._running.copy():
            if any(other.requires(resource) for resource in command.requirements):
                self._end(other)
        command.setup()
        self._running.append(command)

    def cancel(self, command: Command) -> None:
        if self.is_scheduled(command):
            self._end(command)

    def cancel_all(self) -> None:
        for command in reversed(self._running.copy()):
            self._end(command)

    def toggle(self, command: Command) -> None:
        if self.is_scheduled(command):
            self.cancel(command)
        else:
            self.schedule(command)

    def is_scheduled(self, command: Command) -> bool:
        return command in self._running

    def requiring(self, resource: object) -> Command | None:
        for command in self._running:
            if command.requires(resource):
                return command
        return None

    def run(self) -> None:
        for default in self._defaults.values():
            if not self.is_scheduled(default) and self._all_free(default.requirements):
                self.schedule(default)

        for command in self._running.copy():
            if not self.is_scheduled(command):
                continue  # an earlier command ended it during this loop
            command.execute()
            if command.is_finished():
                self._end(command)

    def _all_free(self, resources: tuple) -> bool:
        return all(self.requiring(resource) is None for resource in resources)

    def _end(self, command: Command) -> None:
        self._running.remove(command)
        command.teardown()
