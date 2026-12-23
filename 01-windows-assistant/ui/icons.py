"""글꼴과 무관하게 배율에 맞춰 그리는 도구 아이콘."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    "moon": "M20.5 14A9 9 0 0 1 10 3.5 9 9 0 1 0 20.5 14Z",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5",
    "gear": "M10 2h4l.7 2.6 2.1 1.2 2.6-.7 2 3.5-1.9 1.9v3l1.9 1.9-2 3.5-2.6-.7-2.1 1.2L14 22h-4l-.7-2.6-2.1-1.2-2.6.7-2-3.5 1.9-1.9v-3L2.6 8.6l2-3.5 2.6.7 2.1-1.2ZM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0",
    "expand": "M14 4h6v6m0-6-7 7M4 14v6h6m-6 0 7-7",
    "shrink": "M14 4v6h6m-6 0 7-7M4 14h6v6m0-6-7 7",
    "close": "M5 5l14 14M5 19 19 5",
    "more": "M4 12h.1M12 12h.1M20 12h.1",
    "code": "M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
    "api": "M9 3H5v6H2v6h3v6h4M15 3h4v6h3v6h-3v6h-4M9 12h.1m3 0h.1m3 0h.1",
    "car": "M3 10l2-5q.4-1 2-1h10q1.6 0 2 1l2 5M3 10h18v8H3ZM5 18v2m14-2v2M6 14h2m8 0h2",
    "plus": "M5 12h14M12 5v14",
}


def icon(name, color):
    width = 3.6 if name == "more" else 1.8
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path d="{PATHS[name]}" stroke="{color}" stroke-width="{width}" fill="none" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    canvas = QPixmap(72, 72)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    QSvgRenderer(QByteArray(svg.encode())).render(painter)
    painter.end()
    return QIcon(canvas)
