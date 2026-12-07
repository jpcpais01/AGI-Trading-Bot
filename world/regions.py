"""26 regions: neighbours with similar societies, keyed by ISO3.

Built from the UN M49 subregions, then split where a subregion joined very different societies (the Gulf
monarchies and Yemen; Japan and North Korea; Australia and the Pacific islands; Poland and Russia), so that a
region's average describes its members. Israel sits with Southern Europe, Türkiye with the Balkans.
"""
from __future__ import annotations

REGIONS: dict[str, list[str]] = {
    "North America": ["USA", "CAN", "BMU", "GRL"],
    "Mexico & Central America": ["MEX", "GTM", "BLZ", "SLV", "HND", "NIC", "CRI", "PAN"],
    "Caribbean": ["CUB", "DOM", "HTI", "JAM", "TTO", "BHS", "BRB", "LCA", "VCT", "GRD", "ATG", "DMA", "KNA", "PRI",
                  "ABW", "CUW", "SXM", "MAF", "TCA", "VGB", "VIR", "CYM"],
    "Andes & north of South America": ["COL", "VEN", "ECU", "PER", "BOL", "GUY", "SUR"],
    "Brazil & Southern Cone": ["BRA", "ARG", "CHL", "URY", "PRY"],
    "Western Europe": ["AUT", "BEL", "FRA", "DEU", "LIE", "LUX", "MCO", "NLD", "CHE", "GBR", "IRL", "IMN", "CHI"],
    "Nordics": ["DNK", "FIN", "ISL", "NOR", "SWE", "FRO"],
    "Southern Europe & Israel": ["ITA", "ESP", "PRT", "GRC", "MLT", "CYP", "AND", "SMR", "GIB", "ISR"],
    "Central Europe & Baltics": ["POL", "CZE", "SVK", "HUN", "SVN", "HRV", "ROU", "BGR", "EST", "LVA", "LTU"],
    "Balkans & Türkiye": ["ALB", "BIH", "MNE", "MKD", "SRB", "XKX", "TUR"],
    "Russia & Eastern Europe": ["RUS", "BLR", "UKR", "MDA"],
    "Caucasus & Central Asia": ["ARM", "AZE", "GEO", "KAZ", "KGZ", "TJK", "TKM", "UZB"],
    "Gulf states": ["SAU", "ARE", "QAT", "KWT", "BHR", "OMN"],
    "Middle East": ["IRN", "IRQ", "SYR", "LBN", "JOR", "PSE", "YEM"],
    "North Africa": ["EGY", "LBY", "TUN", "DZA", "MAR"],
    "Sahel & Horn of Africa": ["MRT", "MLI", "BFA", "NER", "TCD", "SDN", "SSD", "ERI", "ETH", "DJI", "SOM"],
    "West Africa": ["SEN", "GMB", "GNB", "GIN", "SLE", "LBR", "CIV", "GHA", "TGO", "BEN", "NGA", "CPV"],
    "Central Africa": ["CMR", "CAF", "COG", "COD", "GAB", "GNQ", "STP", "AGO"],
    "East Africa": ["KEN", "UGA", "TZA", "RWA", "BDI", "MWI", "MOZ", "MDG", "COM", "SYC", "MUS", "ZMB", "ZWE"],
    "Southern Africa": ["ZAF", "BWA", "NAM", "LSO", "SWZ"],
    "South Asia": ["AFG", "BGD", "BTN", "IND", "MDV", "NPL", "PAK", "LKA"],
    "China, Mongolia & N. Korea": ["CHN", "MNG", "PRK"],
    "Advanced East Asia": ["JPN", "KOR", "TWN", "HKG", "MAC", "SGP"],
    "Southeast Asia": ["BRN", "KHM", "IDN", "LAO", "MYS", "MMR", "PHL", "THA", "TLS", "VNM"],
    "Australia & New Zealand": ["AUS", "NZL"],
    "Pacific Islands": ["PNG", "FJI", "SLB", "VUT", "NCL", "PYF", "WSM", "TON", "KIR", "FSM", "MHL", "PLW", "NRU",
                        "TUV", "GUM", "MNP", "ASM"],
}

REGION_OF = {iso: r for r, isos in REGIONS.items() for iso in isos}
REGION_NAMES = list(REGIONS)
WORLD = "World"

# Short codes used in compact JSON and the page (a namespace of their own, apart from the ISO3 codes).
REGION_CODE = {
    "North America": "NAM", "Mexico & Central America": "MCA", "Caribbean": "CAR",
    "Andes & north of South America": "AND", "Brazil & Southern Cone": "BSC", "Western Europe": "WEU",
    "Nordics": "NRD", "Southern Europe & Israel": "SEU", "Central Europe & Baltics": "CEU",
    "Balkans & Türkiye": "BKT", "Russia & Eastern Europe": "REE", "Caucasus & Central Asia": "CAS",
    "Gulf states": "GLF", "Middle East": "MEA", "North Africa": "NAF", "Sahel & Horn of Africa": "SHA",
    "West Africa": "WAF", "Central Africa": "CAF", "East Africa": "EAF", "Southern Africa": "SAF",
    "South Asia": "SAS", "China, Mongolia & N. Korea": "CHM", "Advanced East Asia": "AEA",
    "Southeast Asia": "SEA", "Australia & New Zealand": "ANZ", "Pacific Islands": "PAC", WORLD: "WLD",
}
