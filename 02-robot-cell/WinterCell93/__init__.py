# -*- coding: utf-8 -*-
from vcApplication import *


def OnStart():
    loadCommand('WinterSchoolBuild93', getApplicationPath() + 'build_cell.py')
    addMenuItem('VcTabHome/Winter', 'Build 93', -1, 'WinterSchoolBuild93')
