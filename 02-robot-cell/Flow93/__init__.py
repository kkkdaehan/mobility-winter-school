# -*- coding: utf-8 -*-
from vcApplication import *


def OnStart():
    loadCommand('WinterSchoolFlow93', getApplicationPath() + 'flow93.py')
    addMenuItem('VcTabHome/Winter', 'Configure 93', -1, 'WinterSchoolFlow93')
