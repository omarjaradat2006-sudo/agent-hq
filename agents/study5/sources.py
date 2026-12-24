"""Round 5 starting points: finish the 14 store-type style recipes (6 real stores each) + colour by category.

Nothing here is trusted as a fact. Store domains are CANDIDATES only. Round 5 does NOT need products.json: a store counts for a
category when its homepage loads, robots.txt allows it, and the product cards on its homepage (or one collection page) match that
category's product words (code check, see study5.store_categories). Every link in the outputs must have appeared in a page the study
fetched or a search result.
"""

# ---------------- the 14 store types: id, label, product words (None = positioning type), candidate stores, discovery search ----------------
CATEGORIES = [
    ("fashion", "Fashion / apparel",
     ["shirt", "t-shirt", "tee", "hoodie", "sweatshirt", "sweater", "cardigan", "jacket", "coat", "dress", "skirt", "jeans", "denim", "pants",
      "trousers", "chinos", "shorts", "joggers", "legging", "top", "blouse", "tank", "polo", "henley", "flannel", "vest", "jumpsuit",
      "romper", "bodysuit", "bra", "underwear", "boxer", "brief", "socks", "sneakers", "shoes", "boots", "sandals", "loafers", "swimsuit",
      "bikini", "swim", "crewneck", "pullover", "overshirt", "parka", "beanie", "cap", "hat", "scarf", "pajama", "lounge set", "apparel"],
     ["allbirds.com", "tentree.com", "outdoorvoices.com", "taylorstitch.com", "chubbiesshorts.com", "trueclassictees.com", "cutsclothing.com",
      "kotn.com", "bombas.com", "frankandoak.com", "naadam.co", "rhone.com", "unitedbyblue.com", "hiutdenim.co.uk"],
     "Shopify blog examples of clothing stores"),
    ("beauty", "Beauty / skincare",
     ["serum", "moisturizer", "moisturiser", "cleanser", "toner", "sunscreen", "spf", "lipstick", "lip", "gloss", "balm", "mascara",
      "foundation", "concealer", "blush", "bronzer", "highlighter", "eyeshadow", "eyeliner", "brow", "primer", "powder", "palette",
      "skincare", "makeup", "fragrance", "perfume", "eau de parfum", "shampoo", "conditioner", "hair oil", "hair mask", "body wash",
      "lotion", "cream", "mask", "exfoliant", "retinol", "nail", "polish", "setting spray", "tint", "cosmetic"],
     ["colourpop.com", "kyliecosmetics.com", "fentybeauty.com", "rarebeauty.com", "summerfridays.com", "kosas.com", "tower28beauty.com",
      "glowrecipe.com", "gisou.com", "mytopicals.com", "meritbeauty.com", "jonesroadbeauty.com"],
     "Shopify blog examples of beauty skincare stores"),
    ("supplements", "Supplements / wellness",
     ["supplement", "vitamin", "multivitamin", "protein", "whey", "creatine", "collagen", "greens", "electrolyte", "electrolytes", "gummies",
      "gummy", "probiotic", "prebiotic", "pre-workout", "preworkout", "magnesium", "omega", "fish oil", "capsules", "capsule", "softgels",
      "powder", "hydration", "ashwagandha", "nootropic", "adaptogen", "zinc", "iron", "biotin", "melatonin", "bcaa", "amino", "drink mix"],
     ["drinkag1.com", "ritual.com", "liquid-iv.com", "transparentlabs.com", "ghostlifestyle.com", "livemomentous.com", "seed.com",
      "bloomnu.com", "olly.com", "cymbiotika.com", "gruns.co", "javycoffee.com"],
     "Shopify blog examples of supplement stores"),
    ("tech", "Tech / gadgets",
     ["charger", "charging", "cable", "case", "phone case", "magsafe", "power bank", "battery", "earbuds", "headphones", "speaker", "adapter",
      "hub", "dock", "keyboard", "mouse", "stand", "mount", "tripod", "camera", "lens", "drone", "smartwatch", "watch band", "screen protector",
      "usb", "usb-c", "lightning", "wireless", "bluetooth", "laptop", "tablet", "ipad", "iphone", "airpods", "gadget", "led", "projector"],
     ["nomadgoods.com", "peakdesign.com", "nativeunion.com", "casetify.com", "mous.co", "satechi.net", "anker.com", "dbrand.com",
      "pitaka.com", "twelvesouth.com", "moment.co", "ugreen.com"],
     "Shopify blog examples of electronics gadget stores"),
    ("home", "Home / decor",
     ["sheet", "sheets", "duvet", "comforter", "pillow", "pillowcase", "blanket", "throw", "quilt", "towel", "towels", "bath mat", "rug",
      "rugs", "mattress", "sofa", "chair", "table", "lamp", "candle", "vase", "decor", "frame", "mirror", "curtain", "pan", "pot", "skillet",
      "cookware", "bakeware", "knife", "knives", "cutting board", "dinnerware", "plate", "bowl", "mug", "glassware", "storage", "basket",
      "shelf", "bedding", "linen", "kitchen", "utensil", "dish", "tray"],
     ["brooklinen.com", "ruggable.com", "parachutehome.com", "snowehome.com", "burrow.com", "fromourplace.com", "carawayhome.com",
      "materialkitchen.com", "bollandbranch.com", "floydhome.com", "greatjonesgoods.com", "hedleyandbennett.com"],
     "Shopify blog examples of home decor stores"),
    ("sports", "Sports gear / fitness",
     ["dumbbell", "dumbbells", "kettlebell", "barbell", "weight plate", "plates", "rack", "squat rack", "bench", "rower", "treadmill",
      "resistance band", "bands", "jump rope", "foam roller", "massage gun", "yoga mat", "mat", "yoga", "pilates", "gym", "workout",
      "training", "lifting", "lifting belt", "straps", "wrist wraps", "knee sleeves", "gloves", "boxing", "running", "cycling", "bike",
      "golf", "tennis", "racket", "pickleball", "paddle", "ball", "helmet", "climbing", "hiking", "sports bra", "legging", "activewear",
      "shaker", "recovery", "athletic", "fitness"],
     ["repfitness.com", "manduka.com", "nobullproject.com", "ryderwear.com", "aloyoga.com", "vuoriclothing.com", "hyperice.com",
      "therabody.com", "gymreapers.com", "tenthousand.cc", "bearfitness.com", "eleiko.com"],
     "Shopify blog examples of fitness equipment stores"),
    ("jewelry", "Jewelry",
     ["necklace", "ring", "rings", "bracelet", "earring", "earrings", "studs", "hoops", "huggies", "pendant", "chain", "charm", "anklet",
      "cuff", "bangle", "jewelry", "jewellery", "diamond", "pearl", "gold", "silver", "vermeil", "sterling", "gemstone", "signet"],
     ["mejuri.com", "analuisa.com", "puravidabracelets.com", "gorjana.com", "missoma.com", "catbirdnyc.com", "auratenewyork.com",
      "kendrascott.com", "astridandmiyu.com", "ringconcierge.com", "jennifermeyer.com", "monicavinader.com"],
     "Shopify blog examples of jewelry stores"),
    ("food", "Food / drink",
     ["coffee", "tea", "matcha", "snack", "snacks", "chips", "cookie", "cookies", "chocolate", "candy", "sauce", "hot sauce", "chili oil",
      "olive oil", "oil", "spice", "seasoning", "cereal", "granola", "bar", "bars", "jerky", "soda", "sparkling", "water", "juice",
      "drink", "beverage", "can", "cans", "energy drink", "kombucha", "broth", "pasta", "noodles", "honey", "jam", "nut butter", "fish",
      "tinned", "flavor", "flavour", "variety pack"],
     ["deathwishcoffee.com", "liquiddeath.com", "drinkolipop.com", "magicspoon.com", "omsom.com", "eatfishwife.com", "graza.co",
      "drinkpoppi.com", "flybyjing.com", "brightland.co", "kettleandfire.com", "partakefoods.com"],
     "Shopify blog examples of food and beverage stores"),
    ("kids", "Kids / baby",
     ["baby", "babies", "infant", "newborn", "toddler", "kids", "kid", "children", "child", "toy", "toys", "onesie", "swaddle", "sleep sack", "crib", "stroller", "baby carrier", "baby bottle", "pacifier", "teether", "nursery", "bib", "diaper", "play kit",
      "playmat", "blocks", "puzzle", "stuffed", "plush", "boys", "girls", "youth"],
     ["lovevery.com", "kytebaby.com", "freshlypicked.com", "primary.com", "littleunicorn.com", "nuggetcomfort.com", "snugglemeorganic.com",
      "sollybaby.com", "tenlittle.com", "newtonbaby.com", "ergobaby.com", "copperpearl.com"],
     "Shopify blog examples of baby and kids stores"),
    ("pets", "Pets",
     ["dog", "dogs", "cat", "cats", "pet", "pets", "puppy", "kitten", "leash", "harness", "collar", "litter", "treat", "treats", "chew",
      "chews", "kibble", "food bowl", "bed", "crate", "toy", "poop bags", "grooming", "flea", "paw", "fur", "catnip"],
     ["wildone.com", "fablepets.com", "maxbone.com", "pupford.com", "earthrated.com", "zestypaws.com", "petlabco.com", "ruffwear.com",
      "kurgo.com", "honestpaws.com", "rifruf.com", "pawz.com"],
     "Shopify blog examples of pet stores"),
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
LUXURY_MEDIAN = 200          # median card price, in USD / CAD / AUD / EUR / GBP / NZD / CHF (no conversion: rough, stated in the output)
BUDGET_MEDIAN = 35
SINGLE_MAX_PRODUCTS = 10     # needs a product count from the store's own all-products page
BIG_MIN_PRODUCTS = 250
PRICE_CURRENCIES = ("USD", "CAD", "AUD", "EUR", "GBP", "NZD", "CHF", None)
MATCH_SHARE = 0.4            # at least 40% of the product cards must be on-category ...
MATCH_MIN = 3                # ... and at least 3 of them (or all of them when only 1-2 cards show)
MIN_CARDS = 3                # fewer product cards than this on the homepage -> also read one collection page

# ---------------- where candidate stores come from ----------------
THEME_SITEMAP = "https://themes.shopify.com/sitemap_theme_en.xml"   # theme + preset pages (filtered /themes? listings are robots-blocked)
THEME_PRESETS_MAX = 260                                             # preset pages read (1 every 5 s on themes.shopify.com)
SHOPIFY_SITEMAPS = ["https://www.shopify.com/sitemap.xml"]          # Shopify's own "examples of ... stores" blog posts
BLOG_WORDS = ["examples", "example", "stores", "store", "websites", "brands", "inspiration", "best"]

# ---------------- colour research ----------------
SITES = [
    {"name": "Baymard Institute", "host": "baymard.com", "sitemaps": ["https://baymard.com/sitemap.xml"], "path": r"^/blog/",
     "listing": ["https://baymard.com/blog"]},
    {"name": "Nielsen Norman Group", "host": "nngroup.com", "sitemaps": ["https://www.nngroup.com/sitemap.xml"], "path": r"^/articles/",
     "listing": ["https://www.nngroup.com/articles/"]},
]
COLOUR_URL_WORDS = ["color", "colour", "contrast", "swatch", "button", "call-to-action", "cta"]
COLOUR_PAGES_PER_SITE = 4
SEED_READS = [
    ["https://webaim.org/articles/contrast/", "https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html"],
    ["https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html", "https://webaim.org/projects/million/"],
]
SEARCHES = [
    "button color A/B test conversion results",
    "red vs green button test myth evidence",
    "color psychology marketing myth research evidence",
    "colour and brand personality study Labrecque Milne",
    "checkout trust design color study",
    "call to action button contrast conversion test",
]

PROVEN_HOSTS = ("baymard.com", "nngroup.com", "thinkwithgoogle.com", "web.dev", "developers.google.com", "w3.org", "webaim.org",
                "developer.apple.com", "m3.material.io", "material.io", "shopify.com", "shopify.dev", "help.shopify.com", "httparchive.org",
                "almanac.httparchive.org", "nielsen.com", "kantar.com", "ipsos.com", "pewresearch.org", "yougov.com", "statista.com",
                "gartner.com", "forrester.com", "mckinsey.com", "hbr.org", "sciencedirect.com", "springer.com", "link.springer.com",
                "nature.com", "arxiv.org", "ssrn.com", "jstor.org", "tandfonline.com", "wiley.com", "onlinelibrary.wiley.com",
                "sagepub.com", "journals.sagepub.com", "apa.org", "blog.google", "support.google.com")

TAVILY_PER_DAY = 15
