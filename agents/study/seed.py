"""The starting queue for the Growth Architect research study (one task per subtopic + discovery tasks).

Task kinds (Gemini calls each):
  search    1 grounded search, then up to 2 real pages fetched and read (max 3 calls)
  yt_find   1 grounded search that finds YouTube videos; each one found becomes a yt_watch task
  yt_watch  Gemini watches one YouTube video (1 call; first 20 minutes only)
  github    GitHub REST API facts + 1 call to judge the repos (stars/licence/push date come from the API, not Gemini)
  discover  1 grounded call that proposes new subtopics (added as new tasks, the queue is capped)
  probe     plain HTTP check of pages that are usually login/JS-walled (0 calls), so the report can say honestly what was reachable
"""

CATEGORIES = ["fashion / apparel", "beauty / skincare / cosmetics", "supplements / wellness", "consumer tech / gadgets",
              "home decor / furniture", "sports gear / fitness", "jewellery", "food / beverage / coffee", "kids / baby",
              "pets", "luxury brands", "budget / discount stores", "single-product stores (one hero product)",
              "big-catalog stores (hundreds of SKUs)"]

AD_CATEGORIES = ["beauty / skincare", "fashion / apparel", "supplements / health", "gadgets / tech", "home / kitchen",
                 "pets", "fitness / sports", "jewellery / accessories", "food / beverage", "kids / baby"]


def T(id, study, topic, kind, q, priority=1, **kw):
    return {"id": id, "study": study, "topic": topic, "kind": kind, "q": q, "priority": priority, **kw}


def slug(s):
    import re
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


def tasks():
    out = []
    W, A = "website", "ads"
    # ---------- STUDY 1: websites ----------
    for c in CATEGORIES:
        out.append(T(f"w-design-{slug(c)}", W, "design-by-category", "search",
                     f"Shopify / e-commerce store design for {c}: themes used, layout, colour palettes, fonts, photo style, "
                     f"and real example stores (with URLs) that are known as best-in-class for this category"))
    for c in ["fashion and beauty", "supplements and food", "tech and home", "luxury and jewellery"]:
        out.append(T(f"w-design-yt-{slug(c)}", W, "design-by-category", "yt_find",
                     f"store design teardown / review of the best Shopify {c} stores by a web designer or agency", 2))
    for tech, libs in [("3D product viewers and AR on product pages", "model-viewer, Three.js"),
                       ("scroll-triggered animations and reveals", "GSAP ScrollTrigger, Motion (Framer Motion), IntersectionObserver"),
                       ("parallax effects", "CSS scroll-driven animations, GSAP, Lenis"),
                       ("hover effects on product cards (image swap, zoom)", "CSS, vanilla JS"),
                       ("video hero sections on store home pages", "HTML video, poster images, lazy loading"),
                       ("sticky add-to-cart bars on mobile product pages", "vanilla JS, Shopify theme sections"),
                       ("quick view / quick add modals on collection pages", "dialog element, Shopify Section Rendering API"),
                       ("product configurators and customisers", "Three.js, model-viewer, vanilla JS"),
                       ("smooth scrolling and its effect on usability", "Lenis, native scroll"),
                       ("product image carousels and galleries", "Swiper, Splide, Embla")]:
        out.append(T(f"w-interactive-{slug(tech)}", W, "interactive", "search",
                     f"How top e-commerce sites implement {tech}: how it is coded ({libs}), small working code patterns, "
                     f"library licences, and mobile performance / Core Web Vitals impact"))
    out.append(T("w-interactive-mobile-perf", W, "interactive", "search",
                 "Measured mobile performance cost of animation libraries (GSAP, Three.js, Framer Motion, Lenis, Swiper, model-viewer): bundle size, INP, LCP"))
    out.append(T("w-interactive-yt", W, "interactive", "yt_find", "tutorial building interactive e-commerce product page animations with GSAP, Three.js or model-viewer", 2))
    for repo in [["mrdoob/three.js", "google/model-viewer", "darkroomengineering/lenis", "nolimits4web/swiper"],
                 ["greensock/GSAP", "motiondivision/motion", "Splidejs/splide", "davidjerleke/embla-carousel"]]:
        out.append(T(f"w-github-libs-{slug(repo[0])}", W, "interactive", "github", "animation / 3D / carousel libraries used on stores", repos=repo))
    for name, kw in [("Shopify Dawn and official themes", {"repos": ["Shopify/dawn", "Shopify/horizon", "Shopify/skeleton-theme"]}),
                     ("Shopify Hydrogen and Oxygen", {"repos": ["Shopify/hydrogen", "Shopify/hydrogen-demo-store"]}),
                     ("Next.js Commerce and headless storefronts", {"repos": ["vercel/commerce", "medusajs/nextjs-starter-medusa", "Shopify/hydrogen-react"]}),
                     ("open-source Shopify themes", {"search": "shopify theme liquid in:name,description,readme"}),
                     ("e-commerce storefront templates", {"search": "ecommerce storefront template nextjs"}),
                     ("UI component libraries for stores", {"repos": ["shadcn-ui/ui", "tailwindlabs/headlessui", "radix-ui/primitives", "saadeghi/daisyui"]}),
                     ("e-commerce landing page templates", {"search": "ecommerce landing page tailwind"})]:
        out.append(T(f"w-github-{slug(name)}", W, "github", "github", name, **kw))
    for sub in ["hero section copy and above-the-fold layout on product and home pages",
                "trust signals (reviews, badges, guarantees, payment icons) and their measured effect",
                "product detail page (PDP) layout best practice, Baymard Institute research",
                "site speed vs conversion rate data (Google, Deloitte, Portent studies)",
                "mobile checkout usability and abandonment, Baymard checkout research",
                "product reviews and user-generated content impact on conversion (Spiegel Research Center etc.)",
                "product bundles and volume discounts on Shopify, AOV results",
                "honest urgency and scarcity (low stock, shipping cutoffs) vs fake urgency, FTC rules",
                "email and SMS capture pop-ups: timing, offer and benchmark conversion rates (Klaviyo, Omnisend data)",
                "upsells and cross-sells (post-purchase, cart drawer, frequently bought together) results",
                "free shipping thresholds and shipping cost display",
                "product photography and video on PDP effect on conversion",
                "navigation, search and filtering on big-catalog stores (Baymard)",
                "e-commerce conversion rate benchmarks by industry and device (Shopify, IRP Commerce, Littledata)"]:
        out.append(T(f"w-conv-{slug(sub)}", W, "conversion", "search", f"E-commerce conversion research: {sub}. Real data with named sources; separate proven tests from opinion"))
    out.append(T("w-conv-yt", W, "conversion", "yt_find", "CRO expert explains Shopify product page conversion optimisation with real test results", 2))
    for sub in ["Core Web Vitals thresholds (LCP, INP, CLS) and how Shopify themes score",
                "Shopify SEO: structured data, collections, URL limits, what Shopify can't change",
                "image and video optimisation on Shopify (srcset, WebP/AVIF, lazy loading, Shopify CDN)",
                "e-commerce accessibility WCAG 2.2 checklist and common failures, legal risk",
                "what Shopify Online Store 2.0 themes, sections, app blocks and checkout extensibility can and can't do",
                "impact of Shopify apps on page speed and how to audit them"]:
        out.append(T(f"w-tech-{slug(sub)}", W, "speed-seo-a11y", "search", sub))
    for sub in ["top Shopify design agencies (e.g. Pixel Union, Eastside Co, Swanky, Fuel Made) design principles and case studies",
                "successful DTC store owners on what made their website convert",
                "Awwwards / Shopify Plus showcase best e-commerce sites and what they have in common"]:
        out.append(T(f"w-expert-{slug(sub)}", W, "experts", "search", sub, 2))
    for sub in ["famous web designer talk on e-commerce design principles",
                "Shopify agency case study redesign before and after results",
                "store owner shares Shopify store design that made millions"]:
        out.append(T(f"w-expert-yt-{slug(sub)}", W, "experts", "yt_find", sub, 2))
    out.append(T("w-pro-extra", W, "pro-extra", "search", "What senior e-commerce web designers and CRO consultants say beginners always get wrong about store design", 2))

    # ---------- STUDY 2: AI video ads ----------
    for sub in ["Higgsfield AI current video models list and what each is best at",
                "Higgsfield camera motion presets (crash zoom, dolly, FPV, orbit etc.) and how to pick them",
                "Higgsfield image-to-video vs text-to-video, start and end frames, keyframes",
                "Higgsfield product consistency: keeping logos, labels and product shape stable",
                "Higgsfield credit costs and plans per model and per second",
                "Higgsfield failure modes (morphing, warped text/logos, extra fingers) and how creators avoid them",
                "Higgsfield API, MCP or automation options for developers",
                "Higgsfield for product ads and UGC-style ads: workflows from creators"]:
        out.append(T(f"a-hf-{slug(sub)}", A, "higgsfield", "search", sub))
    for sub in ["Higgsfield AI tutorial product ad", "Higgsfield camera presets explained", "Higgsfield start frame end frame tutorial",
                "AI video ad workflow product consistency Higgsfield Kling"]:
        out.append(T(f"a-hf-yt-{slug(sub)}", A, "higgsfield", "yt_find", sub))
    for sub in ["hook types for the first 3 seconds of TikTok / Reels product ads, with retention data",
                "ad script structures: problem-solution, UGC testimonial, demo, before/after, unboxing, listicle",
                "pacing and cut timing in high-performing short-form ads (shot length, cuts per second)",
                "transitions and swipes in short-form ads",
                "text overlays and captions in ads: size, placement, safe zones, word count",
                "sound in short-form ads: trending audio, voiceover, sound-off viewing data",
                "end cards and CTAs in TikTok and Meta ads",
                "best ad length per platform (TikTok, Reels, Shorts, Meta feed) with platform data",
                "TikTok Creative Center top ads insights and Meta creative best practices (official guidance)",
                "creative testing frameworks used by performance agencies (hook testing, iterations)"]:
        out.append(T(f"a-build-{slug(sub)}", A, "ad-structure", "search", sub))
    for sub in ["performance ad director breaks down why TikTok ads win", "UGC ad hook breakdown", "Meta ads creative strategy 2026"]:
        out.append(T(f"a-build-yt-{slug(sub)}", A, "ad-structure", "yt_find", sub))
    for c in AD_CATEGORIES:
        out.append(T(f"a-target-{slug(c)}", A, "targeting", "search", f"Which video ad styles and concepts perform best for {c} products, by price point and audience"))
    out.append(T("a-target-price", A, "targeting", "search", "How ad creative should change for cheap impulse products vs premium products vs subscriptions", 2))
    for sub in ["TikTok top product ads breakdown", "best Shopify dropshipping video ads breakdown shot by shot",
                "winning Facebook ad creatives analysis ecommerce", "best skincare ads breakdown", "best supplement ads breakdown",
                "viral gadget product ads compilation", "best UGC ads examples breakdown", "best fashion brand TikTok ads analysis",
                "AI generated product ad examples that performed", "DTC brand ad teardown", "best pet product ads", "best home product ads tiktok"]:
        out.append(T(f"a-ads-yt-{slug(sub)}", A, "ad-breakdowns", "yt_find", sub, mode="ads"))
    for sub in ["public case studies of high-performing TikTok product ads with results (TikTok for Business success stories)",
                "Meta for Business case studies of DTC video ads with results",
                "Motion app / Foreplay public reports on top-performing ad creatives"]:
        out.append(T(f"a-ads-{slug(sub)}", A, "ad-breakdowns", "search", sub))
    for sub in ["Higgsfield prompts for product shots (macro, hero, rotating, splash)",
                "cinematic AI video prompt structure: shot size, camera move, lens, lighting, negative prompts",
                "AI video prompts for UGC-style handheld ad shots",
                "AI video prompts for food, beauty and fashion product commercials",
                "AI video negative prompts and how to stop morphing",
                "image prompts for start frames of product ads (Higgsfield Soul, Nano Banana, Flux)"]:
        out.append(T(f"a-prompt-{slug(sub)}", A, "prompts", "search", sub))
    for sub in ["Higgsfield prompt guide cinematic", "AI product commercial prompts tutorial"]:
        out.append(T(f"a-prompt-yt-{slug(sub)}", A, "prompts", "yt_find", sub))
    for m in ["Kling", "Google Veo", "Runway", "Seedance (ByteDance)", "OpenAI Sora"]:
        out.append(T(f"a-cmp-{slug(m)}", A, "comparison", "search", f"{m} vs Higgsfield for product video ads: where {m} is clearly better (quality, consistency, cost, length)", 2))
    out.append(T("a-pro-extra", A, "pro-extra", "search", "What performance ad directors and media buyers say matters most in product video ads that beginners miss", 2))

    # ---------- discovery + reachability ----------
    for i, (st, top) in enumerate([(W, "design-by-category"), (W, "interactive"), (W, "conversion"), (A, "higgsfield"),
                                    (A, "ad-structure"), (A, "prompts"), (W, "speed-seo-a11y"), (A, "targeting")]):
        out.append(T(f"disc-{i+1}-{top}", st, top, "discover", top, 2 if i < 4 else 3))
    out.append(T("probe-walled", A, "ad-breakdowns", "probe", "login / JS-walled ad libraries", 1,
                 urls=["https://ads.tiktok.com/business/creativecenter/inspiration/topads/pc/en",
                       "https://www.facebook.com/ads/library/", "https://higgsfield.ai/", "https://higgsfield.ai/pricing"]))
    return out
