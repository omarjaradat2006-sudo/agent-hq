"""Round 4 starting points: how to build Shopify stores that look high quality, are easy to navigate, convert, and don't look AI-made.

Nothing here is trusted as a fact. Store domains are CANDIDATES only: a store only counts for a category when the study fetched it,
it is a real Shopify storefront with products, and its OWN products (products.json or its product sitemap) match that category's
keywords (code check, see study4.store_categories). Round 2 filed a support portal and a kitchen brand under "sports": the product
check exists so that can't happen again. Every link in the outputs must have appeared in a page the study fetched or a search result.
"""

# ---------------- the 14 store types (Round 2's list, every one finished in Round 4) ----------------
# id, label, product keywords (matched as whole words in product title / type / tags; None = positioning type checked by numbers),
# candidate stores (verified at run time; Round 2's analysed stores are added as candidates too), discovery search
CATEGORIES = [
    ("fashion", "Fashion / apparel",
     ["shirt", "t-shirt", "tee", "hoodie", "sweatshirt", "sweater", "cardigan", "jacket", "coat", "dress", "skirt", "jeans", "denim", "pants",
      "trousers", "chinos", "shorts", "joggers", "legging", "top", "blouse", "tank", "polo", "henley", "flannel", "vest", "jumpsuit",
      "romper", "bodysuit", "bra", "underwear", "boxer", "brief", "socks", "sneakers", "shoes", "boots", "sandals", "loafers", "swimsuit",
      "bikini", "swim", "crewneck", "pullover", "overshirt", "parka", "beanie", "cap", "hat", "scarf", "pajama", "lounge set", "apparel"],
     ["allbirds.com", "tentree.com", "outdoorvoices.com", "taylorstitch.com", "chubbiesshorts.com", "trueclassictees.com", "cutsclothing.com",
      "kotn.com", "bombas.com", "frankandoak.com", "naadam.co", "rhone.com", "unitedbyblue.com", "hiutdenim.co.uk"],
     "best Shopify clothing stores examples"),
    ("beauty", "Beauty / skincare",
     ["serum", "moisturizer", "moisturiser", "cleanser", "toner", "sunscreen", "spf", "lipstick", "lip", "gloss", "balm", "mascara",
      "foundation", "concealer", "blush", "bronzer", "highlighter", "eyeshadow", "eyeliner", "brow", "primer", "powder", "palette",
      "skincare", "makeup", "fragrance", "perfume", "eau de parfum", "shampoo", "conditioner", "hair oil", "hair mask", "body wash",
      "lotion", "cream", "mask", "exfoliant", "retinol", "nail", "polish", "setting spray", "tint", "cosmetic"],
     ["colourpop.com", "kyliecosmetics.com", "fentybeauty.com", "rarebeauty.com", "summerfridays.com", "kosas.com", "tower28beauty.com",
      "glowrecipe.com", "gisou.com", "mytopicals.com", "meritbeauty.com", "jonesroadbeauty.com"],
     "best Shopify beauty skincare stores examples"),
    ("supplements", "Supplements / wellness",
     ["supplement", "vitamin", "multivitamin", "protein", "whey", "creatine", "collagen", "greens", "electrolyte", "electrolytes", "gummies",
      "gummy", "probiotic", "prebiotic", "pre-workout", "preworkout", "magnesium", "omega", "fish oil", "capsules", "capsule", "softgels",
      "powder", "hydration", "ashwagandha", "nootropic", "adaptogen", "zinc", "iron", "biotin", "melatonin", "bcaa", "amino", "drink mix"],
     ["drinkag1.com", "ritual.com", "liquid-iv.com", "transparentlabs.com", "ghostlifestyle.com", "livemomentous.com", "seed.com",
      "bloomnu.com", "olly.com", "cymbiotika.com", "gruns.co", "javycoffee.com"],
     "best Shopify supplement stores examples"),
    ("tech", "Tech / gadgets",
     ["charger", "charging", "cable", "case", "phone case", "magsafe", "power bank", "battery", "earbuds", "headphones", "speaker", "adapter",
      "hub", "dock", "keyboard", "mouse", "stand", "mount", "tripod", "camera", "lens", "drone", "smartwatch", "watch band", "screen protector",
      "usb", "usb-c", "lightning", "wireless", "bluetooth", "laptop", "tablet", "ipad", "iphone", "airpods", "gadget", "led", "projector"],
     ["nomadgoods.com", "peakdesign.com", "nativeunion.com", "casetify.com", "mous.co", "satechi.net", "anker.com", "dbrand.com",
      "pitaka.com", "twelvesouth.com", "moment.co", "ugreen.com"],
     "best Shopify electronics gadget stores examples"),
    ("home", "Home / decor",
     ["sheet", "sheets", "duvet", "comforter", "pillow", "pillowcase", "blanket", "throw", "quilt", "towel", "towels", "bath mat", "rug",
      "rugs", "mattress", "sofa", "chair", "table", "lamp", "candle", "vase", "decor", "frame", "mirror", "curtain", "pan", "pot", "skillet",
      "cookware", "bakeware", "knife", "knives", "cutting board", "dinnerware", "plate", "bowl", "mug", "glassware", "storage", "basket",
      "shelf", "bedding", "linen", "kitchen", "utensil", "dish", "tray"],
     ["brooklinen.com", "ruggable.com", "parachutehome.com", "snowehome.com", "burrow.com", "fromourplace.com", "carawayhome.com",
      "materialkitchen.com", "bollandbranch.com", "floydhome.com", "greatjonesgoods.com", "hedleyandbennett.com"],
     "best Shopify home decor stores examples"),
    ("sports", "Sports gear / fitness",
     ["dumbbell", "dumbbells", "kettlebell", "barbell", "weight plate", "plates", "rack", "squat rack", "bench", "rower", "treadmill",
      "resistance band", "bands", "jump rope", "foam roller", "massage gun", "yoga mat", "mat", "yoga", "pilates", "gym", "workout",
      "training", "lifting", "lifting belt", "straps", "wrist wraps", "knee sleeves", "gloves", "boxing", "running", "cycling", "bike",
      "golf", "tennis", "racket", "pickleball", "paddle", "ball", "helmet", "climbing", "hiking", "sports bra", "legging", "activewear",
      "shaker", "recovery", "athletic", "fitness"],
     ["repfitness.com", "manduka.com", "nobullproject.com", "ryderwear.com", "aloyoga.com", "vuoriclothing.com", "hyperice.com",
      "therabody.com", "gymreapers.com", "tenthousand.cc", "bearfitness.com", "eleiko.com"],
     "best Shopify fitness equipment stores examples"),
    ("jewelry", "Jewelry",
     ["necklace", "ring", "rings", "bracelet", "earring", "earrings", "studs", "hoops", "huggies", "pendant", "chain", "charm", "anklet",
      "cuff", "bangle", "jewelry", "jewellery", "diamond", "pearl", "gold", "silver", "vermeil", "sterling", "gemstone", "signet"],
     ["mejuri.com", "analuisa.com", "puravidabracelets.com", "gorjana.com", "missoma.com", "catbirdnyc.com", "auratenewyork.com",
      "kendrascott.com", "astridandmiyu.com", "ringconcierge.com", "jennifermeyer.com", "monicavinader.com"],
     "best Shopify jewelry stores examples"),
    ("food", "Food / drink",
     ["coffee", "tea", "matcha", "snack", "snacks", "chips", "cookie", "cookies", "chocolate", "candy", "sauce", "hot sauce", "chili oil",
      "olive oil", "oil", "spice", "seasoning", "cereal", "granola", "bar", "bars", "jerky", "soda", "sparkling", "water", "juice",
      "drink", "beverage", "can", "cans", "energy drink", "kombucha", "broth", "pasta", "noodles", "honey", "jam", "nut butter", "fish",
      "tinned", "flavor", "flavour", "variety pack"],
     ["deathwishcoffee.com", "liquiddeath.com", "drinkolipop.com", "magicspoon.com", "omsom.com", "eatfishwife.com", "graza.co",
      "drinkpoppi.com", "flybyjing.com", "brightland.co", "kettleandfire.com", "partakefoods.com"],
     "best Shopify food and beverage stores examples"),
    ("kids", "Kids / baby",
     ["baby", "babies", "infant", "newborn", "toddler", "kids", "kid", "children", "child", "toy", "toys", "onesie", "swaddle", "sleep sack", "crib", "stroller", "baby carrier", "baby bottle", "pacifier", "teether", "nursery", "bib", "diaper", "play kit",
      "playmat", "blocks", "puzzle", "stuffed", "plush", "boys", "girls", "youth"],
     ["lovevery.com", "kytebaby.com", "freshlypicked.com", "primary.com", "littleunicorn.com", "nuggetcomfort.com", "snugglemeorganic.com",
      "sollybaby.com", "tenlittle.com", "newtonbaby.com", "ergobaby.com", "copperpearl.com"],
     "best Shopify baby and kids stores examples"),
    ("pets", "Pets",
     ["dog", "dogs", "cat", "cats", "pet", "pets", "puppy", "kitten", "leash", "harness", "collar", "litter", "treat", "treats", "chew",
      "chews", "kibble", "food bowl", "bed", "crate", "toy", "poop bags", "grooming", "flea", "paw", "fur", "catnip"],
     ["wildone.com", "fablepets.com", "maxbone.com", "pupford.com", "earthrated.com", "zestypaws.com", "petlabco.com", "ruffwear.com",
      "kurgo.com", "honestpaws.com", "rifruf.com", "pawz.com"],
     "best Shopify pet stores examples"),
    ("luxury", "Luxury (premium positioning)", None,
     ["staud.clothing", "khaite.com", "fearofgod.com", "rhude.com", "orlebarbrown.com", "byredo.com", "mzwallace.com", "frame-store.com",
      "jennifermeyer.com", "hoorsenbuhs.com", "loefflerrandall.com", "aimeleondore.com"],
     "luxury brands built on Shopify examples"),
    ("budget", "Budget / value", None,
     ["fashionnova.com", "cupshe.com", "halara.com", "hellomolly.com", "showpo.com", "dossier.co", "us.princesspolly.com", "colourpop.com",
      "shopakira.com", "edikted.com", "petalandpup.com", "shopcider.com"],
     "affordable budget Shopify stores examples"),
    ("single", "Single-product store (one hero product)", None,
     ["mantasleep.com", "ember.com", "squattypotty.com", "theoodie.com", "shopbala.com", "graza.co", "ridge.com", "magicmind.com",
      "mudwtr.com", "loopearplugs.com", "getbando.com", "hatchery.com"],
     "single product Shopify store examples one product"),
    ("big", "Big catalog (hundreds of products)", None,
     ["culturekings.com", "us.princesspolly.com", "hellomolly.com", "showpo.com", "kith.com", "fashionnova.com", "cupshe.com",
      "colourpop.com", "stevemadden.com", "gymshark.com", "skims.com", "bluetomato.com"],
     "large catalog Shopify stores examples"),
]
STORES_PER_CATEGORY = 6
PRODUCT_CATS = [c[0] for c in CATEGORIES if c[2]]
# Positioning types: the store must ALSO be a real product store (its products match one of the product categories).
LUXURY_MEDIAN = 200          # median product price, in USD / CAD / AUD / EUR / GBP / NZD / CHF (no conversion: rough, stated in the output)
BUDGET_MEDIAN = 35
SINGLE_MAX_PRODUCTS = 10
BIG_MIN_PRODUCTS = 250
PRICE_CURRENCIES = ("USD", "CAD", "AUD", "EUR", "GBP", "NZD", "CHF", None)
MATCH_SHARE = 0.4            # at least 40% of a store's products must be on-category ...
MATCH_MIN = 3                # ... and at least 3 of them (or all of them when the store sells 1-2 products)

# ---------------- research sites indexed from their own sitemaps (free, robots.txt respected) ----------------
SITES = [
    {"name": "Baymard Institute", "host": "baymard.com", "sitemaps": ["https://baymard.com/sitemap.xml"], "path": r"^/blog/",
     "listing": ["https://baymard.com/blog"]},
    {"name": "Nielsen Norman Group", "host": "nngroup.com", "sitemaps": ["https://www.nngroup.com/sitemap.xml"], "path": r"^/articles/",
     "listing": ["https://www.nngroup.com/articles/"]},
]
# topic id -> (gap, URL keywords, how many pages to read per site)
TOPICS = {
    "design": (1, ["visual-hierarchy", "hierarchy", "white-space", "whitespace", "typography", "font", "typeface", "layout", "grid",
                   "alignment", "homepage", "home-page", "hero", "legibility", "readability", "line-length", "scanning", "f-shaped",
                   "aesthetic", "visual-design", "call-to-action", "cta", "button"], 4),
    "slop": (2, ["stock-photo", "photos", "images", "credibility", "trustworthiness", "trust", "authentic", "generic", "carousel",
                 "aesthetic-usability", "flat-design", "animation", "decorative", "ai-generated", "ai-design"], 2),
    "colour": (3, ["color", "colour", "contrast", "swatch"], 2),
    "pdp": (5, ["product-page", "product-detail", "product-details", "pdp", "product-image", "product-gallery", "size-guide", "sizing",
                "variation", "swatch", "review", "ratings", "shipping", "return", "upsell", "cross-sell", "bundle", "add-to-cart",
                "sticky", "product-description", "specification"], 4),
    "nav": (6, ["navigation", "menu", "mega-menu", "mega", "filter", "filtering", "faceted", "search", "category", "categories",
                "product-list", "product-listing", "list-item", "sorting", "sort", "breadcrumb", "hamburger", "taxonomy"], 4),
    "speed": (7, ["speed", "performance", "load", "loading", "response-time", "web-vitals", "slow"], 1),
    "mobile": (7, ["mobile", "touch", "tap", "thumb", "smartphone", "responsive"], 2),
}
# Pages read directly (the study still checks robots.txt and drops any that don't load)
SEED_READS = [
    ("colour", ["https://webaim.org/articles/contrast/", "https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html"]),
    ("colour", ["https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html", "https://webaim.org/projects/million/"]),
    ("mobile", ["https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html",
                "https://developer.apple.com/design/human-interface-guidelines/accessibility"]),
    ("speed", ["https://web.dev/articles/vitals", "https://web.dev/articles/lcp"]),
    ("speed", ["https://web.dev/articles/inp", "https://web.dev/articles/cls"]),
    ("speed", ["https://shopify.dev/docs/storefronts/themes/best-practices/performance", "https://web.dev/articles/optimize-lcp"]),
    ("design", ["https://m3.material.io/foundations/layout/understanding-layout/spacing",
                "https://m3.material.io/styles/typography/applying-type"]),
]

# ---------------- web searches (Tavily max 15 a day, then free Mojeek / Bing) ----------------
SEARCHES = [
    ("builder", "Shopify designer store design process grid spacing typography"),
    ("builder", "ecommerce web design 8pt spacing system type scale"),
    ("builder", "built a Shopify store with Claude AI what worked"),
    ("builder", "built a Shopify theme with ChatGPT what went wrong"),
    ("slop", "what makes a website look AI generated design"),
    ("slop", "signs of AI generated website template cheap"),
    ("slop", "premium ecommerce website design details restraint"),
    ("colour", "button color A/B test conversion myth evidence"),
    ("colour", "color psychology marketing research evidence myth"),
    ("colour", "checkout trust design color study"),
    ("pdp", "product page layout ecommerce research above the fold"),
    ("nav", "ecommerce navigation small vs large catalog research"),
    ("speed", "Shopify apps slow store speed third party scripts study"),
    ("speed", "Shopify Core Web Vitals benchmark stores"),
]

# ---------------- YouTube (YOUTUBE_API_KEY first for the builders, yt-dlp search otherwise; transcripts via yt-dlp where
# YouTube serves them, else Gemini watches the public video by URL) ----------------
YT = [
    ("builder", "how to build a shopify store step by step designer", 2),
    ("builder", "shopify store design tutorial professional", 2),
    ("builder", "shopify store design mistakes beginners make", 2),
    ("builder", "shopify homepage teardown conversion expert", 2),
    ("builder", "shopify store review cro expert live", 1),
    ("design", "web designer layout grid spacing explained", 2),
    ("design", "how designers plan a website wireframe hierarchy", 1),
    ("design", "mobile first ecommerce design tips", 1),
    ("design", "typography for websites designer tips", 1),
    ("ai-build", "build a shopify store with claude", 2),
    ("ai-build", "build shopify store with chatgpt", 2),
    ("ai-build", "claude code shopify theme", 1),
    ("ai-build", "ai website builder prompts that work design", 1),
    ("slop", "why websites look ai generated", 1),
    ("slop", "make your website look premium not like a template", 1),
    ("colour", "color palette for ecommerce website design", 1),
    ("pdp", "shopify product page conversion tips", 1),
    ("nav", "shopify navigation menu collections best practices", 1),
    ("speed", "shopify speed optimization apps core web vitals", 1),
]
YT_UNITS_PER_DAY = 3000      # the YouTube API key is shared with the other teams: this study uses at most 30% of the 10,000 a day

# ---------------- hosts whose own numbers count as PROVEN (big studies, A/B data, platforms and standards bodies) ----------------
PROVEN_HOSTS = ("baymard.com", "nngroup.com", "thinkwithgoogle.com", "web.dev", "developers.google.com", "w3.org", "webaim.org",
                "developer.apple.com", "m3.material.io", "material.io", "shopify.com", "shopify.dev", "help.shopify.com", "httparchive.org",
                "almanac.httparchive.org", "nielsen.com", "kantar.com", "ipsos.com", "pewresearch.org", "yougov.com", "statista.com",
                "gartner.com", "forrester.com", "mckinsey.com", "hbr.org", "sciencedirect.com", "springer.com", "link.springer.com",
                "nature.com", "arxiv.org", "ssrn.com", "jstor.org", "tandfonline.com", "wiley.com", "onlinelibrary.wiley.com",
                "sagepub.com", "journals.sagepub.com", "apa.org", "blog.google", "support.google.com")

TAVILY_PER_DAY = 15
