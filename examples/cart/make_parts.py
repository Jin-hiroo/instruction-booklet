"""Makes the meshes of the example cart (needs cadquery). python make_parts.py

Not needed to draw the booklet: the STL files are in mesh/. Units are millimetres.
Deck, blocks, axles and wheels lie as they are built: upside down, wheels up.

The cart is a demo and has not been printed. Planned fits: holes of 4.0 mm for heat-set
inserts of 4.6 mm, the axle loose in its block (5.4 on 5.0 mm) and pressed into the wheels
(4.9 on 5.0 mm). Hub and tyre are one part in two colours, printed together. Test the two
press fits on your own printer first."""
import os
import cadquery as cq

os.chdir(os.path.dirname(os.path.abspath(__file__)))


def save(shape, name):
    cq.exporters.export(shape, f'mesh/{name}.stl', tolerance=0.05, angularTolerance=0.15)


SCREWS = [(x, y) for x in (-40, 40) for y in (-26, 26)]

deck = cq.Workplane('XY').box(120, 70, 6, centered=(True, True, False)).edges('|Z').fillet(6)
deck = deck.cut(cq.Workplane('XY').pushPoints(SCREWS).circle(2.0).extrude(6))        # heat-set inserts, pressed in
deck = deck.cut(cq.Workplane('XY').pushPoints([(0, -20), (0, 20)]).circle(3.1).extrude(6))   # pegs of the tray
save(deck, 'deck')

block = cq.Workplane('XY').box(16, 64, 4, centered=(True, True, False))
block = block.union(cq.Workplane('XY').box(16, 40, 18, centered=(True, True, False)))
block = block.cut(cq.Workplane('XY').pushPoints([(0, -26), (0, 26)]).circle(1.7).extrude(4))
block = block.cut(cq.Workplane('XZ', origin=(0, 40, 12)).circle(2.7).extrude(80))    # axle
save(block, 'block')

bore = cq.Workplane('XY').circle(2.45).extrude(10)      # pressed onto the axle
hub = cq.Workplane('XY').circle(12).extrude(10).cut(bore)
hub = hub.cut(cq.Workplane('XY', origin=(0, 0, 7)).circle(10).circle(5).extrude(3))
save(hub, 'wheel_hub')
save(cq.Workplane('XY').circle(16).circle(12).extrude(10).edges('%CIRCLE and >Z').fillet(1), 'wheel_tyre')

tray = cq.Workplane('XY').box(90, 54, 25, centered=(True, True, False)).edges('|Z').fillet(4).faces('>Z').shell(-2.5)
tray = tray.union(cq.Workplane('XY', origin=(0, 0, -5)).pushPoints([(0, -20), (0, 20)]).circle(3).extrude(5))
save(tray, 'tray')

# only a picture for the tool box: the program has no tweezers of its own
half = cq.Workplane('XZ').polyline([(0, 0), (4, 0), (13, 45), (7, 100), (5, 100), (9, 45), (0, 8)]).close().extrude(8)
save(half.union(half.mirror('YZ')), 'tweezers')
