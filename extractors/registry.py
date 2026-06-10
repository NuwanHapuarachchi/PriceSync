from extractors import amazon, bestbuy, generic, mouser, newegg

EXTRACTORS = {
    "newegg.com": newegg.extract,
    "amazon.com": amazon.extract,
    "bestbuy.com": bestbuy.extract,
    "mouser.com": mouser.extract,
}


def get_extractor(domain: str):
    return EXTRACTORS.get(domain, generic.extract)
