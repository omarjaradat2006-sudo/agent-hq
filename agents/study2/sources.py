"""Round 2 starting points: categories, store candidates, source sites, video searches.

Nothing here is trusted as a fact. Every store candidate is fetched at run time and only counts if its homepage loads
and shows Shopify markers (cdn.shopify.com / Shopify.theme / shopify-section). Every link that ends up in an output must
have appeared in a page the study fetched or a search result it got (the final link check removes anything else).
"""

# ---------------- GAP 1: store categories ----------------
# id, label, theme-page keywords (Theme Store industry words), Shopify-blog heading words, candidate stores (verified at run time)
CATEGORIES = [
    ("fashion", "Fashion / apparel", ["clothing", "fashion", "apparel"], ["clothing", "fashion", "apparel"],
     ["gymshark.com", "allbirds.com", "tentree.com", "outdoorvoices.com", "rothys.com", "hiutdenim.co.uk", "taylorstitch.com", "chubbiesshorts.com"]),
    ("beauty", "Beauty / skincare", ["beauty", "cosmetic", "skincare", "skin care"], ["beauty", "cosmetic", "skincare", "skin"],
     ["colourpop.com", "kyliecosmetics.com", "fentybeauty.com", "rarebeauty.com", "summerfridays.com", "kosas.com", "tower28beauty.com", "glowrecipe.com"]),
    ("supplements", "Supplements / wellness", ["health", "wellness", "supplement", "vitamin", "nutrition"], ["health", "wellness", "supplement", "nutrition"],
     ["drinkag1.com", "ritual.com", "liquid-iv.com", "transparentlabs.com", "ghostlifestyle.com", "livemomentous.com", "seed.com", "bloomnu.com"]),
    ("tech", "Tech / gadgets", ["electronics", "electronic", "gadget", "tech"], ["electronic", "tech", "gadget"],
     ["nomadgoods.com", "ridge.com", "peakdesign.com", "bellroy.com", "nativeunion.com", "casetify.com", "mous.co", "satechi.net"]),
    ("home", "Home / decor", ["home", "decor", "furniture", "interior"], ["home", "decor", "décor", "furniture", "interior"],
     ["brooklinen.com", "ruggable.com", "parachutehome.com", "snowehome.com", "burrow.com", "fromourplace.com", "carawayhome.com", "materialkitchen.com"]),
    ("sports", "Sports gear / fitness", ["sports", "recreation", "fitness", "outdoor"], ["sport", "fitness", "outdoor", "athletic"],
     ["aloyoga.com", "vuoriclothing.com", "repfitness.com", "tenthousand.cc", "nobullproject.com", "ryderwear.com", "manduka.com", "ruffwear.com"]),
    ("jewelry", "Jewelry", ["jewelry", "jewellery", "accessories"], ["jewel"],
     ["mejuri.com", "analuisa.com", "puravidabracelets.com", "gorjana.com", "missoma.com", "catbirdnyc.com", "auratenewyork.com", "kendrascott.com"]),
    ("food", "Food / drink", ["food", "drink", "beverage", "coffee"], ["food", "drink", "beverage", "coffee", "snack"],
     ["deathwishcoffee.com", "liquiddeath.com", "drinkolipop.com", "magicspoon.com", "omsom.com", "eatfishwife.com", "graza.co", "drinkpoppi.com"]),
    ("kids", "Kids / baby", ["baby", "kids", "children", "toys"], ["baby", "kid", "children", "toy"],
     ["lovevery.com", "kytebaby.com", "freshlypicked.com", "primary.com", "littleunicorn.com", "nuggetcomfort.com", "snugglemeorganic.com", "sollybaby.com"]),
    ("pets", "Pets", ["pet"], ["pet", "dog", "cat"],
     ["wildone.com", "fablepets.com", "maxbone.com", "pupford.com", "earthrated.com", "zestypaws.com", "petlabco.com", "ruffwear.com"]),
    ("luxury", "Luxury (premium positioning)", ["luxury", "premium", "high-end", "elegant"], ["luxury"],
     ["staud.clothing", "khaite.com", "fearofgod.com", "rhude.com", "orlebarbrown.com", "byredo.com", "kith.com", "mzwallace.com"]),
    ("budget", "Budget / value", ["budget", "discount", "value", "affordable"], ["budget", "affordable"],
     ["fashionnova.com", "cupshe.com", "halara.com", "hellomolly.com", "showpo.com", "dossier.co", "us.princesspolly.com", "colourpop.com"]),
    ("single", "Single-product store (one hero product)", ["single product", "one product", "few products"], ["one product", "single product", "single-product"],
     ["loopearplugs.com", "mantasleep.com", "ember.com", "squattypotty.com", "theoodie.com", "shopbala.com", "graza.co", "ridge.com"]),
    ("big", "Big catalog (hundreds of products)", ["large catalog", "large catalogs", "lots of products", "big catalog"], ["large catalog"],
     ["culturekings.com", "us.princesspolly.com", "hellomolly.com", "showpo.com", "kith.com", "fashionnova.com", "cupshe.com", "colourpop.com"]),
]
STORES_PER_CATEGORY = 5          # minimum; one spare task per category tries for a 6th
# Rules that let a store analysed for one category also count for these (measured from /products.json, no extra Gemini call)
CROSS_FILL = {"single": lambda s: (s.get("products") or {}).get("count", 999) <= 10,
              "big": lambda s: (s.get("products") or {}).get("count", 0) >= 250}

SHOPIFY_SHOWCASES = ["https://www.shopify.com/blog/shopify-stores"]     # Shopify's own "stores by industry" showcase
THEME_SITEMAP = "https://themes.shopify.com/sitemap_theme_en.xml"       # theme pages (filtered /themes? listings are robots-blocked)

# ---------------- GAP 2: conversion checklist ----------------
SUBTOPICS = [
    ("pdp", "Product page layout", ["product-page", "product-detail", "product-details", "pdp", "product-image", "product-description", "product-gallery"]),
    ("reviews", "Reviews and ratings", ["review", "ratings", "rating", "user-generated", "ugc", "social-proof", "testimonial"]),
    ("trust", "Trust signals", ["trust", "seal", "badge", "guarantee", "credib", "security"]),
    ("shipping", "Shipping and returns info", ["shipping", "delivery", "return", "refund"]),
    ("checkout", "Mobile checkout", ["checkout", "cart-abandon", "abandonment", "guest-checkout", "mobile-commerce", "mobile-ecommerce", "payment"]),
    ("speed", "Page speed", ["speed", "performance", "load-time", "page-load", "core-web-vitals", "lcp"]),
    ("email", "Email capture", ["email", "newsletter", "popup", "pop-up", "modal", "signup", "sign-up", "lead-capture"]),
    ("bundles", "Bundles and upsells", ["bundle", "upsell", "cross-sell", "cross-selling", "recommendation", "average-order", "aov"]),
]
READS_PER_SUBTOPIC = 4           # articles (read 2 per Gemini call)
# Site, sitemap entry points, URL path filter, listing pages to fall back on. Order = preference (research orgs first).
CONV_SITES = [
    {"name": "Baymard Institute", "host": "baymard.com", "sitemaps": ["https://baymard.com/sitemap.xml"], "path": r"^/blog/",
     "listing": ["https://baymard.com/blog"]},
    {"name": "Nielsen Norman Group", "host": "nngroup.com", "sitemaps": ["https://www.nngroup.com/sitemap.xml"], "path": r"^/articles/",
     "listing": ["https://www.nngroup.com/topic/e-commerce/", "https://www.nngroup.com/articles/"]},
    {"name": "CXL", "host": "cxl.com", "sitemaps": ["https://cxl.com/sitemap_index.xml", "https://cxl.com/post-sitemap.xml"], "path": r"^/blog/",
     "listing": ["https://cxl.com/blog/"]},
    {"name": "Shopify blog", "host": "shopify.com", "sitemaps": [], "path": r"^/blog/",
     "listing": ["https://www.shopify.com/blog/topics/conversion-rate-optimization", "https://www.shopify.com/blog/topics/guides",
                 "https://www.shopify.com/blog"]},
    {"name": "Shopify Help Center", "host": "help.shopify.com", "sitemaps": [], "path": r"^/en/manual/",
     "listing": ["https://help.shopify.com/en/manual/online-store/themes/customizing-themes",
                 "https://help.shopify.com/en/manual/checkout-settings", "https://help.shopify.com/en/manual/online-store"]},
]

# ---------------- GAP 3: Higgsfield ----------------
HF_SITEMAP = "https://higgsfield.ai/sitemap.xml"
HF_NAME_SITEMAPS = ("mixed-media-presets", "effects", "apps")      # slugs in these sitemaps = real preset/effect/app names
HF_BUCKETS = [   # (bucket, keywords in the URL slug, how many pages to read)
    ("product-ads", ["product", "ecommerce", "e-commerce", "ads-studio", "ad-generator", "ugc", "commercial", "animate-product"], 4),
    ("models", ["kling", "veo", "seedance", "sora", "wan-", "minimax", "hailuo", "soul", "dop", "nano-banana", "magi", "model"], 4),
    ("camera", ["camera", "motion", "preset", "cinema-studio", "dolly", "zoom", "orbit", "fpv"], 3),
    ("consistency", ["consisten", "soul-id", "reference", "keep-ai", "start-frame", "end-frame", "keyframe"], 3),
    ("credits", ["pricing", "credit", "cost", "unlimited"], 2),
    ("api", ["api", "mcp", "developer", "integration", "automation"], 2),
]
HF_YT = ["higgsfield tutorial product ad", "higgsfield camera presets tutorial", "higgsfield product video consistent",
         "higgsfield ai ugc ad tutorial"]
HF_WATCHES = 10

# ---------------- GAP 4: shot-by-shot ad breakdowns ----------------
AD_BREAKDOWN_YT = ["winning product ad breakdown", "tiktok ad breakdown ecommerce", "ugc ad breakdown shot by shot",
                   "dtc ad creative teardown", "facebook ad creative breakdown ecommerce", "why this ad works product ad analysis"]
# Brands' own public ads on YouTube: kept only if the uploading channel's name contains the brand name and it's <= 90 s
BRAND_ADS = [("Liquid Death", "liquid death commercial"), ("Olipop", "olipop commercial"), ("Gymshark", "gymshark ad"),
             ("Glossier", "glossier ad"), ("Ridge", "ridge wallet commercial"), ("Brooklinen", "brooklinen commercial"),
             ("Death Wish Coffee", "death wish coffee commercial"), ("Mejuri", "mejuri campaign"), ("Lovevery", "lovevery commercial"),
             ("Ruggable", "ruggable commercial"), ("Our Place", "our place always pan ad"), ("Wild One", "wild one dog ad")]
ADS_TARGET = 34                   # stop queuing ad videos once this many breakdowns are saved (goal: 30+)
AD_CASE_SEARCHES = ["agency case study product video ad creative results hook", "ecommerce video ad case study shot by shot creative"]

# ---------------- GAP 5: edit details ----------------
EDIT_YT = ["how to edit tiktok ads pacing captions", "short form ad editing tutorial text overlay end card"]
EDIT_SEARCHES = ["TikTok ads safe zone text placement guidelines", "Reels ads safe zone captions text overlay guidelines"]
EDIT_ALLOWED = ("ads.tiktok.com", "tiktok.com/business", "facebook.com/business", "business.instagram.com", "support.google.com",
                "blog.youtube", "think.withgoogle.com", "business.tiktok.com")

# ---------------- search budget ----------------
TAVILY_PER_DAY = 15               # Tavily is shared by every team (30 a day): the study takes at most half
