from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *


class Window(QWidget):
    def __init__(self, elliptec_instr):
        self.instr = elliptec_instr
        super().__init__()
        self.__settings_icon = QIcon('cog8a_128.png')
        self.__home_icon = QIcon('home_a_128.png')
        self.position_labels = {}
        self.initUI()
        self.show()

    def initUI(self):
        outer_layout = QVBoxLayout()
        # loop over stages in instr or in settings?
        # Why are there 2?
        # one has user settings like name, the other has settings from device
        # they are linked through serial / address (both have to be unique)
        for addr, info in self.instr.stages_info.items():
            if 'stages' in self.instr._settings and info.serial in self.instr._settings['stages']:
                stage_dict = self.instr._settings['stages'][info.serial]
            else:
                stage_dict = {}
            outer_layout.addWidget(self.stage_groupbox(addr, info, stage_dict))
        self.setLayout(outer_layout)

        # if 'stages' in self.instr._settings:
        #     for ser, stage_dict in self.instr._settings['stages'].items():
        #         if 'address' in stage_dict:
        #             addr = stage_dict['address']
        #             if addr in self.instr.stages_info:
        #                 stage_inf = self.instr.stages_info[addr]
        #
        #         outer_layout.addWidget(self.stage_groupbox(stage_dict))

    def update_pos_label(self):
        pass

    def stage_groupbox(self, address, stage_info, stage_dict):
        if 'name' not in stage_dict:
            stage_dict['name'] = 'ELL{}  (S/N:{})'.format(stage_info.model, stage_info.serial)
        gb = QGroupBox(stage_dict['name'])
        gb.setCheckable(True)
        grid = QGridLayout()
        buttons = []  # this list will hold the buttons in order to modify their sizes later

        cw = 3  # number of "grid columns" to use for the center column

        # TOP ROW:
        grid.addWidget(QLabel('pos:'), 0, 0)

        pos_label = QLabel('---')
        grid.addWidget(pos_label, 0, 1, 1, cw)
        self.position_labels[stage_info.serial] = pos_label

        but_settings = QToolButton()
        but_settings.setIcon(self.__settings_icon)
        grid.addWidget(but_settings, 0, cw+1)
        buttons.append(but_settings)

        # 2nd ROW:
        but_home =  QToolButton()
        but_home.setIcon(self.__home_icon)
        but_home.clicked.connect(lambda: self.instr.home(address))
        grid.addWidget(but_home, 1, 0)
        buttons.append(but_home)

        dspb_abs = QDoubleSpinBox()
        # dspb_jog.setSuffix('')
        grid.addWidget(dspb_abs, 1, 1, 1, cw)

        but_move_abs = QToolButton()
        but_move_abs.setText('Go')
        grid.addWidget(but_move_abs, 1, cw+1)
        buttons.append(but_move_abs)

        # 3rd ROW:
        but_jog_left = QToolButton()
        but_jog_left.setArrowType(Qt.LeftArrow)
        grid.addWidget(but_jog_left, 2, 0)
        buttons.append(but_jog_left)

        dspb_jog = QDoubleSpinBox()
        # dspb_jog.setSuffix('')
        grid.addWidget(dspb_jog, 2, 1, 1, cw)

        but_jog_right = QToolButton()
        but_jog_right.setArrowType(Qt.RightArrow)
        grid.addWidget(but_jog_right, 2, cw+1)
        buttons.append(but_jog_right)

        # Make all QToolButtons the same size:
        max_width = max([b.sizeHint().width() for b in buttons])
        max_height = max([b.sizeHint().height() for b in buttons])
        for b in buttons:
            b.setFixedSize(max_width, max_height)

        gb.setLayout(grid)  # Add the grid with al the widgets to the Groupbox
        return gb

        # settings_icon = QIcon('cog8a_128.png')
        # home_icon = QIcon('home_a_128.png')
        #
        #
        # # b1 = QPushButton('hello')
        # # b1.setIcon(QCommonStyle.SP_ArrowLeft)
        # # b1 = QToolButton()
        # # b1.setIcon(self.style().standardIcon(getattr(QStyle, 'SP_ArrowBack')))
        # # b1.setIcon(self.style().standardIcon(QStyle.SP_ArrowBack))
        #
        # # b1.setIcon(settings_icon)
        # # b1.setIcon(QIcon('./cog8a_128.png'))
        #
        # layout = QGridLayout()
        # buttons = []
        #
        # info_layout = QHBoxLayout()
        # but_settings = QToolButton()
        # but_settings.setIcon(settings_icon)
        # # info_layout.addWidget(but_settings)
        # layout.addWidget(but_settings, 0, 1)
        # buttons.append(but_settings)
        #
        # abs_layout = QHBoxLayout()
        # but_home =  QToolButton()
        # but_home.setIcon(home_icon)
        # but_move_abs = QToolButton()
        # but_move_abs.setText('Go')
        #
        # self.home_but = but_home
        #
        # # abs_layout.addWidget(but_home)
        # # abs_layout.addWidget(but_move_abs)
        # layout.addWidget(but_home, 1, 0)
        # layout.addWidget(but_move_abs, 1, 3)
        # buttons.append(but_home)
        # buttons.append(but_move_abs)
        #
        # jog_layout = QHBoxLayout()
        # but_jog_left = QToolButton()
        # but_jog_left.setArrowType(Qt.LeftArrow)
        # but_jog_right = QToolButton()
        # but_jog_right.setArrowType(Qt.RightArrow)
        #
        # dspb_jog = QDoubleSpinBox()
        # dspb_jog.setSuffix('')
        # # jog_layout.addWidget(but_jog_left)
        # # jog_layout.addWidget(but_jog_right)
        # layout.addWidget(but_jog_left, 2, 0)
        # layout.addWidget(but_jog_right, 2, 3)
        # buttons.append(but_jog_left)
        # buttons.append(but_jog_right)
        #
        # outer_layout.addLayout(info_layout)
        # outer_layout.addLayout(abs_layout)
        # outer_layout.addLayout(jog_layout)
        # self.setLayout(layout)
        #
        # max_width = max([b.sizeHint().width() for b in buttons])
        # max_height = max([b.sizeHint().height() for b in buttons])
        # for b in buttons:
        #     b.setFixedSize(max_width, max_height)
        #
        #
        # print(but_settings.sizeHint())
        # print(but_home.sizeHint())
        # print(but_move_abs.sizeHint())
        # print(but_jog_left.sizeHint())


from hyperion.controller.thorlabs.elliptec import ELLx

e = ELLx('COM5', stages={11700127: {'address': 0, 'name': 'sampleX'}})
e = ELLx('COM5', stages={11700127: {'address': 0}})
if not e._is_initialized:
    e.initialize()
app = QApplication([])
window = Window(e)
app.exec_()
