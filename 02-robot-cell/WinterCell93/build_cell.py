# -*- coding: utf-8 -*-
"""Build an editable training cell with the Visual Components 5.1 Python 2 command API."""
from vcCommand import *
import vcMatrix
import vcVector
import math
import os

CATALOG = ('file:///' + os.environ['PUBLIC'].replace('\\', '/') +
           '/Documents/Visual Components/5.1/Models/Components/Visual Components/')
# Start X, Y (mm), heading (degrees), belt length (mm). The local +X axis is downstream.
BELTS = [
    (0, 0, 0, 1125), (1125, 0, 0, 1125),
    (2250, 0, 0, 1125), (3375, 0, 0, 1125),
    (5200, 850, 0, 1500), (7600, 150, 0, 1500),
    (3400, -2000, 45, 1500), (5350, -900, -45, 1500)
]
ROBOTS = [(-850, 0, 0), (5400, 0, 125), (7400, 900, 180)]
SOURCES = [(-500, 900), (-540, -900)]
PRODUCTS = [('Empty Crate', 460), ('Crate', 1220), ('Generic Labeled Box', 1840)]
# Belt number and end. The 8th node is a free-standing hand-off.
ENDS = [(1, 'in'), (4, 'out'), (5, 'in'), (5, 'out'), (6, 'in'), (7, 'out'), (8, 'in')]
FREE_NODE = (7400, 1800)
FLOW = 'Flow Components'


def pose(x, y, heading=0):
    matrix = vcMatrix.new()
    matrix.translateRel(float(x), float(y), 0.0)
    matrix.rotateRelZ(float(heading))
    return matrix


def along(index, distance):
    x, y, heading, length = BELTS[index-1]
    a = math.radians(heading)
    return (x + distance * math.cos(a), y + distance * math.sin(a), heading)


def connect(a, b, source='OutInterface', target='InInterface'):
    out_port = a.findBehaviour(source)
    in_port = b.findBehaviour(target)
    if not out_port.canConnect(in_port) or not out_port.connect(in_port):
        raise RuntimeError('Cannot connect %s to %s' % (a.Name, b.Name))


def build(app):
    if app.Components:
        raise RuntimeError('Start with an empty layout. Current work has been preserved.')
    def place(group, model, label, coords):
        part = app.load(CATALOG + group + '/' + model + '.vcmx')
        if not part:
            raise RuntimeError('Check local eCatalog: ' + model)
        part.Name = label
        part.PositionMatrix = pose(*coords)
        part.update()
        return part

    belts = []
    for i, (x, y, angle, length) in enumerate(BELTS, 1):
        belt = place('Conveyors', 'Conveyor', 'C%02d Conveyor' % i, (x, y, angle))
        belt.ConveyorLength = float(length)
        belt.rebuild()
        belt.update()
        belts.append(belt)
    for i in range(3):
        connect(belts[i], belts[i+1])

    for i, coords in enumerate(ROBOTS, 1):
        controller = place('Transport Controllers', 'Robot Transport Controller',
                           'TC%02d Robot Transport Controller' % i, coords)
        robot = place('Robots', 'Generic Articulated Robot',
                      'R%02d Generic Articulated Robot' % i, coords)
        connect(controller, robot, 'RobotPnP', 'RobotPositioner')

    for i, (number, end) in enumerate(ENDS, 1):
        offset = -100 if end == 'in' else BELTS[number-1][3] + 100
        node = place(FLOW, 'Process Node', 'P%02d Process Node' % i, along(number, offset))
        if end == 'in':
            connect(node, belts[number-1])
        else:
            connect(belts[number-1], node)
    place(FLOW, 'Process Node', 'P08 Process Node', FREE_NODE)
    for i, coords in enumerate(SOURCES, 1):
        place(FLOW, 'Feeder Process', 'FP%02d Feeder Process' % i, coords)
    feeder = place(FLOW, 'Feeder', 'F01 Feeder', along(7, 0))
    connect(feeder, belts[6])
    for name, x in PRODUCTS:
        place('Products and Containers', name, name, (x, -1180))
    if len(app.Components) != 28:
        raise RuntimeError('Expected exactly 28 components.')
    for part in app.Components:
        part.update()


def label_stations(app):
    for i in range(1, 9):
        component = app.findComponent('P%02d Process Node' % i)
        process = component.findBehaviour('ProcessExecutor').Processes[0]
        if process.Name.startswith('Process'):
            process.Name = 'P%02d' % i
    for i in (1, 2):
        component = app.findComponent('FP%02d Feeder Process' % i)
        process = component.findBehaviour('ProcessExecutor').Processes[0]
        if process.Name.startswith('Feed') or process.Name.startswith('Process'):
            process.Name = 'FP%02d' % i
    for i, color in enumerate(('light_cyan_matte', 'white', 'magenta_matte'), 1):
        controller = app.findComponent('TC%02d Robot Transport Controller' % i)
        controller.Material = app.findMaterial(color)


def frame(app):
    camera = app.findCamera()
    camera.Coi = vcVector.new(3900., -210., 400.)
    camera.Eye = vcVector.new(3900., -8660., 17700.)


def main():
    app = getApplication()
    build(app)
    label_stations(app)
    frame(app)
    app.render()


addState(main)
