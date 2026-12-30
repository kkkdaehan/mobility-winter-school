# -*- coding: utf-8 -*-
"""Configure the teaching cell in Visual Components Premium OLP 5.1."""
import sys
if sys.version_info[0] == 2:
    from vcCommand import *
    import vcMatrix
    import vcVector
import os
import re
import zipfile

ROUTES = (
    ('Empty Crate', ('FP01','P01','P02','P03','P04','P08'), (1,0,2,0,3)),
    ('Crate', ('FP02','P01','P02','P03','P04','P05'), (1,0,2,0,3)),
    ('Generic Labeled Box', ('P06','P07'), (2,))
)


def program(routine, operations, products):
    incoming, outgoing = routine.Statements
    origin = incoming.ProductPositionFrame
    approach = incoming.ResourcePositionFrame
    depart = outgoing.ResourcePositionFrame
    container = outgoing.Container
    for s in list(routine.Statements)[::-1]:
        routine.deleteStatement(s)
    for step in operations:
        op, key = step.split()
        if op in ('receive','feed'):
            s = routine.addStatement(VC_STATEMENT_TRANSPORTIN)
            s.ProductVariableName = key
            s.ResourcePositionFrame = approach
            s.ProductPositionFrame = origin
            s.Source = 'From Container' if op == 'feed' else 'From Previous Process'
            if op == 'receive':
                s.setFilter(VC_FILTER_CONFIGURABLEPRODUCTTYPE)
                s.AcceptAllProductTypes = False
                s.AcceptedProductTypes = [products[key]]
        elif op == 'pack':
            s = routine.addStatement(VC_STATEMENT_TRANSPORTPATTERNIN)
            s.ProductVariableName = key
            s.setFilter(VC_FILTER_CONFIGURABLEPRODUCTTYPE)
            s.AcceptAllProductTypes = False
            s.AcceptedProductTypes = [products[key]]
            s.ProductPositionFrame = origin
            s.ResourcePositionFrame = approach
            s.PatternCount = vcVector.new(1.,1.,1.)
            offset = vcMatrix.new()
            offset.translateRel(0.,0.,12.)
            s.Offset = offset
        elif op == 'attach':
            s = routine.addStatement(VC_STATEMENT_ATTACHPRODUCT)
            s.Parent = 'Tray'
            s.Child = key
        elif op == 'detach':
            s = routine.addStatement(VC_STATEMENT_DETACHPRODUCT)
            s.ProductVariableName = 'Tray'
            s.DetachedVariableName = key
            s.DetachMany = False
        elif op in ('send','exit'):
            s = routine.addStatement(VC_STATEMENT_TRANSPORTOUT)
            s.ProductVariableName = key
            s.ResourcePositionFrame = depart
            s.Container = container
            s.Destination = 'To Container' if op == 'exit' else 'To Next Process'
        elif op == 'remove':
            s = routine.addStatement(VC_STATEMENT_REMOVEPRODUCT)
            s.ProductVariableName = key
        else:
            raise ValueError(step)


def process_name(ref):
    if ref.startswith('FP'):
        return 'Feeder' if ref == 'FP01' else 'Feeder #2'
    return 'Process #%d' % int(ref[1:])


def configure(app):
    pc = getSimulation().ProcessController
    gm, pt = pc.FlowGroupManager, pc.ProductTypeManager
    ts, pm = pc.TransportSystem, pc.ProcessManager
    units = {c.Name.split()[0]:c for c in app.Components}
    expected = [('C',8),('P',8),('FP',2),('F',1),('TC',3),('R',3)]
    required = {prefix+'%02d'%i for prefix,n in expected for i in range(1,n+1)}
    if len(app.Components) != 28 or ts.Links or not required.issubset(units):
        raise ValueError('Open a fresh Build 93 layout')
    for node in required:
        if node.startswith(('FP','P')):
            routine = units[node].findBehaviour('ProcessExecutor').Processes[0]
            if routine.Name != node or len(routine.Statements) != 2:
                raise ValueError('Expected original process ' + node)
    transport = [next(t for t in ts.Controllers if t.Name == 'ConveyorTransport')]
    transport += [units['TC%02d' % n].findBehaviour('TC') for n in (1,2,3)]
    item = pt.findProductType('VC_Can')
    box = pt.findProductType('VC_Cylinder')
    group = gm.createGroup('Flow Group #3')
    case = pt.createProductType('Crate', group)
    prods = dict(Tray=item, Goods=case, Box=box)
    for (name, nodes, modes), product in zip(ROUTES, (item,case,box)):
        product.Name = name
        product.ComponentUri = 'component:' + name
        flow = product.FlowGroup
        seq = pc.FlowTable.createSequence(flow)
        for node in nodes:
            seq.addProcessGroup(pm.findProcessGroup(node))
        for a,b,mode in zip(nodes,nodes[1:],modes):
            src = units[a].findBehaviour('TransportNode')
            dst = units[b].findBehaviour('TransportNode')
            link = ts.createTransportLink(src,dst,transport[mode],flow)
            if not link:
                raise RuntimeError('Cannot connect ' + a + ' -> ' + b)
    instructions = {
        'FP01': ['feed Tray','send Tray'],
        'FP02': ['feed Goods','send Goods'],
        'P01': ['receive Tray','pack Goods','attach Goods','send Tray'],
        'P02': ['receive Tray','send Tray'],
        'P03': ['receive Tray','send Tray'],
        'P04': ['receive Tray','detach Goods','send Goods','send Tray'],
        'P05': ['receive Goods','exit Goods'],
        'P06': ['feed Box','send Box'],
        'P07': ['receive Box','exit Box'],
        'P08': ['receive Tray','remove Tray']
    }
    for ref, ops in instructions.items():
        routine = units[ref].findBehaviour('ProcessExecutor').Processes[0]
        program(routine, ops, prods)
        routine.Name = process_name(ref)
    for prefix, count in expected:
        for i in range(1,count+1):
            obj = units[prefix+'%02d'%i]
            obj.Name = obj.Name.split(' ',1)[1] + (' #%d'%i if i>1 else '')
    for i, tint in enumerate(('cyan','white','magenta'),1):
        units['TC%02d'%i].Material=app.findMaterial(tint)
    camera = app.findCamera()
    camera.Coi = vcVector.new(3900., -210., 400.)
    camera.Eye = vcVector.new(3900., -7620., 15650.)
    assert len(ts.Links)==11
    return units



def group(label, *rows):
    return label + '\n{\n' + '\n'.join(rows) + '\n}'


def prop(label, kind, value, order, live=False):
    flags = ['VISIBLE','EDITABLE_DISCONNECTED','EDITABLE_CONNECTED']
    if live:
        flags.append('EDITABLE_SIMULATING')
    flags += ['DESIGN_TIME_ONLY','MANAGED']
    return group('Variable "rTVariable<%s>"' % kind, 'Name "'+label+'"',
                 'Value '+value, 'Group '+str(order), group('Settings',*flags))


def sequence(name, stations):
    import uuid
    steps, limits = [], []
    for station in stations:
        ref = 'ProcessGroup "'+process_name(station)+'"'
        cfg = group('FlowStepProcessConfiguration', ref,
                    group('Properties',prop('IsOptional','rBool','0',10,True)))
        steps.append(group('FlowStep','Id "'+str(uuid.uuid4())+'"',
                     group('Properties',prop('Name','rString','""',10),
                           prop('IsOptional','rBool','0',20),
                           prop('ProcessMode','rInt','0',30).replace('rTVariable','rTEnumVariable')),
                     group('ProcessGroups',ref),group('FlowStepProcessConfigurations',cfg)))
        limits.append(group('SequenceProcessConfiguration',ref,
                      group('Properties',prop('IsLimitingVisits','rBool','0',10,True),
                            prop('MaxVisitCount','rInt','1',20,True))))
    return group('FlowGroup "'+name+'"',group('ProcessSequence2',group('FlowSteps',*steps),
                 group('SequenceProcessConfigurations',*limits)))


def product_map(data):
    products = data.split('ProductTypes\n')[1].split('ProcessResourceSkills')[0]
    ids = dict(re.findall(r'Name "Name"\s+Value "([^"]+)"[\s\S]+?\bId "([^"]+)"',products))
    flows = data.split('ProcessFlowGroups\n',1)[1].split('ProcessFlowTable2')[0]
    by_id = {uid:label for label,uid in re.findall(
        r'Name "Name"\s+Value "([^"]+)"[\s\S]+?ProductType "([0-9a-f-]+)"',flows)}
    return ids, by_id


def finalize(source, dest):
    # The 5.1 reader uses ProcessSequences2. The legacy command API leaves it empty.
    if os.path.exists(dest):
        raise IOError('Choose a new output file')
    with zipfile.ZipFile(source) as src:
        data = src.read('layout.rsc').decode('utf-8')
        ids, by_id = product_map(data)
        seqs = [sequence(by_id[ids[p]], route) for p,route,modes in ROUTES]
        data, count = re.subn(r'ProcessSequences2\s*\{\s*\}',lambda _:group('ProcessSequences2',*seqs),data)
        if count != 1:
            raise ValueError('Unexpected VC process table')
        for name, prod, interval in [('Feeder Process','Empty Crate',8),('Feeder Process #2','Crate',8),
                                     ('Feeder','Generic Labeled Box',6)]:
            tag = 'Name "'+name+'"\nId '
            start = data.index(tag)
            stop = data.find('Node "rSimResource"', start)
            block = data[start:stop]
            for key, val in [('Part','"'+ids[prod]+'"'),('Interval',str(interval))]:
                block, n = re.subn(r'(Name "'+key+r'"\s+Value )[^\n]+',lambda m:m.group(1)+val,block,count=1)
                if n != 1:
                    raise ValueError('Missing '+name+' '+key)
            data = data[:start] + block + data[stop:]
        with zipfile.ZipFile(dest,'x',zipfile.ZIP_DEFLATED) as dst:
            for f in src.namelist():
                dst.writestr(f, data.encode('utf-8') if f=='layout.rsc' else src.read(f))



def node_name(ref):
    base = 'Feeder Process' if ref.startswith('FP') else 'Process Node'
    num = int(ref.lstrip('FP'))
    return base + (' #%d' % num if num > 1 else '') + '::TransportNode'


def check(path):
    """Check the 5.1 saved configuration without running the simulation."""
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError('Invalid archive')
        data = archive.read('layout.rsc').decode('utf-8')
    ids, groups = product_map(data)
    parts = {part.split('"')[0]:part for part in data.split('Node "rSimResource"\n{\nName "')[1:]}
    if len(parts) != 28:
        raise ValueError('Unexpected component count')
    for feeder, product, seconds in [('Feeder Process','Empty Crate',8),
                                     ('Feeder Process #2','Crate',8),
                                     ('Feeder','Generic Labeled Box',6)]:
        block = parts[feeder]
        part = re.search(r'Name "Part"\s+Value "([^"]+)"',block)
        interval = re.search(r'Name "Interval"\s+Value (\S+)',block)
        if not part or part.group(1) != ids[product] or not interval or float(interval.group(1)) != seconds:
            raise ValueError('Incorrect supply at ' + feeder)
    table = data.split('ProcessFlowTable2',1)[1].split('Node "rSimResource"',1)[0]
    flows = re.findall(r'FlowGroup "([^"]+)"([\s\S]*?)(?=FlowGroup "|\Z)',table)
    if len(flows) != 3:
        raise ValueError('Expected three sequences')
    controllers = ['ConveyorTransport','Robot Transport Controller::TC',
                   'Robot Transport Controller #2::TC','Robot Transport Controller #3::TC']
    expected = []
    for product, nodes, modes in ROUTES:
        flow = groups[ids[product]]
        steps = re.findall(r'ProcessGroups\s*\{\s*ProcessGroup "([^"]+)"',dict(flows)[flow])
        if steps != [process_name(n) for n in nodes]:
            raise ValueError('Unexpected sequence for ' + product)
        for a,b,mode in zip(nodes,nodes[1:],modes):
            expected.append((controllers[mode],node_name(a),node_name(b),flow))
    values = re.findall(r'Name "(?:Implementer|Source|Destination|SupportedGroup)"\s+Value "([^"]+)"',data)
    if sorted(tuple(values[i:i+4]) for i in range(0,len(values),4)) != sorted(expected):
        raise ValueError('Unexpected transport links')
    xml = data.replace('\\\n','').replace('\\"','"').replace('\\r\\n','\n')
    programs = re.findall(r'<process name="([^"]+)">([\s\S]*?)</process>',xml)
    if len(programs) != 10:
        raise ValueError('Unexpected process count')
    for ref in ['FP01','FP02'] + ['P%02d'%n for n in range(1,9)]:
        block = dict(programs)[process_name(ref)]
        commands = re.findall(r'<statement type="VisualComponents.Create3D.I(\w+)Statement"',block)
        target = {'P01':['TransportIn','TransportPatternIn','AttachProduct','TransportOut'],
                  'P04':['TransportIn','DetachProduct','TransportOut','TransportOut'],
                  'P08':['TransportIn','RemoveProduct']}.get(ref,['TransportIn','TransportOut'])
        if commands != target:
            raise ValueError('Unexpected commands at ' + ref)
    print('28 components, 3 flows, 11 transport links, 10 processes, 24 statements')


def main():
    app = getApplication()
    configure(app)
    app.render()


if sys.version_info[0] == 2:
    addState(main)
elif __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Finalize or check a VC 5.1 Winter cell.')
    parser.add_argument('source', help='VC 5.1 layout after Configure 93')
    parser.add_argument('output', nargs='?', help='New layout. Omit to check the source only.')
    args = parser.parse_args()
    if args.output:
        finalize(args.source, args.output)
    check(args.output or args.source)
