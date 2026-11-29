"""Parameters of the v6 network simulator, with their sources.

Units inside the simulator: MiB, seconds, MiB/s, USD. Prices are quoted here in USD per GB
(1 GB = 1024 MiB in this code, as in iteration 5) and converted with per_mib().
"""
MBIT = 8.388608                    # Mbit/s per MiB/s

def mbit(x): return x / MBIT       # Mbit/s -> MiB/s
def per_mib(usd_gb): return usd_gb / 1024.

# --- prices (USD/GB) -----------------------------------------------------------------------------
# CDN volume tiers: iteration-5 list prices (population.PRICE_SOURCES, retrieved 2026-11-28):
# premium = CloudFront NA/EU tiers, budget = bunny.net standard/volume, mid = assumption.
CDN_TIERS = [dict(premium=.085, mid=.030, budget=.010),
             dict(premium=.060, mid=.020, budget=.005),
             dict(premium=.040, mid=.015, budget=.004),
             dict(premium=.020, mid=.010, budget=.002)]
EDGE_SERVE = (.001, .006)          # amortised own edge hardware + colocation (assumption, as v5)
# What the edge-serve price is charged on for a pull-through (in-path) ISP/site cache:
#   'hits' (primary): bytes the cache serves from storage; a miss is forwarded and costs only the CDN
#           egress that already pays for it (the box is sized and amortised for its hits);
#   'all'  (sensitivity): every byte the box forwards, hits and misses (the v6 interim-report model).
# Decided 2026-11-29 after the interim smoke runs, before any v6dev run; PREREGISTRATION_V6 sec. 8.
EDGE_BILL = 'hits'
STORAGE_GB_MONTH = .015            # Cloudflare R2 standard, retrieved 2026-11-28
P2P_FEE = (.00009, .00041)         # SwarmCloud-type P2P SaaS, $0.09-0.41 per TB, retrieved 2026-11-28
MOBILE_METERED = (2., 10.)         # assumption: prepaid/overage mobile data, USD/GB; 0 on unlimited plans
COMPUTE_VCPU_H = .05               # assumption, varied x0.2-x5 in sensitivity
CONTROL_MSG_BYTES = 300            # one control message (headers + small JSON), assumption
HOURS_PER_MONTH = 730.

# Simple-alternative reference prices (Phase 6, PREREGISTRATION_V6 sec. 8): cost-only arms.
REFERENCE_PRICES = dict(budget_cdn_volume=.002,    # bunny.net volume network floor
                        zero_egress_direct=0.,     # R2-like: egress free, storage charged
                        public_model_hosting=0.)   # public model hub: free to the publisher

# --- access links (Mbit/s down, up) ---------------------------------------------------------------
ACCESS = {'dsl': (20., 2.), 'cable': (300., 20.), 'fibre': (1000., 500.), 'fwa': (100., 10.)}
ACCESS_MIX = {'default': {'dsl': .15, 'cable': .45, 'fibre': .3, 'fwa': .1},
              'constrained': {'dsl': .5, 'cable': .2, 'fibre': .05, 'fwa': .25}}
LAN_MIB_S = (mbit(200.), mbit(900.))     # effective household Wi-Fi/Ethernet capacity range
SITE_UPLINK_MBIT = (500., 10000.)        # office uplinks
# Share of ISP aggregation / peering capacity available to the simulated households, as
# sum(access rates) / OVERSUB, before the diurnal background-load factor (which takes up to 45% at
# the evening peak). Net of the background factor this is ~1:4-1:15 at peak, i.e. 20-75 Mbit/s per
# 300 Mbit/s household. (The design's 1:10-1:50 is the ISP's provisioning ratio for all its
# subscribers; applying it to the simulated sample on top of background load double-counted it.)
OVERSUB = (2., 8.)

# --- devices ----------------------------------------------------------------------------------------
DEVICE_TYPES = {  # storage GB available for retained content, upload share of hh uplink, can be gateway
    'pc': (500., 1., True), 'console': (800., 1., False), 'phone': (32., .5, True),
    'tv': (8., .2, False), 'laptop': (128., .8, True)}
HOUSEHOLD_MIX = ('pc', 'console', 'phone', 'phone', 'tv', 'laptop')

# --- device overhead (design sec. 2.6) ------------------------------------------------------------------
# CPU seconds per MiB for SHA-256 verify (~500 MiB/s per core) and TLS/DTLS (~300 MiB/s per core):
CPU_S_PER_MIB = {'hash': 1 / 500., 'crypto': 1 / 300.}
# Energy per MiB transferred (J/MiB). Order-of-magnitude values from the measurement literature
# (e.g. Huang et al., MobiSys 2012, for LTE vs Wi-Fi); assumption-grade, varied in sensitivity.
ENERGY_J_PER_MIB = {'wifi': 1.0, 'cell': 5.0}

# --- control plane (design sec. 2.5) ---------------------------------------------------------------
CTRL_DELAY_S = (.02, .2)
CTRL_LOSS = .01

# --- workload classes (design sec. 2.3); sizes GB, deadlines s --------------------------------------
GB = 1024.
# Background deadlines are shortened from the design's day-scale values so that every request
# finishes inside a bounded drain period (compute budget, NETWORK_ARCHITECTURE sec. 10.3). This
# understates the room for postponement; it is a stated limitation, not a tuning choice.
CLASSES = {
    'game':   dict(size=(20., 150.), urgent_p=.5, deadline_bg=(2 * 3600., 8 * 3600.)),
    'update': dict(size=(.1, 5.), urgent_p=.05, deadline_bg=(2 * 3600., 8 * 3600.)),
    'model':  dict(size=(1., 200.), urgent_p=.4, deadline_bg=(1 * 3600., 6 * 3600.)),
    'sync':   dict(size=(.001, .5), urgent_p=0., deadline_bg=(1800., 2 * 3600.)),
    'file':   dict(size=(.001, 10.), urgent_p=.5, deadline_bg=(1800., 4 * 3600.)),
}
DRAIN_MAX_S = 10 * 3600.           # after the arrival window, run at most this long to finish requests
# urgent requests with no explicit deadline: deadline = slack x (size / nominal access rate)
URGENT_SLACK = (1.5, 4.)

LADDER_MBIT = (1.5, 3., 6., 12., 20.)   # streaming bitrate ladder (Mbit/s), v5 'uhd'-like
SEG_S = 6.
STREAM_BUFFER_CAP = 30.
BBA_RESERVOIR, BBA_CUSHION = 5., 15.

# Scenario families (PREREGISTRATION_V6 sec. 5). Values are dev-tunable before final.
FAMILIES = ('household_mixed', 'game_release', 'patch_day', 'model_sites', 'streaming_live',
            'congested_evening', 'metered_mobile', 'office_site')
NO_BENEFIT = ('n1_single_flat', 'n2_urgent_uncongested', 'n3_single_vendor')
