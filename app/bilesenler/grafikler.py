"""Yakınlaştırma ve sürükleme destekli QGraphicsView."""

from __future__ import annotations

from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QWidget


class YaklasimGraphicsView(QGraphicsView):
    """Fare tekerleği ile yakınlaştırma/uzaklaştırma ve sürükleme destekli QGraphicsView."""

    def __init__(self, scene: QGraphicsScene, parent: QWidget | None = None):
        super().__init__(scene, parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)

    def wheelEvent(self, event):
        if event.angleDelta().y() > 0:
            self.scale(1.15, 1.15)
        elif event.angleDelta().y() < 0:
            self.scale(1 / 1.15, 1 / 1.15)
        event.accept()
