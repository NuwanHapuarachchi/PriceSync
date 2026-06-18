from extractors import amazon, bestbuy, generic, mouser, newegg, structured

EXTRACTORS = {
    "newegg.com": newegg.extract,
    "amazon.com": amazon.extract,
    "bestbuy.com": bestbuy.extract,
    "mouser.com": mouser.extract,
    # Sites without bespoke selectors use the shared schema.org JSON-LD / meta-tag
    # extractor. It returns a correct price or None (never a bare-number guess),
    # which is why these were previously showing wrong prices via generic.extract.
    "target.com": structured.extract,
    "walmart.com": structured.extract,
    "bhphotovideo.com": structured.extract,
    "adorama.com": structured.extract,
    "antonline.com": structured.extract,
    "mwave.com.au": structured.extract,
    "pccomponentes.com": structured.extract,
    "caseking.de": structured.extract,
}


def get_extractor(domain: str):
    return EXTRACTORS.get(domain, generic.extract)
