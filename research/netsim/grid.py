"""Knob grids for equal-service tuning on v6dev (V6_COMPLETION_PLAN.md sec. 2). Frozen with the dev code,
before any dev result. Each entry: candidate arm -> list of devrun specs.
Selection (PREREGISTRATION_V6 sec. 3): per arm, the cheapest setting that is service-equivalent to
shared_fair (default setting) on dev; with none, the highest-reliability setting (labelled)."""

REF = "shared_fair{bg_http_delay=60.0,urgent_w=4.0}"   # = the default shared_fair

GRID = {
    'cdn_only':     ["cdn_only", "cdn_only{cdn_set='cheapest'}"],
    'cdn_cache':    ["cdn_cache", "cdn_cache{cdn_set='cheapest'}"],
    'p2p_assisted': ["p2p_assisted", "p2p_assisted{cdn_set='cheapest'}"],
    'do_like':      [f"do_like{{bg_http_delay={d}}}" for d in (0., 60., 300.)],
    'shared_fair':  [f"shared_fair{{bg_http_delay={d},urgent_w={w}}}" for d in (0., 60., 300.) for w in (2., 4., 8.)],
    'ecdn_like':    [f"ecdn_like{{rescue_s={r},cdn_set='{c}'}}" for r in (5., 10.) for c in ('one', 'cheapest')],
    'coop_cost':    [f"coop_cost{{cache_policy='{p}',safety={s}}}" for p in ('lru', 'gdsf') for s in (1.0, 1.15)],
    'lpmpc_indep':  ([f"lpmpc_indep{{safety={s},cdn_set='cheapest'}}" for s in (1.0, 1.15, 1.3)] +
                     [f"lpmpc_indep{{safety={s}}}" for s in (1.0, 1.15, 1.3)] +
                     [f"lpmpc_ba{{safety={s},ba_theta={th}}}" for s in (1.0, 1.15, 1.3) for th in (.25, .5)]),
    'idal_joint':   ([f"joint:{v}{{cdn_set='cheapest'}}" for v in ('centralized', 'hierarchical', 'decentralized')] +
                     [f"joint:{v}{{ba='deploy'}}" for v in ('centralized', 'hierarchical', 'decentralized')] +
                     ["idal_joint[rh]{ba='deploy'}", "idal_joint[rh]{ba='deploy',rh_bg_pen=0.5}",
                      "idal_joint[rh]{cdn_set='cheapest'}", "idal_joint[rh]{ba='deploy',rh_caps=False}"]),
}
CANDIDATES = ('cdn_cache', 'p2p_assisted', 'do_like', 'ecdn_like', 'lpmpc_indep', 'shared_fair', 'coop_cost')
REFERENCE = ('ref_budget_volume', 'ref_zero_egress', 'ref_public_hosting')
DEV_FAMILIES = ('household_mixed', 'game_release', 'patch_day', 'streaming_live', 'congested_evening',
                'metered_mobile', 'office_site')                 # model_sites: not tuned (compute), settings carried over
NO_BENEFIT = ('n1_single_flat', 'n2_urgent_uncongested', 'n3_single_vendor')

GRID_TUNE = dict(GRID)

def all_specs():
    return [s for v in GRID.values() for s in v]

# --- Phase 7 ablation (NETWORK_ARCHITECTURE sec. 7). Toggles B..F over the A base (lpmpc_ba, CDN only).
TOGGLES = ('B_discovery', 'C_reuse', 'D_coop_cache', 'E_coordination', 'F_gateway')

def ablation_spec(on):
    """on: set of toggles. E switches the arm to the coordinator (allocation + dedup + shaping);
    D adds cooperative edges, and with E also coordinator placement."""
    B, C, D, E, F = (t in on for t in TOGGLES)
    kw = dict(peers=B, edge=B or D, pull_through=B or D, lan_reuse=C, gw=C, coop=D, mobile=F)
    if E:
        kw.update(ba='deploy', place=D, dedup=True, shape=True); base = 'idal_joint[rh]'
    else:
        base = 'lpmpc_ba'
    return base + '{' + ','.join(f'{k}={v!r}' for k, v in kw.items()) + '}'

LADDER = [set(TOGGLES[:i]) for i in range(len(TOGGLES) + 1)]          # A, A+B, ..., G

# --- gateway modes 1-6 (design sec. 4); household families with phones -------------------------------
GATEWAY = {
    '1_direct':       "cdn_only{cdn_set='cheapest'}",
    '2_forwarding':   "cdn_only{cdn_set='cheapest',gw_mode='forward'}",
    '3_proxy':        "cdn_only{cdn_set='cheapest',gw_mode='proxy'}",
    '4_proxy_cache':  "cdn_only{cdn_set='cheapest',gw_mode='proxy',gw=True}",
    '5_multisource':  "lpmpc_ba{gw_mode='proxy',mobile=True}",
    '6_coordinated':  "idal_joint[rh]{ba='deploy',gw_mode='proxy',mobile=True}",
}
GATEWAY_FAMILIES = ('household_mixed', 'metered_mobile', 'congested_evening')

# --- caching study (design sec. 5) -----------------------------------------------------------------
CACHING = {f'{arm}:{pol}': f"{arm}{{cache_policy='{pol}'}}" for arm in ('cdn_cache', 'do_like', 'lpmpc_ba') for pol in ('lru', 'lfu', 'gdsf')}
CACHING.update({'coop_cost:gdsf': "coop_cost", 'joint_placement': "idal_joint[rh]{ba='deploy'}",
                'joint_no_placement': "idal_joint[rh]{ba='deploy',place=False}"})
CACHING_FAMILIES = ('patch_day', 'household_mixed', 'streaming_live', 'game_release')

# Round 2 (added after the dev100 results, IDAL only; favours IDAL, logged in PREREGISTRATION_V6 sec. 8):
# every round-1 IDAL setting shaped household downlinks and failed the worst-decile-slowdown margin.
GRID_ROUND2_IDAL = ([f"joint:{v}{{cdn_set='cheapest',shape=False}}" for v in ('centralized', 'hierarchical', 'decentralized')] +
                    [f"joint:{v}{{ba='deploy',shape=False}}" for v in ('centralized', 'hierarchical', 'decentralized')] +
                    ["idal_joint[rh]{ba='deploy',shape=False,rh_caps=False}", "idal_joint[rh]{cdn_set='cheapest',shape=False,rh_caps=False}"])

GRID_TUNE['idal_joint'] = GRID['idal_joint'] + GRID_ROUND2_IDAL
