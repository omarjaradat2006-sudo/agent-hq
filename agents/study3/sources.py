"""Round 3 starting points: what makes a product video ad SELL, and how an owner films and edits one on a phone.

Nothing here is trusted as a fact. Brands are search seeds only; an ad only counts for a category when the product itself
matches that category's keywords (code check, see study3.classify). Every link in the outputs must have appeared in a page
the study fetched or a search result it got.
"""

# id, label, product keywords (the code's category check), brand seeds (their own YouTube ads), filming-tutorial search
CATEGORIES = [
    ("sports", "Sports gear", ["gym", "fitness", "workout", "yoga", "running", "sport", "golf", "bike", "cycling", "training",
                               "dumbbell", "kettlebell", "weights", "massage gun", "percussion", "recovery", "fitness tracker", "wearable", "water bottle", "bottle", "racket", "ball", "hiking", "outdoor gear", "mat"],
     ["Hyperice", "Therabody", "REP Fitness", "Hydro Flask", "Manduka", "Bowflex", "Rogue Fitness", "Whoop"], "film fitness product video phone"),
    ("apparel", "Apparel", ["shirt", "t-shirt", "hoodie", "dress", "jeans", "apparel", "clothing", "leggings", "shoes", "sneakers", "jacket",
                            "underwear", "socks", "bra", "shorts", "pants", "sweater", "activewear", "boots", "swimwear"],
     ["Gymshark", "Bombas", "Skims", "Allbirds", "True Classic", "Cuts Clothing", "Vuori", "Uniqlo"], "film clothing product video phone"),
    ("beauty", "Beauty / skincare", ["skincare", "skin care", "serum", "makeup", "lipstick", "lip", "foundation", "moisturizer", "hair",
                                     "cosmetic", "sunscreen", "mascara", "beauty", "fragrance", "perfume", "cleanser", "blush", "nail", "shampoo"],
     ["Glossier", "Rare Beauty", "Fenty Beauty", "CeraVe", "The Ordinary", "Olaplex", "e.l.f. Cosmetics", "Medicube"], "film skincare product video phone"),
    ("supplements", "Supplements", ["supplement", "vitamin", "protein", "creatine", "collagen", "greens", "electrolyte", "gummies",
                                    "probiotic", "pre-workout", "preworkout", "magnesium", "capsule", "powder", "hydration"],
     ["AG1", "Ritual", "Liquid I.V.", "Ghost", "Bloom Nutrition", "Seed Health", "Momentous", "Olly"], "film supplement product video phone"),
    ("home", "Home", ["kitchen", "bedding", "sheets", "pan", "cookware", "furniture", "rug", "decor", "cleaning", "vacuum", "mattress",
                      "pillow", "candle", "towel", "blanket", "sofa", "lamp", "knife", "storage", "mop", "tumbler", "mug", "cup", "bottle"],
     ["Our Place", "Brooklinen", "Ruggable", "Caraway", "Purple", "Scrub Daddy", "Parachute", "Stanley"], "film home product video phone"),
    ("tech", "Tech / gadgets", ["phone", "case", "charger", "earbuds", "headphones", "camera", "gadget", "laptop", "smartwatch", "speaker",
                                "keyboard", "power bank", "drone", "cable", "tablet", "projector", "mouse", "magsafe", "wallet"],
     ["Anker", "Nomad", "Casetify", "Peak Design", "Insta360", "DJI", "Ugreen", "Belkin"], "film tech gadget product video phone"),
    ("jewelry", "Jewelry", ["necklace", "ring", "bracelet", "earring", "jewelry", "jewellery", "gold", "silver", "pendant", "chain",
                            "charm", "anklet", "diamond", "pearl"],
     ["Mejuri", "Pandora", "Kendra Scott", "Ana Luisa", "Pura Vida", "Gorjana", "Missoma", "Monica Vinader"], "film jewelry product video phone"),
    ("pets", "Pets", ["dog", "cat", "pet", "puppy", "kitten", "leash", "harness", "litter", "treat", "kibble", "collar", "chew", "fur"],
     ["Wild One", "BarkBox", "PetLab", "Zesty Paws", "The Farmer's Dog", "Furbo", "KONG", "Ollie"], "film pet product video phone"),
    ("food", "Food / drink", ["coffee", "snack", "drink", "soda", "tea", "chocolate", "sauce", "cereal", "juice", "beverage", "bar",
                              "candy", "energy drink", "sparkling water", "canned water", "olive oil", "chips", "cookie", "spice", "food"],
     ["Liquid Death", "Olipop", "Poppi", "Magic Spoon", "Death Wish Coffee", "Graza", "Celsius", "Siete"], "film food product video phone"),
]
ADS_PER_CATEGORY = 4            # evidence ads wanted per category (9 x 4 = 36) on top of the uncategorised ones; goal 40+ total
EXAMPLES_PER_CATEGORY = 3       # real brand ads per category for the filming kits

# ---------------- GAP 1: ads with evidence they sold ----------------
TT_SITEMAPS = ["https://ads.tiktok.com/business/sitemap/sitemap_index.xml", "https://ads.tiktok.com/sitemap/business/sitemap_index.xml"]
TT_HELP_SITEMAP = "https://ads.tiktok.com/sitemap/bhc/sitemap_index.xml"
TT_TOPADS_LIST = "https://ads.tiktok.com/business/creativecenter/inspiration/topads/pc/en"
TT_TOPADS_MAX = 60
EVIDENCE_YT = ["meta ad library winning ads breakdown", "ads running for months breakdown ecommerce", "tiktok creative center top ads analysis",
               "ecommerce ad case study results breakdown", "ugc ad that sold breakdown", "highest converting product video ad breakdown"]
CASE_SEARCHES = ["ecommerce brand video ad case study ROAS results", "TikTok ads success story ecommerce brand results",
                 "UGC video ad case study conversion rate increase"]
CASE_URL_WORDS = ["success-stor", "case-stud", "inspiration/", "/customer-stor", "/stories/"]

# ---------------- GAP 2: phone filming ----------------
FILM_YT = ["how to film product videos with iphone", "ugc filming tips phone", "product b-roll iphone tutorial",
           "how to film ugc ads at home", "phone product video lighting setup"]

# ---------------- GAP 3: editing phone clips ----------------
EDIT_YT = ["capcut edit product ad tutorial", "how to edit ugc ad captions hook", "tiktok ad editing tips cut timing"]
HELP_WORDS = {3: ["safe-zone", "safe zone", "creative-best-practice", "best-practices", "video-ad-spec", "ad-specifications", "creative-guide",
                  "caption", "sound", "music"],
              4: ["ai-generated", "aigc", "synthetic", "generative", "ai-content", "digital-avatar", "symphony"]}
EDIT_SEARCHES = ["Meta Reels ads safe zone text placement"]

# ---------------- GAP 4: AI footage vs real ----------------
AI_PAGES = ["https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content",
            "https://about.fb.com/news/2024/04/metas-approach-to-labeling-ai-generated-content-and-manipulated-media/"]
AI_SEARCHES = ["Meta AI info label ads policy generative AI", "TikTok AI-generated content label ads policy",
               "consumer trust AI generated ads survey", "AI generated video ads performance study"]
AI_YT = ["ai ugc ads vs real ugc results"]

# ---------------- GAP 5: pricing ----------------
PRICING_PAGES = [("Creatify", "https://creatify.ai/pricing"), ("Arcads", "https://www.arcads.ai/pricing"),
                 ("HeyGen", "https://www.heygen.com/pricing"), ("Higgsfield", "https://higgsfield.ai/pricing"),
                 ("Synthesia", "https://www.synthesia.io/pricing"), ("Captions", "https://www.captions.ai/pricing"),
                 ("MakeUGC", "https://www.makeugc.ai/pricing"), ("Billo (UGC marketplace)", "https://billo.app/pricing"),
                 ("Insense (UGC marketplace)", "https://insense.pro/pricing"), ("JoinBrands (UGC marketplace)", "https://joinbrands.com/pricing"),
                 ("Trend (UGC marketplace)", "https://www.trend.io/pricing"), ("Minisocial (UGC agency)", "https://www.minisocial.com/pricing")]
PRICING_SEARCHES = ["UGC creator rates per video report", "UGC video ad agency pricing packages", "AI UGC video ad tool pricing per video"]

# ---------------- research hosts whose own numbers count as PROVEN ----------------
# Big studies run by the publisher, and platforms reporting their own data. A page here citing someone else is not PROVEN.
PROVEN_HOSTS = ("baymard.com", "nngroup.com", "thinkwithgoogle.com", "nielsen.com", "nielseniq.com", "kantar.com", "ipsos.com",
                "pewresearch.org", "yougov.com", "edelman.com", "gettyimages.com", "statista.com", "emarketer.com", "gartner.com",
                "forrester.com", "mckinsey.com", "bcg.com", "deloitte.com", "pwc.com", "accenture.com", "hbr.org", "sciencedirect.com",
                "nature.com", "arxiv.org", "ssrn.com", "jstor.org", "ads.tiktok.com", "tiktok.com", "about.fb.com", "transparency.meta.com",
                "shopify.com", "blog.google", "support.google.com", "business.google.com")

TAVILY_PER_DAY = 15
