"""World generation for the v6 simulator: topology, links, prices, devices and the demand plan.

A world is fully determined by (split, family, index, n_users, hours). The demand plan (who asks
for which object when, with which deadline; streaming sessions and their watch durations) is
fixed before any delivery method runs, so every method serves exactly the same requests.
All content is synthetic: objects are ids with sizes and per-piece hashes, no real titles.
"""
import math, random
from dataclasses import dataclass, field
from . import params as P

SPLIT_POOL = {'v6cal': 'train', 'v6dev': 'dev', 'v6final': 'final', 'v6scale': 'dev', 'test': 'train'}

def _logu(r, a, b): return math.exp(r.uniform(math.log(a), math.log(b)))

# --- links ---------------------------------------------------------------------------------------
class Link:
    """Capacity in MiB/s at slot k: base x mod[k] (shared modulation series, e.g. ISP background
    load), or a real throughput series read in place (mobile), scaled."""
    __slots__ = ('id', 'name', 'base', 'mod', 'ser', 'off', 'per', 'scale', 'kind')
    def __init__(self, id, name, base, mod=None, ser=None, off=0, per=1., scale=1., kind=''):
        self.id = id; self.name = name; self.base = base; self.mod = mod; self.ser = ser
        self.off = off; self.per = per; self.scale = scale; self.kind = kind
    def cap(self, k):
        c = self.base
        if self.mod is not None: c *= self.mod[min(int(k * self.per + 1e-9), len(self.mod) - 1)]
        if self.ser is not None: c = self.scale * self.ser[(self.off + int(k * self.per)) % len(self.ser)]
        return max(c, 0.)

def _ar_series(r, n, sigma=.15, rho=.98, events=0., depth=(.3, .7), mean_len=600., floor=.05):
    """Multiplicative AR(1) noise with congestion events (rate per slot, mean length in slots)."""
    out = []; x = 0.; innov = sigma * math.sqrt(1 - rho * rho); ev = 0; d = 1.
    for _ in range(n):
        x = rho * x + r.gauss(0., innov)
        if ev <= 0 and r.random() < events: ev = int(r.expovariate(1 / mean_len)) + 1; d = r.uniform(*depth)
        f = math.exp(x - sigma * sigma / 2) * ((1 - d) if ev > 0 else 1.); ev -= 1
        out.append(max(f, floor))
    return out

def _diurnal(hour):
    """Share of capacity free of background traffic by hour of day (evening peak ~ 21:00)."""
    d = min((hour - 21.) % 24, (21. - hour) % 24)
    return 1. - .45 * math.exp(-d * d / 8.)

# --- entities ------------------------------------------------------------------------------------
@dataclass
class Device:
    id: int; hh: int; kind: str; storage_mib: float; up_share: float; can_gw: bool
    online: list = field(default_factory=list)      # sorted (on, off) intervals in seconds
    mob: int = None                                  # link id of an independent mobile interface
    mob_price: float = 0.                            # USD/GB of that interface
    def is_online(self, t):
        for a, b in self.online:
            if a <= t < b: return True
            if a > t: return False
        return False

@dataclass
class Household:
    id: int; isp: int; region: int; access: str; down: int; up: int; lan: int
    site: bool = False; devices: list = field(default_factory=list)
    gw_cache_mib: float = 0.                          # storage of a household/site gateway box

@dataclass
class Obj:
    id: int; cls: str; size: float; publisher: int; scope: str      # scope: household | isp | any
    family_id: int = None; version: int = 0; prev: int = None; overlap: float = 0.
    rung: int = None                                                 # streaming: ladder index

@dataclass
class Request:
    id: int; t: float; dev: int; obj: int; deadline: float; urgent: bool
    kind: str = 'file'                                               # file | stream
    watch_s: float = 0.                                              # stream: seconds watched (fixed plan)
    title: int = None                                                # stream: title id (objs per rung)

@dataclass
class World:
    seed: str; family: str; n_users: int; dt: float; n_slots: int; t_arrive: float; start_hour: float
    links: list; households: list; devices: list; objs: list; requests: list
    n_isp: int; n_region: int; cdns: tuple; price: dict
    agg_down: list; agg_up: list; peering: dict; edge_out: list; cdn_flow: dict
    edge_cache_mib: list; features: dict
    res: float = 1.        # resolution (s) of the time series (cdn_flow, link mod); independent of dt
    def slot(self, t): return min(int(t / self.dt + 1e-9), self.n_slots - 1)

# --- generator -----------------------------------------------------------------------------------
def make_world(split, family, index, n_users, hours=3., dt=1., start_hour=None):
    hours = float(hours)                   # the seed string must not depend on int vs float (2 vs 2.0)
    r = random.Random(f'idal-net-v6|{split}|{family}|{index}|{n_users}|{hours}')
    nb = family in P.NO_BENEFIT
    t_arr = hours * 3600.; horizon = t_arr + P.DRAIN_MAX_S; n = int(math.ceil(horizon / dt))
    n1 = int(math.ceil(horizon))          # series on a 1 s grid, so the world does not depend on dt
    if start_hour is None:
        start_hour = 18. if family == 'congested_evening' else r.choice((9., 14., 19.))
    n_region = 1 if n_users <= 100 else (3 if n_users <= 2000 else 8)
    n_isp = 2 * n_region
    links = []
    def L(name, base, kind, **kw):
        links.append(Link(len(links), name, base, kind=kind, **kw)); return links[-1].id
    # ISP background modulation: diurnal x AR noise x congestion events
    cong = {'congested_evening': (3e-4, (.5, .8)), 'n2_urgent_uncongested': (0., (0., 0.))}.get(family, (1e-4, (.3, .6)))
    isp_mod = []
    for _ in range(n_isp):
        ar = _ar_series(r, n1, .1, .995, cong[0], cong[1], 900.)
        isp_mod.append([max(.05, _diurnal((start_hour + k / 3600.) % 24) * a) for k, a in enumerate(ar)])
    tier = r.randrange(4); cp = P.CDN_TIERS[tier]
    flat = family == 'n1_single_flat'
    price = dict(premium=cp['premium'], mid=cp['mid'], budget=cp['budget'],
                 edge=r.uniform(*P.EDGE_SERVE), p2p_fee=r.uniform(*P.P2P_FEE), tier=tier)
    cdns = ('premium', 'mid', 'budget')
    # per-client server-side throughput per (cdn, region): base x AR noise with outages
    cdn_flow = {}
    for c in cdns:
        q = {'premium': (30., 120.), 'mid': (15., 80.), 'budget': (8., 60.)}[c]
        for g in range(n_region):
            base = _logu(r, *q)
            ser = _ar_series(r, n1, .25, .99, 2e-5 if c == 'premium' else 6e-5, (.7, 1.), 300., floor=0.)
            cdn_flow[(c, g)] = (base, ser)
    # households / sites
    households = []; devices = []
    site_mode = family in ('office_site', 'model_sites')
    mix = P.ACCESS_MIX['constrained' if family == 'metered_mobile' else 'default']
    from ..real_traces import pool
    real = [d['series'] for d in pool(SPLIT_POOL.get(split, 'train'))]
    while len(devices) < n_users:
        hid = len(households); isp = r.randrange(n_isp); g = isp // 2
        if site_mode:
            nd = min(n_users - len(devices), int(_logu(r, 20, 200)))
            up_m = _logu(r, *P.SITE_UPLINK_MBIT); dn_m = up_m; acc = 'site'
        else:
            nd = 1 if family == 'n1_single_flat' else min(n_users - len(devices), r.choice((1, 2, 3, 3, 4, 5, 6)))
            acc = r.choices(list(mix), list(mix.values()))[0]; dn_m, up_m = P.ACCESS[acc]
            dn_m *= r.uniform(.7, 1.); up_m *= r.uniform(.7, 1.)
        lan = r.uniform(*P.LAN_MIB_S) * (4. if site_mode else 1.)
        hh = Household(hid, isp, g, acc, L(f'hh{hid}.down', P.mbit(dn_m), 'down'), L(f'hh{hid}.up', P.mbit(up_m), 'up'),
                       L(f'hh{hid}.lan', lan, 'lan'), site=site_mode)
        hh.gw_cache_mib = (r.choice((500., 2000.)) if site_mode else r.choice((0., 0., 256., 1024.))) * P.GB
        for j in range(nd):
            if site_mode: kind = r.choice(('pc', 'pc', 'laptop', 'laptop', 'phone'))
            else: kind = P.HOUSEHOLD_MIX[j] if j < len(P.HOUSEHOLD_MIX) else r.choice(P.HOUSEHOLD_MIX)
            st, ups, gw = P.DEVICE_TYPES[kind]
            d = Device(len(devices), hid, kind, st * P.GB * r.uniform(.3, 1.), ups, gw)
            # online sessions over the whole horizon (churn of serving peers)
            p_on = {'pc': .6, 'console': .5, 'phone': .9, 'tv': .3, 'laptop': .6}[kind] * (1.2 if site_mode else 1.)
            t = 0.; on = r.random() < p_on
            while t < horizon:
                dur = r.expovariate(1 / (7200. if on else 3600. * (1 - min(p_on, .95)) / min(p_on, .95) * 2))
                if on: d.online.append((t, t + dur))
                t += dur; on = not on
            if kind == 'phone' and real:
                xs = r.choice(real); m = sum(xs) / len(xs) or 1.
                d.mob = L(f'dev{d.id}.mob', 0., 'mob', ser=xs, off=r.randrange(len(xs)), per=dt, scale=_logu(r, 1., 8.) / m)
                d.mob_price = r.uniform(*P.MOBILE_METERED) if (family == 'metered_mobile' or r.random() < .5) else 0.
            devices.append(d); hh.devices.append(d.id)
        households.append(hh)
    # ISP aggregation, CDN peering, edge cache egress
    agg_down, agg_up, edge_out = [], [], []
    peering = {}
    over = (1.5, 3.) if family == 'n2_urgent_uncongested' else P.OVERSUB
    for i in range(n_isp):
        dn = sum(links[h.down].base for h in households if h.isp == i) or 1.
        upc = sum(links[h.up].base for h in households if h.isp == i) or 1.
        ov = r.uniform(*over)
        agg_down.append(L(f'isp{i}.agg_down', dn / ov, 'agg', mod=isp_mod[i], per=dt))
        agg_up.append(L(f'isp{i}.agg_up', max(upc, dn / 4) / ov, 'agg', mod=isp_mod[i], per=dt))
        for c in cdns:
            peering[(c, i)] = L(f'{c}.isp{i}', dn / ov * r.uniform(.5, 1.5), 'peering', mod=isp_mod[i], per=dt)
        edge_out.append(L(f'isp{i}.edge', dn / ov * r.uniform(.3, 1.), 'edge'))
    edge_cache = [(r.choice((0., 2000., 10000.)) if r.random() < .7 else 0.) * P.GB for _ in range(n_isp)]
    objs, reqs = _demand(r, family, households, devices, t_arr, real)
    feats = dict(tier=tier, n_households=len(households), flat=flat, site_mode=site_mode,
                 edge_cache_gb=[e / P.GB for e in edge_cache], start_hour=start_hour)
    return World(f'{split}|{family}|{index}|{n_users}', family, n_users, dt, n, t_arr, start_hour,
                 links, households, devices, objs, reqs, n_isp, n_region, cdns, price,
                 agg_down, agg_up, peering, edge_out, cdn_flow, edge_cache, feats)

# --- demand --------------------------------------------------------------------------------------
def _demand(r, fam, households, devices, T, real):
    objs = []; reqs = []
    def obj(cls, size, pub, scope, **kw):
        objs.append(Obj(len(objs), cls, size, pub, scope, **kw)); return objs[-1]
    def req(t, d, o, urgent, deadline=None, **kw):
        if deadline is None:
            if urgent:
                hh = households[devices[d].hh]
                deadline = t + o.size / max(.5, _nominal_rate(hh)) * r.uniform(*P.URGENT_SLACK) + 5.
            else:
                deadline = t + r.uniform(*P.CLASSES[o.cls]['deadline_bg'])
        reqs.append(Request(len(reqs), t, d, o.id, deadline, urgent, **kw))
    nb = fam in P.NO_BENEFIT
    single_vendor = fam == 'n3_single_vendor'
    n_pub = 1 if single_vendor else 6
    pub_scope = ['isp' if single_vendor else r.choice(('household', 'household', 'isp', 'any')) for _ in range(n_pub)]
    def size_of(cls): return _logu(r, *P.CLASSES[cls]['size']) * P.GB
    gamers = [d.id for d in devices if d.kind in ('console', 'pc')]
    pcs = [d.id for d in devices if d.kind in ('pc', 'laptop')]
    everyone = [d.id for d in devices]
    # catalogue of games / models (Zipf popularity)
    games = [obj('game', size_of('game'), r.randrange(n_pub), pub_scope[0] if single_vendor else 'household') for _ in range(30)]
    gw = [1 / (i + 1) ** .9 for i in range(len(games))]
    if fam == 'n1_single_flat':
        # every request is for a distinct object: nothing to reuse
        for d in everyone:
            t = r.uniform(0, T); cls = r.choice(('file', 'update', 'sync'))
            o = obj(cls, size_of(cls), 0, 'household'); req(t, d, o, r.random() < .5)
        return objs, reqs
    if fam in ('household_mixed', 'congested_evening', 'metered_mobile', 'n2_urgent_uncongested', 'n3_single_vendor'):
        all_urgent = fam == 'n2_urgent_uncongested'
        for d in devices:
            t = r.expovariate(1 / 3600.)
            while t < T:                                      # sync
                o = obj('sync', size_of('sync'), r.randrange(n_pub), 'household'); req(t, d.id, o, all_urgent)
                t += r.expovariate(1 / 3600.)
            t = r.expovariate(1 / 5400.)
            while t < T:                                      # urgent/non-urgent files (unique objects)
                o = obj('file', size_of('file'), r.randrange(n_pub), 'household'); req(t, d.id, o, all_urgent or r.random() < .5)
                t += r.expovariate(1 / 5400.)
        for d in gamers:                                      # game downloads from a popular catalogue
            if r.random() < .25:
                g = r.choices(games, gw)[0]; req(r.uniform(0, T), d, g, all_urgent or r.random() < .5)
        upd = [obj('update', size_of('update'), p, pub_scope[p]) for p in range(n_pub)]
        for d in everyone:                                    # vendor updates, broadcast-like
            if r.random() < .3:
                u = r.choice(upd); req(r.uniform(0, T), d, u, all_urgent)
        if not nb: _streams(r, devices, T, objs, reqs, live=False, rate=.25)
    elif fam == 'game_release':
        g = obj('game', _logu(r, 40., 150.) * P.GB, 0, r.choice(('household', 'isp')))
        rel = T / 3
        for d in gamers:
            if r.random() < r.uniform(.3, .6):
                if r.random() < .5: req(r.uniform(0, rel), d, g, False, deadline=rel)       # pre-load before release
                else: req(rel + r.expovariate(1 / 600.), d, g, True)                         # at release, urgent
        for d in everyone:
            t = r.expovariate(1 / 5400.)
            while t < T:
                o = obj('file', size_of('file'), 1, 'household'); req(t, d, o, r.random() < .5); t += r.expovariate(1 / 5400.)
    elif fam in ('patch_day', 'office_site'):
        os_u = obj('update', _logu(r, 1., 5.) * P.GB, 0, 'isp')
        apps = [obj('update', size_of('update'), p, 'isp') for p in range(n_pub)]
        for d in pcs:
            req(r.uniform(0, T * .8), d, os_u, False)
            for a in apps:
                if r.random() < .3: req(r.uniform(0, T), d, a, False)
        for d in everyone:
            t = r.expovariate(1 / 3600.)
            while t < T:
                o = obj('file', size_of('file'), 1, 'household'); req(t, d, o, r.random() < .6); t += r.expovariate(1 / 3600.)
    elif fam == 'model_sites':
        fams = []
        for m in range(4):
            base = _logu(r, 2., 120.) * P.GB; prev = None; vs = []
            for v in range(r.choice((2, 3, 4))):
                o = obj('model', base * r.uniform(.95, 1.05), m, 'household', family_id=m, version=v,
                        prev=prev, overlap=r.uniform(.3, .9) if prev is not None else 0.)
                prev = o.id; vs.append(o)
            fams.append(vs)
        for d in pcs:
            for vs in fams:
                if r.random() < .4:
                    k = len(vs); t_rel = [T * (i / k) for i in range(k)]
                    for i, o in enumerate(vs):
                        if r.random() < .7: req(t_rel[i] + r.expovariate(1 / 900.), d, o, r.random() < .4)
    elif fam == 'streaming_live':
        _streams(r, devices, T, objs, reqs, live=True, rate=.6)
    reqs.sort(key=lambda q: (q.t, q.id))
    for i, q in enumerate(reqs): q.id = i
    return objs, reqs

def _nominal_rate(hh):
    return {'dsl': P.mbit(15.), 'cable': P.mbit(200.), 'fibre': P.mbit(600.), 'fwa': P.mbit(60.), 'site': P.mbit(500.)}[hh.access]

def _streams(r, devices, T, objs, reqs, live, rate):
    """Streaming sessions. One Obj per (title, rung) so that caches and peers hold rung-specific bytes."""
    screens = [d for d in devices if d.kind in ('tv', 'laptop', 'phone', 'pc')]
    n_titles = 1 if live else 100
    titles = []
    for ti in range(n_titles):
        dur = (T * .8) if live else r.choice((1800., 3600., 5400.))
        ids = []
        for k, mb in enumerate(P.LADDER_MBIT):
            objs.append(Obj(len(objs), 'stream', P.mbit(mb) * dur, 9, 'isp', family_id=ti, rung=k)); ids.append(objs[-1].id)
        titles.append((dur, ids))
    w = [1 / (i + 1) ** .8 for i in range(n_titles)]
    for d in screens:
        if r.random() < rate:
            ti = 0 if live else r.choices(range(n_titles), w)[0]; dur, ids = titles[ti]
            t0 = r.uniform(0, T * .1) if live else r.uniform(0, max(1., T - 600.))
            watch = min(dur, max(60., r.expovariate(1 / (.5 * dur))))
            reqs.append(Request(len(reqs), t0, d.id, ids[0], t0 + watch, True, kind='stream', watch_s=watch, title=ti))
