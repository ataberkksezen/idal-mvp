"""Phase 6, Workstream B: per-segment customer economics against the cheapest simple fix.

    py -3 -m research.beachhead_model            # writes research_results_phase6/beachhead.{json,md}

Rule and cost assumptions: research/PREREGISTRATION_PHASE6.md (frozen before these prices were
collected). Every price below carries its public source and retrieval date in PRICES.

Model (per customer per month, USD):
    S = V * (p_alt - p_idal) - C_op - C_int / 12
IDAL can only move bytes from the alternative's source to cheaper sources that exist for the
segment, so p_idal >= p_floor (the cheapest usable source, incl. P2P fees). Two IDAL cases:
  - upper bound: IDAL moves *every* byte to p_floor at no service cost (not achievable; it
    bounds what any scheduler could add on top of the simple fix);
  - measured: IDAL moves the fraction of bytes that the simulator measured lean IDAL moving
    beyond the best conventional alternative (MEASURED_CAPTURE, from iterations 4-5).
If the upper bound fails the screen, the segment fails regardless of scheduling quality.
"""
import itertools, json
from pathlib import Path

RET = '2026-11-28'
PRICES = {  # $/GB unless noted; url, retrieved
 'aws_cloudfront_payg': dict(tiers=[(1e3, 0.), (9e3, .085), (40e3, .080), (100e3, .060), (350e3, .040), (524e3, .030), (4e6, .025), (1e12, .020)],
                             url='https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/', note='US/EU, first 1 TB free'),
 'aws_cloudfront_flat': dict(plans=[(100, 0.), (50e3, 15.), (75e3, 1450.), (125e3, 2250.), (200e3, 3500.), (350e3, 6000.), (600e3, 10000.)],
                             url='https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html',
                             note='Pro $15/50 TB; Premium levels 50-600 TB. "Usage allowances are not hard limits"; sustained excess -> delivery from fewer edges. '
                                  '"Unsupported features" section not read: eligibility for bulk downloads/video unverified'),
 'azure_egress_premium': dict(tiers=[(100, 0.), (10e3, .087), (40e3, .083), (100e3, .07), (350e3, .05), (1e12, .05)],
                              url='https://azure.microsoft.com/en-us/pricing/details/bandwidth/', note='NA/EU; >500 TB contact sales (last tier extrapolated). Used as the public hyperscaler-egress proxy: the AWS EC2 and GCP tables are JS-rendered and were not retrievable'),
 'fastly_payg': dict(tiers=[(100, 0.), (10e3, .12), (10e3, .08), (1e12, .08)], url='https://www.fastly.com/pricing', note='NA/EU; >20 TB contact us (last tier extrapolated)'),
 'bunny_volume': dict(tiers=[(500e3, .005), (500e3, .004), (1e12, .002)], url='https://bunny.net/pricing/cdn/', note='Volume network, 10 PoPs, global'),
 'bunny_standard_naeu': dict(flat=.01, url='https://bunny.net/pricing/cdn/', note='Standard network NA/EU; >100 TB contact sales'),
 'r2_storage_gb_month': dict(flat=.015, url='https://developers.cloudflare.com/r2/pricing/', note='egress free; Class B $0.36/M'),
 'r2_class_b_per_million': dict(flat=.36, url='https://developers.cloudflare.com/r2/pricing/'),
 'b2_storage_gb_month': dict(flat=.00695, url='https://www.backblaze.com/cloud-storage/pricing', note='$6.95/TB-month; free egress up to 3x storage, unlimited via partner CDNs'),
 'hf_public_storage_tb_month': dict(flat=12., url='https://huggingface.co/pricing', note='"Egress and CDN included at no extra cost"'),
 'swarmcloud_p2p': dict(flat=.41/1024, url='https://www.swarmcloud.net/pricing', note='$25/60 TB plan = $0.41/TB; table says "Total Traffic", P2P-only basis unconfirmed'),
}
for v in PRICES.values(): v['retrieved'] = RET

def tiered(name, gb):
    p = PRICES[name]
    if 'flat' in p: return gb * p['flat']
    if 'plans' in p: return next((c for cap, c in p['plans'] if gb <= cap), float('inf'))
    left, usd = gb, 0.
    for size, rate in p['tiers']:
        take = min(left, size); usd += take * rate; left -= take
        if left <= 0: break
    return usd

# Pre-registered base costs (PREREGISTRATION_PHASE6.md section 3)
ENG_WEEK = 4000.; C_INT = 4 * ENG_WEEK; C_OP = 1500.; ALT_INT = 1 * ENG_WEEK
# Fraction of delivered bytes lean IDAL moves to cheaper sources *beyond* the best conventional
# alternative, from measured results (filled from research_results_v5 dev/final when present).
MEASURED_CAPTURE = {'downloads': .03, 'streaming': .05}   # v4: lp_mpc vs cheap_deadline 2.5% (downloads), 2.3 pp (streaming); rounded up

SEGMENTS = [
 dict(key='large_objects', name='Large-object distribution with slack (model weights, datasets, game patches, software updates)',
      V=200e3, slack='hours to days (background updates, prefetch); minutes for interactive model pulls', slack_s=3600, kind='downloads',
      current=lambda V: tiered('azure_egress_premium', V),
      alts={'zero-egress storage (R2) direct': lambda V: 20e3 * PRICES['r2_storage_gb_month']['flat'] + V / .064 / 1e6 * PRICES['r2_class_b_per_million']['flat'],
            'B2 + partner CDN (free egress)': lambda V: 20e3 * PRICES['b2_storage_gb_month']['flat'] + tiered('bunny_volume', V),
            'budget CDN (bunny volume)': lambda V: tiered('bunny_volume', V),
            'CloudFront flat-rate': lambda V: tiered('aws_cloudfront_flat', V),
            'Hugging Face public hosting (models/datasets)': lambda V: 20 * PRICES['hf_public_storage_tb_month']['flat']},
      floor=0., floor_note='authorised peers (BitTorrent/webseed or DO-style) at $0/GB; no P2P fee',
      volume_note='assumed typical: 200 TB/month delivered, 20 TB stored (mid-size game studio / model publisher). Large publishers are PB-scale',
      incumbents='Steam/console stores (no per-GB fee to developers as far as public pages show; not verified), Microsoft Delivery Optimization (LAN/Group/Internet P2P, built into Windows), '
                 'Microsoft Connected Cache (enterprise GA, ISP preview), Apple content caching, BitTorrent/webseeds, Hugging Face Hub (free egress), zero-egress object storage (R2, B2), CloudFront flat-rate'),
 dict(key='live_video_p2p', name='Live and popular video with peer or ISP-cache assistance',
      V=500e3, slack='seconds (live: 2-30 s buffer; VoD: 10-60 s buffer)', slack_s=20, kind='streaming',
      current=lambda V: tiered('aws_cloudfront_payg', V),
      alts={'budget CDN (bunny volume)': lambda V: tiered('bunny_volume', V),
            'CloudFront flat-rate': lambda V: tiered('aws_cloudfront_flat', V),
            'budget CDN + commercial P2P SDK (50% offload)': lambda V: tiered('bunny_volume', .5 * V) + V * PRICES['swarmcloud_p2p']['flat']},
      floor=PRICES['swarmcloud_p2p']['flat'], floor_note='peer bytes at SwarmCloud list fee',
      volume_note='assumed typical: 500 TB/month (regional OTT / live sports streamer)',
      incumbents='SwarmCloud and other WebRTC P2P-CDN SDKs (hls.js/Shaka/dash.js plug-ins), Netflix Open Connect (ISP appliances free to qualifying ISPs, Netflix-only), multi-CDN brokers, CloudFront flat-rate'),
 dict(key='constrained_last_mile', name='Expensive or constrained last mile (satellite, in-flight, maritime, emerging markets, enterprise multi-WAN)',
      V=None, slack='hours for updates and media prefetch; seconds for interactive', slack_s=3600, kind='downloads',
      current=None, alts={}, floor=0.,
      floor_note='on-site cache / LAN peers at $0 over the metered link',
      volume_note='not computed: no satellite, maritime or mobile $/GB could be retrieved from a public page in this session (Starlink pages are JS-only; cable.co.uk redirected off-host)',
      incumbents='on-site caching appliances, Microsoft Connected Cache + Delivery Optimization LAN/Group modes, Apple content caching, SD-WAN vendors (cost/policy-based path selection across WAN links)'),
 dict(key='premium_cdn_locked', name='Customers locked into premium CDN list prices',
      V=100e3, slack='seconds to minutes (whatever their workload has)', slack_s=60, kind='streaming',
      current=lambda V: tiered('fastly_payg', V),
      alts={'budget CDN (bunny standard NA/EU)': lambda V: tiered('bunny_standard_naeu', V),
            'budget CDN (bunny volume)': lambda V: tiered('bunny_volume', V),
            'CloudFront flat-rate': lambda V: tiered('aws_cloudfront_flat', V)},
      floor=PRICES['bunny_volume']['tiers'][0][1], floor_note='budget CDN is the cheapest source IDAL could add without peers',
      volume_note='assumed typical: 100 TB/month on Fastly/CloudFront list price',
      incumbents='every budget CDN, CloudFront flat-rate, multi-CDN brokers, ordinary renegotiation'),
]
# Proprietary large objects (game patches, software updates, private weights): no free public hub.
_lo = dict(SEGMENTS[0]); _lo.update(key='large_objects_private', name='Large-object distribution, proprietary (game patches, software updates, private weights)',
           alts={k: v for k, v in SEGMENTS[0]['alts'].items() if not k.startswith('Hugging Face')})
SEGMENTS[0]['key'] = 'large_objects_public'; SEGMENTS[0]['name'] = 'Large-object distribution, public (open model weights, datasets)'
SEGMENTS.insert(1, _lo)

def evaluate(seg, V=None, mp=1., mc=1., capture=1.):
    """mp scales every price, mc scales IDAL costs; capture = share of bytes IDAL moves to the floor."""
    V = V or seg['V']
    cur = seg['current'](V) * mp
    alts = {k: f(V) * mp + ALT_INT * mc / 12 for k, f in seg['alts'].items()}
    alt_name = min(alts, key=alts.get); alt = alts[alt_name]
    alt_ex_int = alt - ALT_INT * mc / 12
    idal_bytes_cost = alt_ex_int - capture * max(alt_ex_int - V * seg['floor'] * mp, 0.)
    S = alt_ex_int - idal_bytes_cost - C_OP * mc - C_INT * mc / 12
    gross = alt_ex_int - idal_bytes_cost - C_OP * mc
    return dict(V=V, current=cur, alt=alt_name, alt_usd=alt, alts=alts, S=S, share=S / cur if cur else 0.,
                spread=(cur / V) / max(seg['floor'] * mp, 1e-6) if cur else None,
                alt_spread=(alt_ex_int / V) / max(seg['floor'] * mp, 1e-6),
                breakeven_months=(C_INT * mc / gross) if gross > 0 else float('inf'))

def volume_needed(seg, capture=1.):
    lo, hi = 1e3, 1e9
    if evaluate(seg, V=hi, capture=capture)['S'] < 5000: return float('inf')
    for _ in range(80):
        mid = (lo * hi) ** .5
        lo, hi = (mid, hi) if evaluate(seg, V=mid, capture=capture)['S'] < 5000 else (lo, mid)
    return hi

def main():
    out = Path(__file__).resolve().parent.parent / 'research_results_phase6'; out.mkdir(exist_ok=True)
    res = {}
    for seg in SEGMENTS:
        if seg['current'] is None:
            res[seg['key']] = dict(name=seg['name'], computed=False, reason=seg['volume_note'], passes=False); continue
        cap_m = MEASURED_CAPTURE[seg['kind']]
        base_ub = evaluate(seg); base_m = evaluate(seg, capture=cap_m)
        grid = {f'p{mp}_c{mc}': evaluate(seg, mp=mp, mc=mc)['S'] for mp, mc in itertools.product((.5, 1., 1.5), repeat=2)}
        pess = evaluate(seg, mp=.5, mc=1.5)['S']
        spread_ok = base_ub['spread'] is not None and base_ub['spread'] >= 5
        passes = spread_ok and seg['slack_s'] >= 60 and base_ub['S'] >= 5000
        res[seg['key']] = dict(name=seg['name'], computed=True, V_gb=seg['V'], slack=seg['slack'], volume_note=seg['volume_note'], incumbents=seg['incumbents'],
                               floor_note=seg['floor_note'], current_usd=base_ub['current'], alternatives_usd=base_ub['alts'], cheapest_alt=base_ub['alt'],
                               spread_current_vs_floor=base_ub['spread'], spread_alt_vs_floor=base_ub['alt_spread'], S_upper_bound=base_ub['S'], share_upper_bound=base_ub['share'],
                               S_measured=base_m['S'], measured_capture=cap_m, breakeven_months_upper=base_ub['breakeven_months'],
                               sensitivity_upper=grid, S_pessimistic_corner=pess,
                               volume_for_5k_upper_gb=volume_needed(seg), volume_for_5k_measured_gb=volume_needed(seg, cap_m), passes=passes)
    ranked = sorted([k for k in res if res[k]['computed']], key=lambda k: -res[k]['S_pessimistic_corner'])
    summary = dict(prices=PRICES, costs=dict(eng_week=ENG_WEEK, c_int=C_INT, c_op=C_OP, alt_int=ALT_INT), segments=res, ranking=ranked,
                   passing=[k for k in ranked if res[k]['passes']])
    (out / 'beachhead.json').write_text(json.dumps(summary, indent=1, default=lambda o: None) + '\n', encoding='utf-8')
    L = ['| segment | V (TB/mo) | current $/mo | cheapest simple fix | fix $/mo | S upper bound | S measured | S pessimistic | V for $5k (upper) | V for $5k (measured) | passes |', '|---|---|---|---|---|---|---|---|---|---|---|']
    f = lambda x: 'never' if x == float('inf') else f'{x/1e3:,.0f} TB'
    for k in ranked:
        r = res[k]
        L.append(f"| {k} | {r['V_gb']/1e3:,.0f} | ${r['current_usd']:,.0f} | {r['cheapest_alt']} | ${r['alternatives_usd'][r['cheapest_alt']]:,.0f} | ${r['S_upper_bound']:,.0f} | ${r['S_measured']:,.0f} | ${r['S_pessimistic_corner']:,.0f} | {f(r['volume_for_5k_upper_gb'])} | {f(r['volume_for_5k_measured_gb'])} | {'yes' if r['passes'] else 'no'} |")
    for k in res:
        if not res[k]['computed']: L.append(f"| {k} | n/a | n/a | n/a | n/a | not computed | | | | | no |")
    (out / 'beachhead.md').write_text('\n'.join(L) + '\n', encoding='utf-8')
    print('\n'.join(L))

if __name__ == '__main__': main()
