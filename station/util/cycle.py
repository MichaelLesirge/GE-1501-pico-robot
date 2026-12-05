from collections.abc import Iterable


class Cycle[T]:
    def __init__(self, items: Iterable[T], default_index: int = 0) -> None:
        self._items = list(items)
        if not self._items:
            raise ValueError("a Cycle needs at least one item")
        self._index = default_index

    def current(self) -> T:
        return self._items[self._index]

    def next(self) -> T:
        """Select the next item (wrapping round) and return it."""
        self._index = (self._index + 1) % len(self._items)
        return self.current()
