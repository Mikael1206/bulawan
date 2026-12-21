"""Mouse pointer control via pynput (works on X11 without root)."""

from __future__ import annotations

from pynput.mouse import Button, Controller

_mouse = Controller()


def position() -> tuple[int, int]:
    return _mouse.position


def move_to(x: int, y: int) -> None:
    _mouse.position = (int(x), int(y))


def click() -> None:
    _mouse.click(Button.left, 1)


def press() -> None:
    _mouse.press(Button.left)


def release() -> None:
    _mouse.release(Button.left)


def scroll(dy: int) -> None:
    _mouse.scroll(0, dy)
