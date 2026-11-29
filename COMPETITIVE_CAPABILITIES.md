# IDAL competitive capability audit (Phase 1)

Status: Phase 1 deliverable of the network-wide program (branch `network-wide-v6`), written 2026-11-28, before any multi-user simulation exists. Nothing in this file is an experimental result. It decides what the Phase 6 baselines must be able to do, and which IDAL capabilities could even in principle be differentiating.

## How this audit was done

- **Checked this session against primary documentation (2026-11-28):**
  - Microsoft Delivery Optimization (DO): "What is Delivery Optimization?" and "How Delivery Optimization works", learn.microsoft.com, last updated 2026-05-12
  - Microsoft Connected Cache (MCC) for Enterprise and Education overview, and the MCC for ISPs page (public preview)
  - Microsoft eCDN technical overview and "Set up peering groups"
  - IETF RFC 10069, Multipath QUIC (Proposed Standard, November 2026)
  - BitTorrent BEP 19 (WebSeed)
- **Bibliographic and product facts checked on 2026-11-29:** every citation and product named in the notes below. Sources: Crossref metadata, USENIX, the RFC Editor, arXiv and vendor pages (see "Verification log"). Two citations were corrected.
- **Not checked against sources:** characterisations of each system's capabilities beyond what the cited sources state. In particular, the matrix cells for non-Microsoft systems summarise the cited designs from the papers' known content. They were not re-read page by page.
- **Not done:** no paid API was used, no vendor was contacted, and nothing was purchased.

## Capability dimensions

1. **Sources:** what kinds of sources the system can pull from (origin, CDN, cache, peers, other interfaces).
2. **Discovery:** how it finds sources that hold the content.
3. **Cross-device reuse:** whether a copy fetched by one device serves another.
4. **Joint scheduling:** whether transfers of different users are planned together.
5. **Shared bottleneck awareness:** whether it accounts for a link that several users share (household access line, site uplink, ISP peering).
6. **Caching / prefetch:** retention and proactive placement.
7. **Cost optimization:** whether delivery price drives decisions.
8. **Deadline awareness:** whether per-request deadlines or urgency classes drive decisions.
9. **Interoperability:** whether it works across content providers and CDNs.
10. **Deployment:** what has to be installed or controlled.

Legend: **Yes** = documented, built-in capability. **Partial** = limited, rule-based or configuration-only. **No** = absent. **N/A** = outside the system's layer.

## Matrix, dimensions 1–5

| Technology | Sources | Discovery | Cross-device reuse | Joint scheduling | Shared bottleneck awareness |
|---|---|---|---|---|---|
| Microsoft Delivery Optimization | HTTP source (CDN), MCC, peers in parallel | Cloud peer matching by content ID, group ID, external IP and geo; mDNS on Windows 11 | Yes: LAN, group or internet peers; 24 h retention typical at Microsoft IT | Partial: cloud matches peers, no joint transfer plan | Partial: per-device bandwidth caps and time-of-day throttles set by policy |
| Microsoft Connected Cache | Pull-through cache in front of Microsoft CDN | Configured (DOCacheHost, DHCP option 235) or Microsoft routing for ISP nodes | Yes, through the cache | No | No (capacity planning by the admin) |
| Microsoft eCDN | HTTP CDN + WebRTC peers | Peering discovery service picks peers by proximity, cache allocation, stream relevance | Yes, among concurrent viewers of a stream | Partial: backend chooses peer sets; per-segment HTTP/P2P choice is local | Partial: designed to relieve site ISP links; subnet-based groups, no explicit capacity model |
| Peer-assisted CDNs (Akamai NetSession, Peer5, Streamroot, SwarmCloud-type SDKs) | CDN + peers | Tracker / backend | Yes, among viewers of same content | Partial (tracker-level peer selection) | Partial (ISP-locality preferences) |
| Multi-CDN orchestration (DNS/HTTP steering, Conviva C3, NS1-type, VDX) | Several CDNs | Configured CDN list + real-user measurements | No | Partial: C3 and VDX steer aggregate traffic with global view | Partial: CDN/ISP-level congestion via RUM, not household links |
| BitTorrent + HTTP web seeds (BEP 19) | Peers + HTTP/FTP mirrors | Tracker, DHT, PEX | Yes (any peer in swarm) | No (tit-for-tat, rarest-first per peer) | No (per-client rate limits only) |
| Information-centric networking (CCN) | Any node holding a named object | Name-based routing | Yes, in-network caches | No | Partial (hop-by-hop forwarding strategies) |
| Named Data Networking (NDN) | Any node with matching Data | Interest forwarding over FIB, adaptive forwarding strategies | Yes, content store at every forwarder | No | Partial: per-face measurement in forwarding strategies |
| Cooperative edge caching (FemtoCaching, hierarchical CDN caches) | Edge caches, neighbors, origin | Directory / hash routing / summary caches | Yes | No (placement, not transfer scheduling) | Partial in some formulations (backhaul-limited) |
| Joint caching and routing optimization (Dehghan et al. 2015, Ioannidis & Yeh 2017) | Caches + routes in a graph | Assumed known | Yes | Yes, in the model (aggregate rates) | Yes, link capacities are constraints |
| MPTCP / Multipath QUIC (RFC 8684, RFC 10069) | One server, several network paths/interfaces | N/A (same server) | No | No | Partial: coupled congestion control (RFC 6356) avoids overloading a shared bottleneck |
| Content-addressed distribution (IPFS/Bitswap, Dragonfly/Kraken-type P2P registries, chunk-deduplicated stores) | Any holder of a content hash; registries/origins | DHT or tracker or scheduler | Yes, plus chunk-level dedup across versions | Partial: Dragonfly-type schedulers plan peer pieces within a cluster | Partial (cluster-level rate limits) |
| Network-wide traffic engineering (B4, SWAN, Tempus, Amoeba, Pretium, NetStitcher) | Paths inside one operator's WAN | Known topology | N/A (NetStitcher stores and forwards) | Yes: central allocation across flows | Yes: link capacities are the core constraint |

## Matrix, dimensions 6–10

| Technology | Caching / prefetch | Cost optimization | Deadline awareness | Interoperability | Deployment |
|---|---|---|---|---|---|
| Microsoft Delivery Optimization | Peer cache retention (configurable size/age); no publisher-driven prefetch | Indirect: reduces CDN/WAN bytes; respects metered networks; no price model | Partial: foreground/background priority; "delay HTTP download" timers | No: Microsoft content types only (Windows Update, Store, M365, Intune, Edge, Teams, Xbox PC partially) | Built into Windows; peer port 7680; cloud service required for peering |
| Microsoft Connected Cache | Pull-through, persistent; no predictive placement documented | Indirect (saves uplink) | No | No: Microsoft content | Software on Windows (WSL) or Ubuntu host; managed via Azure; ISP variant in public preview |
| Microsoft eCDN | Short-lived peer segment caches during an event | Indirect (offload); priced per seat/event | Partial: segment fetch deadline implicit in player buffer; HTTP used concurrently when P2P is late | Partial: any HLS/DASH stream on any HTTP CDN, but video only and Teams/Stream/Engage focused | Browser or Teams client; SaaS backend; viewer IPs exposed to service |
| Peer-assisted CDNs | Viewer-side segment caches | Yes, offload ratio is the product; some SDKs price per P2P TB | Partial: buffer-aware switching to HTTP | Partial: video players and CDNs of choice | Player SDK |
| Multi-CDN orchestration | No (each CDN caches) | Yes: cost- and performance-weighted steering, committed-volume management | No (per-request latency, not deadlines) | Yes, across CDNs | DNS/HTTP steering service, RUM beacon |
| BitTorrent + web seeds | Seeding = retention | No | No (streaming variants add piece deadlines) | Yes, for anything with torrent metadata | Client + metadata; often blocked in enterprises/ISPs |
| ICN (CCN) | In-network caching by design | No | No | Requires ICN-native network | New network layer (research deployments) |
| NDN | Content store at each node; prefetch via Interests | No (strategies optimise delay/loss) | Partial: Interest lifetime | Requires NDN overlay or native deployment | NFD forwarders, NDN testbed; not on commodity internet paths |
| Cooperative edge caching | Yes, central placement problem | Partial (backhaul cost minimisation) | No | Within one operator | Operator-owned caches |
| Joint caching and routing | Yes | Yes (objective is routing cost) | No (steady-state rates) | Within one operator | Requires control of caches and routes |
| MPTCP / MPQUIC | No | Partial: schedulers can prefer an unmetered path (backup mode) | No (scheduler-dependent) | Server must support the extension; RFC 10069 leaves scheduling to implementations | Both endpoints; middlebox issues for MPTCP |
| Content-addressed distribution | Yes, pinning/seeding; dedup across versions | No | No | Yes for content published with hashes | Daemon/agent + content addressing by the publisher |
| Network-wide TE | NetStitcher only (store-and-forward) | Yes (Pretium: pricing; others: utilisation) | Yes: Tempus/Amoeba/Pretium schedule bulk transfers to deadlines | Single operator | Requires SDN control of the WAN |

## Notes per technology

**Microsoft Delivery Optimization (verified).** DO is cloud-coordinated and multi-source: the client fetches pieces in parallel from the HTTP source, MCC and peers. Every peer piece is checked against a SHA-256 Pieces Hash File (about 1 MB pieces), and the HTTP source is always the fallback. Peer scope is set by download mode: 0 HTTP only, 1 same NAT (default), 2 group ID, 3 internet, 99 simple. Microsoft IT reports more than 76% of content from peers with group mode and 24 h caching. DO already does most of what a "multi-source acquisition with integrity" pitch would claim, for Microsoft content. It does not do price-driven or deadline-driven scheduling beyond priority classes and delay timers, and it is not available to third-party publishers.

**Microsoft Connected Cache (verified).** Software-only pull-through cache for Microsoft content. Enterprise/education version on Windows (WSL) or Ubuntu hosts, managed in Azure. The ISP version is in public preview, with Microsoft routing consumer devices to the cache. Sized for branch offices (tens of devices) up to large sites (thousands).

**Microsoft eCDN (verified).** WebRTC peer mesh for HLS/DASH on top of any HTTP CDN. The client SDK decides per resource, from real-time measurements, whether to fetch from P2P, HTTP or both concurrently. Manifests, DRM licences and keys always come from HTTP, which keeps the provider's authorization intact. Peering groups are defined by subnet mappings, with a "leech" consume-only mode. eCDN is the closest existing product to "buffer-aware peer-assisted streaming" and must be the template for that baseline. (Lineage: built on Peer5, which Microsoft acquired in August 2021 to extend Teams live streaming; Microsoft Teams blog and Times of Israel, 2021-08-11.)

**Peer-assisted CDNs (citations checked).** Akamai NetSession (Zhao et al., IMC 2013) measured peer-assisted delivery at scale; Peer5 (now Microsoft eCDN), Streamroot (acquired by CenturyLink in 2019) and SwarmCloud-type SDKs sell video offload. Phase 6 work already priced SwarmCloud at $0.09–0.41 per P2P TB (`research/population.py`, PRICE_SOURCES).

**Multi-CDN orchestration (citations checked).** Content multihoming with cost/performance optimisation (Liu et al., SIGCOMM 2012); Conviva C3 control plane with global view and local decisions (Ganjam et al., NSDI 2015); VDX brokered CDN marketplace (Mukerjee et al., "Redesigning CDN-Broker Interactions for Improved Content Delivery", CoNEXT 2017). These already implement "centralised view, decentralised data path" and cost-aware source choice across providers. They do not use peers or household caches.

**BitTorrent + web seeds (verified BEP 19).** HTTP/FTP servers act as permanently unchoked seeds, so a client mixes mirrors and peers with per-piece hash verification. Strong integrity and source-agnosticism; no cost or deadline model.

**ICN / NDN (citations checked).** CCN (Jacobson et al., CoNEXT 2009), NDN (Zhang et al., CCR 2014). Name-based retrieval with caching at every forwarder and adaptive forwarding strategies. These give content-level reuse "for free" inside the network but need network-layer deployment that does not exist on commodity paths. An overlay (application-level) version of the same idea is what DO, eCDN and IPFS already are.

**Cooperative edge caching (citations checked).** FemtoCaching (Golrezaei et al., INFOCOM 2012; journal version Shanmugam, Golrezaei et al., IEEE Trans. Information Theory 2013), distributed caching for CDNs (Borst, Gupta, Walid, INFOCOM 2010), coded caching (Maddah-Ali & Niesen, "Fundamental limits of caching", ISIT 2013). Placement theory with known demand; coded caching shows multicast gains that require a shared broadcast medium IDAL does not have.

**Joint caching and routing (citations checked).** Dehghan et al. (INFOCOM 2015) show joint optimal routing and caching is NP-hard in general; Ioannidis & Yeh (ICN 2017 / JSAC 2018) give distributed algorithms with approximation guarantees. This is the theoretical template for the Phase 3 coordinator and the Phase 8 bounds. Novelty from "joint caching and routing" alone is therefore not available.

**MPTCP / MPQUIC (verified RFC 10069).** RFC 10069 standardises path management for one QUIC connection and explicitly leaves address discovery and scheduling to implementations. Multipath transports aggregate interfaces to one server; they do not select among different content sources, and coupled congestion control already addresses shared bottlenecks.

**Content-addressed distribution (citations and products checked).** IPFS/Bitswap (Benet, arXiv:1407.3561, 2014), Uber Kraken and Dragonfly for container images, and chunk-deduplicated model/dataset stores. Relevant to AI model and large-object workloads: version-to-version chunk dedup can cut bytes far more than scheduling does. Any IDAL large-object result must be compared against chunk-level dedup, not just against whole-file transfer.

**Network-wide TE (citations checked).** B4 and SWAN (SIGCOMM 2013) central TE; Tempus (SIGCOMM 2014) and Amoeba (EuroSys 2015) deadline-aware bulk transfer scheduling; Pretium (SIGCOMM 2016) price-aware; NetStitcher (SIGCOMM 2011) store-and-forward through idle capacity. These are the precedent for "postpone nonurgent transfers within service constraints" and for minimum-cost flow over a time-expanded network. They work inside one operator's WAN, where the operator controls every link.

**Other systems with equivalent capabilities (added; must be considered as baselines).** Apple Content Caching (macOS caches Apple software and iCloud content for the LAN), Steam local network game transfers and LanCache-style game caches, and ISP cache programmes (Netflix Open Connect, Google Global Cache, Akamai embedded). Each delivers cross-device reuse and caching for one vendor's content.

## What existing systems already cover

Taken together, existing systems already provide:

- multi-source parallel fetch with per-piece cryptographic verification and HTTP fallback (DO, BitTorrent web seeds, eCDN);
- authorized, group-scoped peer discovery with cloud matching and local discovery (DO, eCDN);
- persistent site and ISP caches managed from a cloud control plane (MCC, Apple Content Caching, Open Connect);
- buffer-aware HTTP/P2P switching for streaming (eCDN, peer-assisted SDKs);
- cost- and performance-aware steering across CDNs with a global view and local data path (C3, VDX, commercial multi-CDN);
- coupled multipath transport across interfaces (MPTCP, MPQUIC);
- deadline-aware, price-aware bulk scheduling and store-and-forward, inside one operator (Tempus, Amoeba, Pretium, NetStitcher);
- joint caching and routing optimisation with distributed algorithms (Ioannidis & Yeh);
- chunk-level version dedup for large objects (content-addressed stores).

A combination of these is not new by itself. The audit does not credit IDAL with novelty for "multi-source", "integrity-verified", "peer-assisted", "cache-aware", "multi-CDN" or "joint caching and routing".

## Candidate capability gaps

Each gap below is stated with the evidence that it is a gap, the reason it may not matter, and how Phase 2–9 will test it. "Candidate" means it is a gap in the systems surveyed, not that IDAL fills it or that filling it is worth money.

**G1. Publisher-agnostic, cross-ecosystem acquisition.** DO, MCC, Apple Content Caching and Steam each reuse content only within one vendor's catalogue; eCDN only for live video. A household or site that downloads a game update, a model checkpoint and a software update from three publishers gets no cross-source coordination. *Why it may not matter:* reuse only pays when the same bytes are requested twice in one place, which is a per-vendor property. Cross-vendor coordination adds shared-bottleneck scheduling, not dedup. *Test:* Phase 7 ablation separates dedup savings (C, D) from coordination savings (E) on mixed workloads.

**G2. Deadline- and price-aware population scheduling at the edge.** DO has priority classes and delay timers; TE systems schedule to deadlines inside one WAN. No surveyed edge system plans each user's nonurgent transfers against explicit deadlines and time-varying prices across users. *Why it may not matter:* CDN egress is priced per GB, not per hour, so postponing a transfer saves money only when (a) prices or capacity vary in time (95th-percentile billing, off-peak tiers, metered mobile), (b) waiting lets a peer or cache copy appear, or (c) postponement relieves a shared bottleneck that would otherwise degrade urgent traffic. With flat per-GB pricing, the benefit is service quality, not cost. *Test:* Phase 9 pricing sensitivity with flat, tiered, time-of-day and 95th-percentile pricing; a flat-price scenario is pre-registered as an expected-no-benefit case.

**G3. Explicit shared-bottleneck allocation across a household/site.** DO throttles per device by policy; coupled congestion control is fair, not priority-aware; router QoS has no deadline knowledge. *Why it may not matter:* the gain is bounded by how often urgent and nonurgent transfers overlap on a saturated link; TCP fairness plus DO background priority may already get most of it. *Test:* the "conventional shared-bandwidth coordination" baseline (weighted fair share with foreground/background classes, DO-like) against the joint coordinator, on the same links.

**G4. Gateway acquisition with independent interfaces.** A phone on 5G plus home broadband offers two independent upstreams for a console. MPTCP/MPQUIC aggregate interfaces only for one connection to one server that supports the extension. *Why it may not matter:* mobile data is usually metered and costs more per GB than CDN egress to the user; consoles and platforms restrict where content can come from; proxying alone adds a hop and saves nothing. *Test:* Phase 4 compares direct, forwarding, proxy, caching gateway, multi-source gateway and coordinated gateway, with the user's mobile data priced.

**G5. Cost-aware joint caching and acquisition for household/site caches.** Cache placement theory assumes known demand and operator-owned caches; deployed site caches are pull-through. *Why it may not matter:* with Zipf demand, pull-through LRU/GDSF capture most hits at realistic storage sizes; prefetching risks unused bytes that cost money. *Test:* Phase 5 compares LRU, LFU, popularity, cooperative and cost-aware caching against joint placement, charging every fill and replication byte.

## What would not count as differentiation

- Savings that come from adding a cache, peers or a second interface that the baseline was not given. Phase 6 gives every baseline equal access to the same resources.
- Savings against CDN-only or `hybrid_all`.
- Savings within a single vendor's ecosystem where DO+MCC, Apple Content Caching or Steam LAN transfer already exist and are free.
- Savings that depend on bypassing a publisher's authorization or DRM. IDAL only reuses content where the provider's authorization allows it, like eCDN.

## Prior result that bounds expectations

Phase 6 (`research_results_phase6/beachhead.md`) found that in every priced segment, a simple alternative (budget CDN, zero-egress storage, public model hosting, commercial P2P SDK) was cheaper than IDAL could save. The network-wide program must beat those simple alternatives on the same footing, not only conventional schedulers.

## Verification log (2026-11-29)

The web search tool failed in both sessions (model error), so the facts were checked in the built-in browser against primary sources. dblp was not used: it sits behind a bot-check page.

| claim | result | source |
|---|---|---|
| Microsoft acquired Peer5 (eCDN lineage) | confirmed, August 2021 | Microsoft Teams blog; Times of Israel, 2021-08-11 |
| CenturyLink acquired Streamroot | confirmed, 2019 | CenturyLink investor relations / PR Newswire |
| Zhao et al., Akamai NetSession | confirmed, IMC 2013 | Crossref |
| Liu, Wang, Yang, content multihoming | confirmed, SIGCOMM 2012 | Crossref |
| Ganjam et al., C3 | confirmed, NSDI 2015 | USENIX |
| Mukerjee et al., VDX | **corrected:** CoNEXT 2017, not SIGCOMM 2017 | Crossref |
| Jacobson et al., CCN | confirmed, CoNEXT 2009 | Crossref |
| Zhang et al., NDN | confirmed, CCR 2014 | Crossref |
| FemtoCaching | **corrected:** Golrezaei et al., INFOCOM 2012; journal version first-authored by Shanmugam, IEEE Trans. IT 2013 | Crossref |
| Maddah-Ali & Niesen, coded caching | conference version ISIT 2013 (cited as such) | Crossref |
| Borst, Gupta, Walid | confirmed, INFOCOM 2010 | Crossref |
| Dehghan et al. | confirmed, INFOCOM 2015 (journal: ToN 2017) | Crossref |
| Ioannidis & Yeh | confirmed, ICN 2017; JSAC 2018 | Crossref |
| B4 (Jain et al.), SWAN (Hong et al.) | confirmed, SIGCOMM 2013 | Crossref |
| Tempus (Kandula et al.) | confirmed, SIGCOMM 2014 | Crossref |
| Amoeba (Zhang et al.) | confirmed, EuroSys 2015 | Crossref |
| Pretium (Jalaparti et al.) | confirmed, SIGCOMM 2016 | Crossref |
| NetStitcher (Laoutaris et al.) | confirmed, SIGCOMM 2011 | Crossref |
| RFC 8684 (MPTCP), RFC 6356 (coupled congestion control) | confirmed | RFC Editor |
| IPFS (Benet) | confirmed, arXiv:1407.3561 (2014) | arXiv |
| Uber Kraken, CNCF Dragonfly | confirmed: P2P container-image distribution projects | GitHub, CNCF |
| Apple content caching | confirmed: caches Apple software updates and apps, and iCloud content | Apple Support |
| Steam Local Network Game Transfers | confirmed (beta from February 2023) | Steam Support FAQ; press coverage |
| Netflix Open Connect, Google Global Cache, LanCache | confirmed to exist as described (ISP and LAN caches) | vendor/project pages |
