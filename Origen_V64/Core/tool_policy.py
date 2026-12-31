"""Independent, fail-closed semantics for the four inspection tools.
Upstream schemas describe shape, not authorization. Never forward arbitrary options.
"""
import math
from workload_profile import STANDARD

TOOLS = frozenset({'get_scene_info','look','search_assets','get_addon_status'})
FIELDS = frozenset({'location','size','scale','materials','modifiers','topology','hidden'})
VIEWS = frozenset({'front','back','left','right','top','three_quarter'})

def deny():
    raise PermissionError('Inspection arguments outside approved policy')

def string(s, limit):
    return isinstance(s,str) and 0 < len(s) <= limit and bool(s.strip()) and not any(ord(c)<32 or ord(c)==127 for c in s)

def integer(v, lo, hi):
    return type(v) is int and lo <= v <= hi

def strings(v, limit, length):
    return isinstance(v,list) and 0 < len(v) <= limit and all(string(s,length) for s in v)

def validate_policy(name, args, profile=STANDARD):
    if name not in TOOLS or not isinstance(args,dict): deny()
    if name == 'get_addon_status':
        # Even a schema-approved update=True would change software.
        if args: deny()
    elif name == 'get_scene_info':
        if set(args)-{'fields','limit','query'}: deny()
        if 'fields' in args and (not strings(args['fields'],len(FIELDS),32) or not set(args['fields']) <= FIELDS): deny()
        if 'limit' in args and not integer(args['limit'],1,profile.scene_items): deny()
        if 'query' in args and not string(args['query'],150): deny()
    elif name == 'search_assets':
        if set(args)-{'source','query','asset_type','limit'}: deny()
        if args.get('source') != 'polyhaven' or not string(args.get('query'),200): deny()
        if args.get('asset_type','all') not in ('all','hdris','textures','models'): deny()
        if not integer(args.get('limit',8),1,20): deny()
    else:
        if set(args)-{'mode','shading','max_size','target','views','distance','frames'}: deny()
        mode=args.get('mode','angles')
        if mode not in ('viewport','camera','angles','frames'): deny()
        if args.get('shading','solid') not in ('solid','material','rendered','wireframe','xray'): deny()
        if not integer(args.get('max_size',1600),200,profile.image_size): deny()
        if 'target' in args and not strings(args['target'],profile.targets,150): deny()
        if 'views' in args:
            v=args['views']
            if mode!='angles' or not strings(v,6,32) or not set(v)<=VIEWS or len(set(v))!=len(v): deny()
        if 'distance' in args:
            v=args['distance']
            if mode not in ('angles','frames') or type(v) not in (float,int) or not 0.01<=v<=10000 or not math.isfinite(v): deny()
        if 'frames' in args:
            v=args['frames']
            if mode!='frames' or not isinstance(v,list) or not 2<=len(v)<=profile.frames or not all(integer(x,-1048574,1048574) for x in v) or len(set(v))!=len(v): deny()
    return args
