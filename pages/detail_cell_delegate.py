from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
)


class DetailCellDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        detail = index.data(Qt.ItemDataRole.UserRole)
        if not detail:
            super().paint(painter, option, index)
            return

        item_option = QStyleOptionViewItem(option)
        self.initStyleOption(item_option, index)
        item_option.text = ""
        style = (
            item_option.widget.style()
            if item_option.widget
            else QApplication.style()
        )
        style.drawControl(
            QStyle.ControlElement.CE_ItemViewItem,
            item_option,
            painter,
            item_option.widget,
        )

        rect = option.rect.adjusted(8, 2, -4, -2)
        main_metrics = QFontMetrics(option.font)
        detail_font = QFont(option.font)
        point_size = detail_font.pointSizeF()
        detail_font.setPointSizeF(
            max(7.0, (point_size if point_size > 0 else 9.0) - 1)
        )
        detail_metrics = QFontMetrics(detail_font)
        main_rect = QRect(
            rect.left(),
            rect.top(),
            rect.width(),
            main_metrics.height(),
        )
        detail_rect = QRect(
            rect.left() + 12,
            rect.top() + main_metrics.height(),
            max(1, rect.width() - 12),
            detail_metrics.height(),
        )
        color_role = (
            QPalette.ColorRole.HighlightedText
            if option.state & QStyle.StateFlag.State_Selected
            else QPalette.ColorRole.Text
        )

        painter.save()
        painter.setPen(option.palette.color(color_role))
        painter.setFont(option.font)
        main_text = main_metrics.elidedText(
            index.data(Qt.ItemDataRole.DisplayRole) or "",
            option.textElideMode,
            main_rect.width(),
        )
        painter.drawText(
            main_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            main_text,
        )
        painter.setFont(detail_font)
        detail_text = detail_metrics.elidedText(
            str(detail),
            option.textElideMode,
            detail_rect.width(),
        )
        painter.drawText(
            detail_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            detail_text,
        )
        painter.restore()

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        detail = index.data(Qt.ItemDataRole.UserRole)
        if not detail:
            return size

        main_metrics = QFontMetrics(option.font)
        detail_font = QFont(option.font)
        point_size = detail_font.pointSizeF()
        detail_font.setPointSizeF(
            max(7.0, (point_size if point_size > 0 else 9.0) - 1)
        )
        detail_metrics = QFontMetrics(detail_font)
        height = main_metrics.height() + detail_metrics.height() + 8
        return QSize(size.width(), max(size.height(), height))
