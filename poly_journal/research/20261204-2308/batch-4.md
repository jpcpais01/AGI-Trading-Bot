# Blind market sheets, batch 4 of 5

Questions, rules and dates only. Prices are sealed until the reveal.

## 1. Jensen Huang announced resignation or removal again by December 31, 2026?

- id 7287077 · lane tech · created 2026-11-23 · resolves 2027-01-01 (27.2 days)
- event: Jensen Huang out as NVIDIA CEO again by...?
- the event's other outcomes: December 31, 2027, June 30, 2027, March 31, 2027
- resolution source: https://nvidianews.nvidia.com

Rules:

On November 23, 2026, NVIDIA announced that its Board of Directors had reinstated Jensen Huang as President, Chief Executive Officer, and a member of the Board, effective immediately.

This market will resolve to “Yes” if Jensen Huang’s departure through resignation or removal as CEO of NVIDIA is officially announced between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to “No”.

Announcements made before this market’s creation, including NVIDIA’s November 12, 2026 announcement of Jensen Huang’s resignation, will not qualify.

The departure will be considered to be announced when Jensen Huang, NVIDIA, or their authorized representatives publicly and definitively announce that Huang has resigned or been removed, or will resign or be removed, as CEO of NVIDIA. Such an announcement will qualify regardless of when the specified person formally leaves the position; resignation includes retiring or stepping down as CEO, including to take another role at NVIDIA, and removal includes dismissal or termination by NVIDIA’s Board of Directors.

Only announcements which are framed as announcing a departure through resignation or removal intended to be effective within 18 months of the date of the announcement will qualify (e.g., neither “I will leave office in 2 years,” nor “I will not be in office forever,” would qualify).

Announcements of temporary leaves of absence, dated suspensions, indefinite suspensions, administrative leaves, or other temporary changes to the specified person’s duties in the specified position do not qualify.

The following do not qualify as public and definitive announcements: statements that the specified person is considering or open to departing; conditional statements that the specified person will depart only if certain conditions are met; the announcement of an offer of resignation that requires acceptance and remains pending or has been refused; media reports that the specified person plans to depart; statements made in sarcasm or jest; and statements by persons other than the specified person, the relevant authority governing the specified position, or their respective authorized representatives.

If the specified person holds the specified position on a predefined term with a scheduled end date, only announcements that they will depart the position prior to the scheduled end of their term qualify.

If the specified person formally ceases to hold the specified position before the end of their scheduled term through such a departure without a qualifying announcement, the market will resolve to “Yes” if a qualifying resignation or removal occurs by the specified date, 11:59 PM ET. If the specified person ceases to hold the specified position by any other means, this market will resolve to “No”.

The primary resolution sources for this market will be official information from Jensen Huang and NVIDIA; however, a consensus of credible reporting may also be used.

## 2. Will the highest temperature in Helsinki be 5°C on December 6?

- id 7570822 · lane weather · created 2026-12-04 · resolves 2026-12-06 (1.5 days)
- event: Highest temperature in Helsinki on December 6?
- the event's other outcomes: 0°C or below, 1°C, 2°C, 3°C, 4°C, 6°C, 7°C, 8°C, 9°C, 10°C or higher
- resolution source: https://aviationweather.gov/api/data/metar?ids=EFHK&format=raw&date=2026-12-07T01:00:00Z&hours=30

Rules:

This market will resolve to the temperature range that contains the highest temperature reported at Helsinki Vantaa Airport (EFHK) on 6 Dec '26.

The qualifying value is the highest temperature reported in the hourly temperature remark of any routine (METAR) observation for Helsinki Vantaa Airport (EFHK) on that date, in tenths of a degree Celsius as reported. A report whose line begins with SPECI is a special observation and does not count. Every other report is routine, including one issued off the nominal hour and one that carries no METAR or SPECI label.

For How to Read the METAR Report, see: https://polymarket-upload.s3.us-east-2.amazonaws.com/market_products/Weather/How+to+Read+the+METAR+Report.pdf

The hourly temperature remark is the group beginning with the letter T followed by exactly eight digits. After the T, one digit for sign (0 positive, 1 negative) and three for tenths of a degree Celsius give the temperature; the following four are the dew point and are not used. T01390133 is 13.9°C; T10171022 is −1.7°C.

If a routine observation does not carry the hourly temperature remark, the temperature group in the body of that observation governs for that observation, in whole degrees Celsius as reported. It appears as temperature and dew point separated by a slash, with M marking a negative value: 18/12 is 18°C; M11/M17 is −11°C. An observation that reports no temperature in either place is disregarded.

Each market in this event states its range in whole degrees Celsius. The qualifying value is rounded to the nearest whole degree, with a value ending in exactly half rounded up to the next higher whole degree, and that whole Celsius value determines which range contains it. For example, 13.9°C counts as 14°C; 17.4°C counts as 17°C; 16.5°C counts as 17°C; −1.7°C counts as −2°C; −8.5°C counts as −8°C.

An observation counts if its time stamp, converted to the station's local time (including any daylight-saving shift in effect), falls on the observation date.

This market will resolve at the issuance of the first METAR observation for the station on the day following the observation date or by 11:59 PM ET on the day following the observation date, whichever comes first. Resolution is determined from the observations the resolution source shows for the observation date.

In the event that the Aviation Weather Center has published no routine observation reporting a temperature for the observation date by 11:59 PM ET on the day following the observation date, the Weather Underground Daily Observations table will be used as the resolution source. In the event that neither source has published data sufficient to determine a temperature for the observation date by 11:59 PM ET on the day following the observation date, this market will resolve to the lowest bracket.

The report the resolution source shows for a given observation time is the one that counts, whether or not it is marked as a correction (COR). Changes to observations within this market's timeframe will be considered until the first datapoint for the following date has been published, after which any alterations will not be considered. Where the first routine observation for the following date is published before that deadline, resolution is determined from a read taken after it. Where it is not, resolution is determined from a read taken at that deadline.

In the case that the Resolution Source publishes data, sufficient to settle a Market, that is clearly erroneous and the result of technical or operational error, or of unauthorized interference with the Resolution Source or its data, the Market may remain open for a period of up to seven (7) calendar days (ET) from the time of the original release, in anticipation of a correction by the Resolution Source. If the Resolution Source publishes a corrected value within that period, that value will be eligible for resolution. If no corrected value is published within that period, Polymarket will issue a Clarification to determine whether the originally published value may be eligible for resolution, or whether other action is required to preserve the orderly functioning of the Market.

The resolution source for this market will be the routine observations for Helsinki Vantaa Airport (EFHK) published here:
https://aviationweather.gov/api/data/metar?ids=EFHK&format=raw&date=2026-12-07T01:00:00Z&hours=30

## 3. Will 5-6 SpaceX Starship launches successfully reach Space in 2026?

- id 916716 · lane tech · created 2025-12-11 · resolves 2027-01-01 (27.2 days)
- event: How many SpaceX Starship launches reach space in 2026?
- the event's other outcomes: 7-8, 9-10, 11-12, 13-14, 15-16, <5, >16

Rules:

This market will resolve according to the number of SpaceX Starship launches successfully reaching an altitude of 62 miles above sea level between January 1, 2026, and December 31, 2026, 11:59 PM ET. Otherwise, this market will resolve to "No".

A successful launch is defined as the Starship taking off from its launchpad and reaching a minimum altitude of 62 miles above sea level. Any subsequent anomaly (e.g., an explosion) after the vehicle reaches 62 miles will have no bearing on the outcome.

The primary resolution source for this market will be SpaceX’s official video feed of the launches (e.g., via SpaceX YouTube Channel), as well as secondary video feeds or written reports if necessary. However, a consensus of credible reporting may also be used.

## 4. Congress holds AI or quantum encryption hearing by January 31, 2027?

- id 7562199 · lane politics · created 2026-12-03 · resolves 2027-02-01 (58.2 days)
- event: Congress holds AI or quantum encryption hearing by...?
- the event's other outcomes: February 28, 2027, March 31, 2027

Rules:

This market will resolve to "Yes" if a committee or subcommittee of the U.S. Senate or House of Representatives holds a qualifying hearing on encryption and artificial intelligence or quantum computing between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to "No".

A hearing will qualify if, and only if, its official title, or a single official hearing notice or announcement by the committee issued before the hearing convenes, refers to post-quantum cryptography, or refers to both encryption or cryptography and quantum computing or artificial intelligence in the same title or the same sentence. The reference must describe the subject of the hearing; mentions only in witness names, titles, or affiliations will not count. The official title is the title given in the committee’s hearing notice or on its website when the hearing convenes; titles in later printed hearing records will not count. The hearing does not need to be described as concerning a threat. Testimony, questions, and press releases or summaries issued after the hearing convenes will not qualify on their own.

The following wording will count: for post-quantum cryptography, also "PQC" and "quantum-resistant" or "quantum-safe" cryptography or encryption; for encryption or cryptography, also "encrypted", "decryption", and "cryptographic"; for quantum computing, also "quantum computers", "quantum technology", and "quantum information science"; and for artificial intelligence, also "AI" and "machine learning". "Quantum" used on its own will count if it refers to quantum computing or quantum technology. References only to cryptocurrency or crypto assets (e.g. "crypto", "cryptocurrency" or "digital assets") will not count as references to encryption or cryptography.

Hearings of joint committees of Congress, joint hearings of more than one committee, and field hearings will qualify. Open and closed hearings will qualify if the committee designates them as hearings, for example in its hearing notice or on its official website or schedule. Briefings, roundtables, markups, and meetings not designated as hearings will not qualify. The hearing must convene within the timeframe, and official information from Congress or the committee showing that it convened (e.g. the committee’s hearing page or webcast, the Congressional Record, or the Daily Digest) must be published by the specified date, 11:59 PM ET. Hearings that are only scheduled or are postponed will not qualify.

The resolution source for this market will be official information from the U.S. Senate, the U.S. House of Representatives, and their committees; credible reporting may be used to confirm that such information was published.

## 5. Will Jensen Huang be arrested by December 31, 2026?

- id 6977084 · lane politics · created 2026-11-12 · resolves 2027-01-01 (27.2 days)
- event: Jensen Huang arrested by...?

Rules:

This market will resolve to “Yes” if Jensen Huang, co-founder of NVIDIA, is arrested between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to “No”.

A qualifying arrest occurs when Huang is taken into physical custody by law enforcement authorities in any jurisdiction, voluntarily or involuntarily, and at least one of the following is true:

(i) he is criminally booked or processed;
(ii) he is taken into custody in response to a criminal arrest warrant, criminal charge, indictment, or equivalent criminal charging instrument;
(iii) he is held for arraignment, bail, extradition, or other criminal court proceedings other than as a witness; or
(iv) he is transported to a police station or equivalent criminal law enforcement center.

The issuance of an arrest warrant, being named in an indictment, or being charged without being taken into physical custody will not qualify. The following will not qualify on their own: brief detention, being interviewed or questioned, being searched, house arrest, electronic monitoring, protective custody, witness protection, or medical holds.

Release on bail, recognizance, bond, dismissal of charges, withdrawal of charges, acquittal, pardon, or any other post-arrest development will not affect resolution once a qualifying arrest has occurred.

The primary resolution source for this market will be official information from the arresting government and law enforcement; however, a consensus of credible reporting may also be used.

## 6. Iran full airspace closure by December 31?

- id 3128768 · lane geopolitics · created 2026-07-27 · resolves 2027-01-01 (27.2 days)
- event: Iran full airspace closure by...?
- the event's other outcomes: December 15, 2026
- resolution source: https://www.iranintl.com/en/202602289115

Rules:

This market will resolve to “Yes” if Iran initiates a general closure of its airspace, that is not solely due to weather conditions, between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to “No”.

A “general closure” refers to a cancellation or suspension of aviation which is generally applicable to all commercial flights transiting Iranian airspace (“Tehran FIR”). A qualifying closure must apply generally to all of Iran or the Tehran FIR; limited cancellations, delays, or partial closures will not qualify. A closure which applies generally to commercial aviation across Iranian airspace, with limited exceptions for certain categories of flights, however, will qualify (e.g. exceptions for certain flights pre-approved by the Iranian Civil Aviation Authority may be permitted).

Qualifying previous examples include the February 28, 2026 total closure of Iranian airspace (https://www.iranintl.com/en/202602289115) and the January 2026 total closure of Iranian airspace except to international flights with express governmental permission (https://www.reuters.com/world/middle-east/iran-shuts-airspace-most-flights-flightradar24-says-2026-01-14/). Non-qualifying examples include the January 27, 2026 partial closure of Iranian airspace around the Strait of Hormuz (https://www.aa.com.tr/en/middle-east/iran-issues-airspace-notice-for-military-drills-near-strait-of-hormuz/3812508), the April 2024 closure of Iran’s western airspace (https://www.reuters.com/world/middle-east/iranian-airports-cancel-flights-until-monday-morning-2024-04-14/), and the January 25 - April 25, 2026 VFR (Visual Flight Rules) flights suspension which did not broadly close commercial aviation in Iran (https://www.intellinews.com/iran-suspends-general-aviation-and-vfr-flights-in-new-airspace-directive-421997/).

Warnings, No-Fly-Zones, or other flight restrictions imposed by airlines or countries other than Iran will not be sufficient for a “Yes” resolution.

Airspace closures which occur solely due to weather conditions, earthquakes, or volcanic eruptions, will not qualify.

The primary resolution sources for this market will be official information from Iranian aviation authorities and a consensus of credible reporting.

Clarifications:

- {'adapterAddress': '0x65070BE91477460D8A7AeEb94ef92fe056C2f2A7', 'clearBook': False, 'content': 'The prior clarification issued at 3 PM ET on October 8 was issued in error. Trading fees have not been activated as of the time of this clarification.', 'createdAt': '2026-10-08T20:09:05.126746Z', 'eventId': 634802, 'id': 29224, 'marketId': 3128768, 'notifyDiscord': True, 'questionId': '0x26fe70b78ac78f7d0fb0acb10b03980724ff931872d9fd0ba11cba843aeb2269', 'queuedAt': '2026-10-08T20:09:26.825738Z', 'scheduledFor': '2026-10-08T20:04:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0xd1c72b23e054d0a557939a3f97b1e5b3a260112ffd8117cc419e07eae44b0823', 'txTimestamp': '2026-10-08T20:12:08.894157Z'}

## 7. Will Dust II be the most played map at PGL Major Singapore 2026?

- id 7323575 · lane esports · created 2026-11-24 · resolves 2027-01-13 (39.2 days)
- event: PGL Major Singapore 2026: Most Played Map
- the event's other outcomes: Ancient, Anubis, Cache, Inferno, Mirage, Nuke
- resolution source: https://www.hltv.org

Rules:

This market will resolve according to which map is played the most times across all official matches of the PGL Major Singapore 2026, currently scheduled for November 24 to December 13, 2026.

The Active Duty map pool for the PGL Major Singapore 2026 consists of Ancient, Anubis, Cache, Dust II (also known as Dust2), Inferno, Mirage, and Nuke. Every completed map in every official match of the event (Stage 1, Stage 2, Stage 3, and the Playoffs) counts once, regardless of its result or whether it went to overtime. Maps played in qualifiers held before Stage 1 do not count. Maps that are forfeited or awarded without being played do not count. Maps that are started but not completed (e.g., abandoned and not replayed) do not count. A map that is restarted or remade counts only once.

If two or more maps are tied for the most plays, this market will resolve to the map whose name comes first alphabetically. If the map played the most times is not listed in this market (e.g., due to a map pool change), this market will resolve to "Other".

If the PGL Major Singapore 2026 is canceled or postponed such that it has not concluded by January 12, 2027, 11:59 PM ET, this market will resolve to "Other".

The primary resolution source for this market will be the official match pages, map veto records, and map statistics on HLTV (https://www.hltv.org); however, a consensus of credible reporting may also be used.

## 8. Will Spider-Man: Brand New Day be the top grossing movie of 2026?

- id 678414 · lane culture · created 2025-11-12 · resolves 2027-01-08 (34.2 days)
- event: Highest grossing movie in 2026?
- the event's other outcomes: Avengers: Doomsday, Backrooms, Dune: Messiah, Hoppers, Jumanji 3, Michael, Minions & Monsters, Obsession, Project Hail Mary, Scream 7, Star Wars: The Mandalorian and Grogu, The Devil Wears Prada 2, The Hunger Games: Sunrise on the Reaping, The Odyssey, The Super Mario Galaxy Movie, Toy Story 5, Wicked: For Good, Wuthering Heights
- resolution source: https://www.boxofficemojo.com/year/2026/?grossesOption=calendarGrosses

Rules:

This market will resolve according to the title of the film with the highest 2026 gross according to the "Gross" column on https://www.boxofficemojo.com/year/2026/?grossesOption=calendarGrosses once data for December 31 is made available. 

Note: This market is about the movie's domestic calendar gross in 2026 - dates outside of 2026 will not count toward this movie's gross.

In the event of an exact tie the film that comes first alphabetically will be considered the winner.

If there is no final data available by January 7, 2027, 11:59 PM ET, another credible resolution source will be chosen.

## 9. Will Trump pardon Jensen Huang before 2027?

- id 6992277 · lane politics · created 2026-11-12 · resolves 2027-01-01 (27.2 days)
- event: Who will Trump pardon before 2027?
- the event's other outcomes: Alice Huang, Andrew Tate, Antoine Massey, Bob Menendez, Daniel Penny, Derek Chauvin, Diddy, Do Kwon, Donald Brodie, Edward Snowden, Elizabeth Holmes, Elon Musk, Eric Adams, Ghislaine Maxwell, Himself, Howard Lutnick, Hunter Biden, Joe Exotic, Julian Assange, Keonne Rodriguez, Martin Shkreli, Matt Gaetz, Nicolas Maduro, Roger Stone, Roger Ver, Ryan Salame, Sam Bankman-Fried, Stefan Brodie, Steve Bannon, Young Thug

Rules:

This market will resolve to "Yes" if the listed individual receives a presidential pardon, commutation, or reprieve from Donald Trump between November 12, 2026 and December 31, 2026, 11:59 PM ET. Otherwise, this market will resolve to "No".

The primary resolution source for whether the individual is pardoned or not will be official information from the US government, however a consensus of credible reporting will also be used.

## 10. Will Germany GDP growth in Q4 2026 be between 1.6% and 1.8%?

- id 7105278 · lane finance · created 2026-11-16 · resolves 2027-01-31 (57.2 days)
- event: Germany GDP growth in Q4 2026?
- the event's other outcomes: 0.7-0.9%, 1.0-1.2%, 1.3-1.5%, 1.9%+, ≤0.6%
- resolution source: https://www.destatis.de/EN/Themes/Economy/National-Accounts-Domestic-Product/_node.html

Rules:

This market will resolve according to the German GDP growth rate (% change) on the same quarter a year earlier, price adjusted, as reported in the first release of the Destatis Gross Domestic Product press release for Q4 of 2026, expected to be released on January 29, 2027.

The GDP release will be made available here: https://www.destatis.de/EN/Themes/Economy/National-Accounts-Domestic-Product/_node.html

If the reported value falls exactly between two brackets, then this market will resolve to the higher range bracket.

If no data for the specified quarter is released by the date the next quarter's data is scheduled to be released, this market will resolve based on data from the last available quarter.

The resolution source for this market reports GDP growth rates to only one decimal point (e.g. 0.3%). Thus, this is the level of precision that will be used when resolving the market.

Note: data from the initial release of the referenced GDP report is what will be used to resolve this market. Data may be revised during the following quarter, or as a part of the next estimate's publication; however, any revisions to GDP report data made after the initial release of the specified report will not be considered for this market's resolution.
