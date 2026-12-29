"""Which sectors and industries each committee oversees. A judgement call, kept in one place."""

OVERSIGHT: dict[str, set[str]] = {
    "HSAG": {"Consumer Defensive", "Agricultural Inputs", "Farm & Heavy Construction Machinery"},
    "HSAS": {"Aerospace & Defense"},
    "HSBA": {"Financial Services", "Real Estate"},
    "HSIF": {"Energy", "Utilities", "Healthcare", "Communication Services"},
    "HSPW": {"Airlines", "Railroads", "Trucking", "Marine Shipping", "Airports & Air Services", "Engineering & Construction",
             "Integrated Freight & Logistics", "Infrastructure Operations"},
    "HSSY": {"Aerospace & Defense", "Semiconductors", "Scientific & Technical Instruments"},
    "HSII": {"Energy", "Basic Materials"},
    "HSHM": {"Aerospace & Defense", "Software - Infrastructure", "Security & Protection Services"},
    "HSWM": {"Healthcare", "Insurance - Life", "Healthcare Plans"},
    "HSVR": {"Medical Care Facilities", "Healthcare Plans"},
    "HLIG": {"Aerospace & Defense", "Software - Infrastructure"},
    "HSJU": {"Internet Content & Information", "Software - Infrastructure"},
    "SSAF": {"Consumer Defensive", "Agricultural Inputs", "Farm & Heavy Construction Machinery"},
    "SSAS": {"Aerospace & Defense"},
    "SSBK": {"Financial Services", "Real Estate"},
    "SSCM": {"Communication Services", "Airlines", "Railroads", "Semiconductors", "Auto Manufacturers"},
    "SSEG": {"Energy", "Utilities"},
    "SSEV": {"Utilities", "Waste Management", "Engineering & Construction"},
    "SSFI": {"Healthcare", "Insurance - Life"},
    "SSHR": {"Healthcare"},
    "SLIN": {"Aerospace & Defense", "Software - Infrastructure"},
}


def overlapping(committees: list[str], sector: str | None, industry: str | None) -> list[str]:
    return [c for c in committees if OVERSIGHT.get(c, set()) & {sector, industry}]
