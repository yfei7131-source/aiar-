import os, re, sys
import pcbnew
from shapely.geometry import box, Point, Polygon

LAYERS = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
ALL_CU = LAYERS
RES = 0.05
ORIGIN = (0.0, 0.0)
EDGE = 0.20

VIA = (0.35, 0.20)
VIA_COST, B45, B90 = 22.0, 2.5, 12.0
HADD, PGROW, RIPALL_AFTER, PAIR_BONUS = 2.0, 1.2, 12, 0.55
PAIR_OUT = 1.8
PAIR_HARD = False
PAIR_BREAKOUT = 1.0

DEFAULT_CLR = 0.09
CLASS_CLR = {'Default': 0.09}
PLANE_NETS = set()  # Route all unconnected nets (including GND & VSYS) since baseline has 0 zones

def short(n):
    return n.split('/')[-1].rstrip('&')

def route_net(net, cls):
    s = short(net)
    return s not in PLANE_NETS and not net.startswith('unconnected') and s != 'NC'

def width(net, cls):
    s = short(net)
    if s in ('VBUS_5V_MAIN', 'VSYS_TRUNK'):
        return 0.18
    if s in ('VSYS', 'VBUS_5V', 'GND', '3V3', '1V8'):
        return 0.14
    if s in ('RF_50OHM', 'RF_ANT'):
        return 0.14
    return 0.10

def layer_cost(net):
    return [1.0, 1.05, 1.05, 1.05, 1.05, 1.0]

def partner(net):
    s = short(net)
    if s == 'USB_DP': return 'USB_DM'
    if s == 'USB_DM': return 'USB_DP'
    if s == 'XTAL_P': return 'XTAL_N'
    if s == 'XTAL_N': return 'XTAL_P'
    return None

def pair_gap(net):
    return 0.10

def PAIR_FAT(net):
    return False

FAT_R = 2.5

def order_key(o):
    s = short(o['name'])
    pri = 0 if o['partner'] else (1 if s in ('RF_50OHM', 'RF_ANT', 'VBUS_5V', '1V8') else (3 if s in ('GND', 'VSYS') else 2))
    return (pri, -len(o['terms']), s)

def max_len(net, straight, o):
    return 0.0

def via_cost(net):
    return VIA_COST

def board_poly():
    return box(0.0, 0.0, 42.0, 7.8)

def via_keepouts(b):
    return [box(0.0, 0.0, 5.25, 4.10), box(18.65, 0.0, 20.35, 0.70)]

def track_keepouts(b):
    return [(li, box(18.65, 0.0, 20.35, 0.70)) for li in range(6)]

def relax_areas(b):
    return []

EPS_BGA = 0.015
def eps_bga_areas(b):
    return []

BGA_RULE_AREAS = ()
BGA_RULE_CLR = 0.09
