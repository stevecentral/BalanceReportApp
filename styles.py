PRIMARY_BUTTON = """
QPushButton {
    background-color: #424242;
    color: #f2f2f2;
    border: 1px solid #585858;
    border-radius: 8px;
    padding: 12px 18px;
    font-size: 15px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #505050;
}

QPushButton:pressed {
    background-color: #383838;
}
"""

SECONDARY_BUTTON = PRIMARY_BUTTON

DATE_INPUT = """
QDateEdit {
    background-color: #383838;
    color: #f2f2f2;
    border: 1px solid #585858;
    border-radius: 7px;
    padding: 8px;
    font-size: 15px;
}
"""

CARD = """
QFrame {
    background-color: #303030;
    border: 1px solid #484848;
    border-radius: 12px;
}

QFrame QLabel {
    background-color: transparent;
    border: none;
}
"""

TEXT_INPUT = """
QLineEdit {
    background-color: #383838;
    color: #f2f2f2;
    border: 1px solid #585858;
    border-radius: 7px;
    padding: 8px;
    font-size: 15px;
}

QLineEdit:focus {
    border: 1px solid #8a8a8a;
}
"""

TABLE = """
QTableWidget {
    background-color: #303030;
    alternate-background-color: #353535;
    color: #f2f2f2;
    border: 1px solid #484848;
    border-radius: 8px;
    gridline-color: #484848;
}

QTableWidget::item {
    padding: 8px;
}

QHeaderView::section {
    background-color: #424242;
    color: #f2f2f2;
    border: none;
    border-right: 1px solid #585858;
    border-bottom: 1px solid #585858;
    padding: 8px;
    font-weight: 600;
}
"""