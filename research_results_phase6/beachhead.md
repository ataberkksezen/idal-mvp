| segment | V (TB/mo) | current $/mo | cheapest simple fix | fix $/mo | S upper bound | S measured | S pessimistic | V for $5k (upper) | V for $5k (measured) | passes |
|---|---|---|---|---|---|---|---|---|---|---|
| live_video_p2p | 500 | $23,965 | budget CDN + commercial P2P SDK (50% offload) | $1,784 | $-1,583 | $-2,771 | $-3,625 | 5,333 TB | 154,167 TB | no |
| large_objects_private | 200 | $13,685 | zero-egress storage (R2) direct | $634 | $-2,532 | $-2,824 | $-4,099 | never | never | no |
| large_objects_public | 200 | $13,685 | Hugging Face public hosting (models/datasets) | $573 | $-2,593 | $-2,826 | $-4,130 | never | never | no |
| premium_cdn_locked | 100 | $8,392 | budget CDN (bunny volume) | $833 | $-2,833 | $-2,833 | $-4,250 | never | never | no |
| constrained_last_mile | n/a | n/a | n/a | n/a | not computed | | | | | no |
