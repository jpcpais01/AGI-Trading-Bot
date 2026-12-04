"""17 regions (UN M49 subregions, merged where a subregion is too small to stand alone), keyed by ISO3."""
from __future__ import annotations

REGIONS: dict[str, list[str]] = {
    "North America": ["USA", "CAN", "BMU", "GRL"],
    "Central America & Caribbean": [
        "MEX", "GTM", "BLZ", "SLV", "HND", "NIC", "CRI", "PAN", "CUB", "DOM", "HTI", "JAM", "TTO", "BHS", "BRB",
        "LCA", "VCT", "GRD", "ATG", "DMA", "KNA", "PRI", "ABW", "CUW", "SXM", "MAF", "TCA", "VGB", "VIR", "CYM"],
    "South America": ["ARG", "BOL", "BRA", "CHL", "COL", "ECU", "GUY", "PRY", "PER", "SUR", "URY", "VEN"],
    "Northern Europe": ["DNK", "EST", "FIN", "ISL", "IRL", "LVA", "LTU", "NOR", "SWE", "GBR", "FRO", "IMN", "CHI"],
    "Western Europe": ["AUT", "BEL", "FRA", "DEU", "LIE", "LUX", "MCO", "NLD", "CHE"],
    "Southern Europe": ["ALB", "AND", "BIH", "HRV", "GRC", "ITA", "MLT", "MNE", "MKD", "PRT", "SMR", "SRB", "SVN",
                        "ESP", "XKX", "GIB", "CYP"],
    "Eastern Europe": ["BLR", "BGR", "CZE", "HUN", "MDA", "POL", "ROU", "RUS", "SVK", "UKR"],
    "Central Asia & Caucasus": ["KAZ", "KGZ", "TJK", "TKM", "UZB", "ARM", "AZE", "GEO"],
    "Middle East": ["TUR", "IRN", "IRQ", "SYR", "LBN", "ISR", "PSE", "JOR", "SAU", "YEM", "OMN", "ARE", "QAT", "BHR",
                    "KWT"],
    "North Africa": ["EGY", "LBY", "TUN", "DZA", "MAR", "SDN"],
    "West Africa": ["BEN", "BFA", "CPV", "CIV", "GMB", "GHA", "GIN", "GNB", "LBR", "MLI", "MRT", "NER", "NGA", "SEN",
                    "SLE", "TGO"],
    "East Africa": ["BDI", "COM", "DJI", "ERI", "ETH", "KEN", "MDG", "MWI", "MUS", "MOZ", "RWA", "SYC", "SOM", "SSD",
                    "TZA", "UGA", "ZMB", "ZWE"],
    "Central & Southern Africa": ["AGO", "CMR", "CAF", "TCD", "COG", "COD", "GNQ", "GAB", "STP", "BWA", "SWZ", "LSO",
                                  "NAM", "ZAF"],
    "South Asia": ["AFG", "BGD", "BTN", "IND", "MDV", "NPL", "PAK", "LKA"],
    "East Asia": ["CHN", "HKG", "MAC", "JPN", "KOR", "PRK", "MNG", "TWN"],
    "Southeast Asia": ["BRN", "KHM", "IDN", "LAO", "MYS", "MMR", "PHL", "SGP", "THA", "TLS", "VNM"],
    "Oceania": ["AUS", "NZL", "PNG", "FJI", "SLB", "VUT", "NCL", "PYF", "WSM", "TON", "KIR", "FSM", "MHL", "PLW",
                "NRU", "TUV", "GUM", "MNP", "ASM"],
}

REGION_OF = {iso: r for r, isos in REGIONS.items() for iso in isos}
REGION_NAMES = list(REGIONS)
WORLD = "World"

# Short codes used in compact JSON and the page.
REGION_CODE = {
    "North America": "NAM", "Central America & Caribbean": "CAC", "South America": "SAM",
    "Northern Europe": "NEU", "Western Europe": "WEU", "Southern Europe": "SEU", "Eastern Europe": "EEU",
    "Central Asia & Caucasus": "CAS", "Middle East": "MEA", "North Africa": "NAF", "West Africa": "WAF",
    "East Africa": "EAF", "Central & Southern Africa": "CSA", "South Asia": "SAS", "East Asia": "EAS",
    "Southeast Asia": "SEA", "Oceania": "OCE", WORLD: "WLD",
}
