# Blind market sheets

Questions, rules and dates only. Prices are sealed until the reveal.

## 1. Netanyahu out by December 13, 2026?

- id 7472925 · lane geopolitics · created 2026-11-30 · resolves 2026-12-14 (8.6 days)
- event: Netanyahu out by...?
- the event's other outcomes: December 6, 2026, December 20, 2026, December 31, 2026, June 30, 2027, March 31, 2027

Rules:

This market will resolve to “Yes” if Benjamin Netanyahu ceases to be Prime Minister of Israel for any period of time between market creation and the specified date (ET). Otherwise, this market will resolve to “No”.

An announcement of Benjamin Netanyahu's resignation/removal before this market's end date will immediately resolve this market to "Yes", regardless of when the announced resignation/removal goes into effect.

The resolution source for this market will be official information from Benjamin Netanyahu and the government of Israel; however, a consensus of credible reporting may also be used.

## 2. Will Lula announce the nomination of an individual for Minister of the Supreme Federal Court of Brazil by December 31?

- id 2423671 · lane politics · created 2026-06-03 · resolves 2027-01-01 (26.5 days)
- event: Will Lula announce nomination of a Supreme Court minister by...?
- resolution source: https://www.gov.br/planalto

Rules:

This market will resolve to “Yes” if President Luiz Inácio Lula da Silva (Lula) nominates an individual for Minister (Ministro) of the Supreme Federal Court of Brazil (Supremo Tribunal Federal) by the listed date, 11:59 PM Brasilia time. Otherwise, this market will resolve to "No".

An announcement from Lula or the Office of the Presidency of the Republic of Brazil (Presidência da República) stating that Lula has nominated an individual for Minister of the Supreme Federal Court will suffice to resolve this market, regardless of whether a formal nomination actually occurred.

Qualifying announcements must explicitly present the relevant individual as the nominee for Minister of the Supreme Federal Court. Announcements of acting or interim appointments, announcements of intention to nominate an individual in the future, or announcements which merely reveal potential candidates will not qualify. Media reports, speculation, or other unofficial information will not qualify.

A formal presidential nomination of an individual to be Minister of the Supreme Federal Court will also suffice to resolve this market. Formal nominations are defined as the submission of a nomination message to the President of the Federal Senate (presidente do Senado Federal).

The primary resolution source for this market will be official information from the Presidency of the Republic of Brazil (https://www.gov.br/planalto), however a consensus of credible reporting may also be used.

## 3. Will the highest temperature in Helsinki be 5°C on December 6?

- id 7570822 · lane weather · created 2026-12-04 · resolves 2026-12-06 (0.9 days)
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

## 4. Will the highest temperature in Jeddah be 30°C on December 6?

- id 7570844 · lane weather · created 2026-12-04 · resolves 2026-12-06 (0.9 days)
- event: Highest temperature in Jeddah on December 6?
- the event's other outcomes: 25°C or below, 26°C, 27°C, 28°C, 29°C, 31°C, 32°C, 33°C, 34°C, 35°C or higher
- resolution source: https://aviationweather.gov/api/data/metar?ids=OEJN&format=raw&date=2026-12-07T00:00:00Z&hours=30

Rules:

This market will resolve to the temperature range that contains the highest temperature reported at King Abdulaziz International Airport (OEJN) on 6 Dec '26.

The qualifying value is the highest temperature reported in the hourly temperature remark of any routine (METAR) observation for King Abdulaziz International Airport (OEJN) on that date, in tenths of a degree Celsius as reported. A report whose line begins with SPECI is a special observation and does not count. Every other report is routine, including one issued off the nominal hour and one that carries no METAR or SPECI label.

For How to Read the METAR Report, see: https://polymarket-upload.s3.us-east-2.amazonaws.com/market_products/Weather/How+to+Read+the+METAR+Report.pdf

The hourly temperature remark is the group beginning with the letter T followed by exactly eight digits. After the T, one digit for sign (0 positive, 1 negative) and three for tenths of a degree Celsius give the temperature; the following four are the dew point and are not used. T01390133 is 13.9°C; T10171022 is −1.7°C.

If a routine observation does not carry the hourly temperature remark, the temperature group in the body of that observation governs for that observation, in whole degrees Celsius as reported. It appears as temperature and dew point separated by a slash, with M marking a negative value: 18/12 is 18°C; M11/M17 is −11°C. An observation that reports no temperature in either place is disregarded.

Each market in this event states its range in whole degrees Celsius. The qualifying value is rounded to the nearest whole degree, with a value ending in exactly half rounded up to the next higher whole degree, and that whole Celsius value determines which range contains it. For example, 13.9°C counts as 14°C; 17.4°C counts as 17°C; 16.5°C counts as 17°C; −1.7°C counts as −2°C; −8.5°C counts as −8°C.

An observation counts if its time stamp, converted to the station's local time (including any daylight-saving shift in effect), falls on the observation date.

This market will resolve at the issuance of the first METAR observation for the station on the day following the observation date or by 11:59 PM ET on the day following the observation date, whichever comes first. Resolution is determined from the observations the resolution source shows for the observation date.

In the event that the Aviation Weather Center has published no routine observation reporting a temperature for the observation date by 11:59 PM ET on the day following the observation date, the Weather Underground Daily Observations table will be used as the resolution source. In the event that neither source has published data sufficient to determine a temperature for the observation date by 11:59 PM ET on the day following the observation date, this market will resolve to the lowest bracket.

The report the resolution source shows for a given observation time is the one that counts, whether or not it is marked as a correction (COR). Changes to observations within this market's timeframe will be considered until the first datapoint for the following date has been published, after which any alterations will not be considered. Where the first routine observation for the following date is published before that deadline, resolution is determined from a read taken after it. Where it is not, resolution is determined from a read taken at that deadline.

In the case that the Resolution Source publishes data, sufficient to settle a Market, that is clearly erroneous and the result of technical or operational error, or of unauthorized interference with the Resolution Source or its data, the Market may remain open for a period of up to seven (7) calendar days (ET) from the time of the original release, in anticipation of a correction by the Resolution Source. If the Resolution Source publishes a corrected value within that period, that value will be eligible for resolution. If no corrected value is published within that period, Polymarket will issue a Clarification to determine whether the originally published value may be eligible for resolution, or whether other action is required to preserve the orderly functioning of the Market.

The resolution source for this market will be the routine observations for King Abdulaziz International Airport (OEJN) published here:
https://aviationweather.gov/api/data/metar?ids=OEJN&format=raw&date=2026-12-07T00:00:00Z&hours=30

## 5. Will UMich Consumer Sentiment be between 53.0 and 55.9 in December?

- id 7359730 · lane finance · created 2026-11-25 · resolves 2026-12-18 (12.7 days)
- event: University of Michigan Consumer Sentiment - December 2026
- the event's other outcomes: 44.0 to 46.9, 47.0 to 49.9, 50.0 to 52.9, 56.0 to 58.9, 59.0+, <44.0
- resolution source: https://www.sca.isr.umich.edu/

Rules:

This is a market about the University of Michigan Index of Consumer Sentiment (ICS) for December 2026, as reported by the University of Michigan Surveys of Consumers.

This market will resolve to the bracket containing the final University of Michigan Index of Consumer Sentiment for December 2026, as reported in the University of Michigan Surveys of Consumers final release.

The resolution source for this market will be the University of Michigan Surveys of Consumers home page (https://www.sca.isr.umich.edu/), which, upon the final release, displays a "Final Results for December 2026" table. The relevant figure is the December 2026 value in the "Index of Consumer Sentiment" row of that table. The final release is currently scheduled for December 18, 2026, at 10:00 AM ET. Resolution of this market will take place upon release of the aforementioned data. If the home page is unavailable, the December 2026 value in "Table 1: The Index of Consumer Sentiment" (https://data.sca.isr.umich.edu/data-archive/mine.php) may be used.

Note: This market resolves based only on the final results for the specified month; preliminary results will not be considered.

Note: The University of Michigan Index of Consumer Sentiment is reported to one decimal point (e.g., 44.8). Thus, this is the level of precision that will be used when resolving the market. A value displayed as a whole number (e.g., "48") will be treated as that number with a zero decimal (e.g., 48.0).

If the University of Michigan does not release the relevant figures on the scheduled date, this market may remain open up until the scheduled release time of the next Surveys of Consumers report. If the information is not released by that time, this market will resolve according to the figures of the most recent previous month with available data.

## 6. Will Spider-Man: Brand New Day be the top grossing movie of 2026?

- id 678414 · lane culture · created 2025-11-12 · resolves 2027-01-08 (33.6 days)
- event: Highest grossing movie in 2026?
- the event's other outcomes: Avengers: Doomsday, Backrooms, Dune: Messiah, Hoppers, Jumanji 3, Michael, Minions & Monsters, Obsession, Project Hail Mary, Scream 7, Star Wars: The Mandalorian and Grogu, The Devil Wears Prada 2, The Hunger Games: Sunrise on the Reaping, The Odyssey, The Super Mario Galaxy Movie, Toy Story 5, Wicked: For Good, Wuthering Heights
- resolution source: https://www.boxofficemojo.com/year/2026/?grossesOption=calendarGrosses

Rules:

This market will resolve according to the title of the film with the highest 2026 gross according to the "Gross" column on https://www.boxofficemojo.com/year/2026/?grossesOption=calendarGrosses once data for December 31 is made available. 

Note: This market is about the movie's domestic calendar gross in 2026 - dates outside of 2026 will not count toward this movie's gross.

In the event of an exact tie the film that comes first alphabetically will be considered the winner.

If there is no final data available by January 7, 2027, 11:59 PM ET, another credible resolution source will be chosen.

## 7. Will NVIDIA (NVDA) file its Q3 FY27 10-Q by December 23, 2026?

- id 7578113 · lane tech · created 2026-12-04 · resolves 2026-12-24 (18.6 days)
- event: When will NVIDIA (NVDA) file its Q3 10-Q?
- the event's other outcomes: December 4, 2026, December 9, 2026, December 16, 2026, December 31, 2026, January 31, 2027
- resolution source: https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0001045810&type=10-Q

Rules:

NVIDIA released its fiscal Q3 2027 earnings on November 17, 2026, but has not filed the accompanying Quarterly Report on Form 10-Q. NVIDIA's standard deadline to file this 10-Q is December 4, 2026. If NVIDIA can't meet its deadline, it may file a Notification of Late Filing (an "NT 10-Q"), which extends its SEC deadline to December 9, 2026. Filing an NT 10-Q does not change how this market resolves. Only the 10-Q itself counts.

This market will resolve to "Yes" if NVIDIA Corporation (CIK 0001045810) files its Quarterly Report on Form 10-Q for the fiscal quarter ended October 25, 2026 (fiscal Q3 2027) with the U.S. Securities and Exchange Commission with an EDGAR Filing Date on or before the specified date, 11:59 PM ET. Otherwise, this market will resolve to "No".

The relevant date is the "Filing Date" shown on SEC EDGAR. A submission accepted by EDGAR after 5:30 PM ET is assigned the next business day's Filing Date, and that later date governs.

Only an original Form 10-Q for the specified quarter qualifies. The following do not count: a Form 12b-25 (NT 10-Q), an amended 10-Q (10-Q/A), a Form 8-K, a press release, or financial statements filed as an exhibit to any other form.

The resolution source for this market will be SEC EDGAR, available here: https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0001045810&type=10-Q

## 8. Howard Lutnick publicly testifies before Congress by December 17?

- id 7547386 · lane politics · created 2026-12-02 · resolves 2026-12-19 (13.6 days)
- event: Howard Lutnick publicly testifies before Congress by December 17?

Rules:

This market will resolve to "Yes" if Howard Lutnick provides public testimony before either chamber of the United States Congress (House of Representatives or Senate), or any of their official committees or subcommittees, between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to "No".

"Public testimony" refers to any testimony that is publicly accessible live (in-person or remote) via official livestream, television broadcast, or other live audio/video distribution. Any testimony or deposition that is closed-door or otherwise not publicly accessible will not qualify, even if recordings or transcripts are later released.

The resolution source for this market will be live video or audio of the testimony; however, a consensus of credible reporting may also be used.

## 9. Netanyahu out by December 20, 2026?

- id 7472924 · lane geopolitics · created 2026-11-30 · resolves 2026-12-21 (15.6 days)
- event: Netanyahu out by...?
- the event's other outcomes: December 6, 2026, December 13, 2026, December 31, 2026, June 30, 2027, March 31, 2027

Rules:

This market will resolve to “Yes” if Benjamin Netanyahu ceases to be Prime Minister of Israel for any period of time between market creation and the specified date (ET). Otherwise, this market will resolve to “No”.

An announcement of Benjamin Netanyahu's resignation/removal before this market's end date will immediately resolve this market to "Yes", regardless of when the announced resignation/removal goes into effect.

The resolution source for this market will be official information from Benjamin Netanyahu and the government of Israel; however, a consensus of credible reporting may also be used.

## 10. Will "Avengers: Doomsday" Opening Weekend Box Office be less than 400m?

- id 7491736 · lane culture · created 2026-12-01 · resolves 2026-12-20 (14.9 days)
- event: "Avengers: Doomsday" Opening Weekend Box Office (Higher Brackets)
- the event's other outcomes: 400m-415m, 415m-430m, 430m-445m, 445m-460m, 460m-475m, 475m-490m, 490m-505m, 505m+

Rules:

This market will resolve according to how much "Avengers: Doomsday" will gross domestically on its 3-day opening weekend (December 18 - 20).

This market will resolve as soon as a final (i.e., not studio estimates) opening weekend figure is available, and no later than January 20, 2027, 11:59 PM ET. The primary resolution source is the opening weekend figure in the "Weekend Box Office Performance" table on the "Box Office" tab of this movie's The Numbers (https://www.the-numbers.com/) page. If The Numbers does not have a final figure by January 20, 2027, 11:59 PM ET, this market will resolve according to the "Weekend" figure for the movie's first weekend on the "Domestic Weekend" tab of this movie's Box Office Mojo (https://www.boxofficemojo.com/) release page.

If neither source has a final figure by January 20, 2027, 11:59 PM ET, this market will resolve according to the figure The Numbers reports at that time, or, if The Numbers reports none, the figure Box Office Mojo reports at that time. If neither source reports any figure by January 20, 2027, 11:59 PM ET, this market will resolve to the lowest bracket. If "Avengers: Doomsday" is not released by January 20, 2027, 11:59 PM ET, this market will resolve to the lowest bracket.

If the reported value falls exactly between two brackets, then this market will resolve to the higher range bracket.

This market will resolve according to the figure for the 3-day weekend (which typically includes Thursday's previews), regardless of whether domestic refers to only the USA, or to USA and Canada, etc.

## 11. Will Spider-Man: Brand New Day have the best domestic opening weekend in 2026?

- id 678445 · lane culture · created 2025-11-12 · resolves 2027-02-01 (57.6 days)
- event: Which movie has biggest opening weekend in 2026?
- the event's other outcomes: Avengers: Doomsday, Dune: Messiah
- resolution source: https://www.the-numbers.com/movies/year/2026

Rules:

This market will resolve according to the title of the movie with the highest domestic 3-day opening weekend gross among all movies in 2026.

This market will resolve as soon as the relevant final (i.e., not studio estimates) 3-day opening weekend figures are available, and no later than January 31, 2027, 11:59 PM ET. For each movie, the primary resolution source is the opening weekend figure in the "Weekend Box Office Performance" table on that movie's The Numbers page, accessible via https://www.the-numbers.com/movies/year/2026. If The Numbers does not have a final figure for a movie by January 31, 2027, 11:59 PM ET, that movie's "Weekend" figure for its first 3-day weekend on the "Domestic Weekend" tab of its Box Office Mojo (https://www.boxofficemojo.com/) release page will be used.

Movies will be ranked by domestic 3-day opening weekend gross. If two or more movies are tied, ties will be broken by alphabetical order of the movies' titles. This market will resolve to the movie in 1st place after applying this ranking.

This market will resolve according to the figures for each movie's 3-day opening weekend (Friday, Saturday, Sunday), regardless of whether the movie has a 4 or 5-day opening weekend, and regardless of whether domestic refers to only the USA, or to USA and Canada, etc.

A listed movie may resolve to "No" as soon as finalized figures show it cannot finish in 1st place.

If neither source has a final figure for a movie by January 31, 2027, 11:59 PM ET, that movie's figure will be the one The Numbers reports at that time, or, if The Numbers reports none, the one Box Office Mojo reports at that time. A movie for which neither source reports any figure by January 31, 2027, 11:59 PM ET will not be considered.

Clarifications:

- {'adapterAddress': '0x2F5e3684cb1F318ec51b00Edba38d79Ac2c0aA9d', 'clearBook': False, 'content': 'This market’s rules have been updated for clarity.', 'createdAt': '2026-11-10T23:08:46.201448Z', 'eventId': 79836, 'id': 30818, 'marketId': 678445, 'negRiskRequestId': '0xcd3d076d25ff8a9ce4c75942612f23c44468397407e37e7ab608c181a85e310e', 'notifyDiscord': False, 'questionId': '0x7aa82c31937c91b1fc3d1f37ef60d3a0e8bded16eddd3c3cbcdd8e63dd606806', 'queuedAt': '2026-11-10T23:09:14.790459Z', 'scheduledFor': '2026-11-10T23:09:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0x5eeb134228a5606ddf803f9f64d0c0ffce477cbffda682c96e15db0b03f315b6', 'txTimestamp': '2026-11-10T23:10:32.421563Z'}

## 12. Will Take-Two report between 30 million and 33 million GTA VI units sold before 2027?

- id 7150910 · lane culture · created 2026-11-18 · resolves 2027-01-01 (26.6 days)
- event: How many GTA VI units sold reported before 2027?
- the event's other outcomes: 9M to 12M, 12M to 15M, 15M to 18M, 18M to 21M, 21M to 24M, 24M to 27M, 27M to 30M, 33M to 36M, 36M to 39M, 39M to 42M, 42M to 45M, 45M to 48M, 48M+, <9M
- resolution source: https://www.take2games.com/ir

Rules:

This market will resolve according to the highest number of units of Grand Theft Auto VI sold that Take-Two Interactive (including Rockstar Games) officially reports between market creation and December 31, 2026, 11:59 PM ET.

"Units sold" refers to units sold-in across all platforms, editions, and formats. Figures reported as units sold-in, or as units sold without specifying a different measure, will count. Figures for sell-through, players, pre-orders, revenue, net bookings, or the Grand Theft Auto franchise as a whole will not count.

If Take-Two Interactive (including Rockstar Games) does not publish a units sold figure for Grand Theft Auto VI by December 31, 2026, 11:59 PM ET, this market will resolve to the lowest bracket.

If the reported value falls exactly between two brackets, this market will resolve to the higher range bracket.

Figures stated as a lower bound (e.g., "over", "more than", "in excess of" or "surpassing" a number) will be treated as that number. If no exact figure is available, figures stated as approximations (e.g., "about", "approximately", "roughly" or "around") will be taken at their stated value, while figures described as "nearly", "almost", "close to" or "just under" a value will be treated as just below that value.

The resolution source will be official reports from Take-Two Interactive (https://www.take2games.com/ir) or Rockstar Games (https://www.rockstargames.com/newswire); however, other official company sources or a consensus of credible reporting may also be used.

## 13. Will there be at least 10000 measles cases in the U.S. in 2026?

- id 716942 · lane weather · created 2025-11-27 · resolves 2027-01-01 (26.6 days)
- event: Measles cases in U.S. in 2026?
- the event's other outcomes: ↑7k, ↑7.5k, ↑8k, ↑8.5k, ↑9k, ↑12.5k
- resolution source: https://www.cdc.gov/measles/data-research/index.html

Rules:

This market will resolve to "Yes" if there have been the specified amount or more confirmed cases of Measles (Rubeola) in humans in the territory of the United States of America in 2026 according to the CDC case counter between January 1, 2026, 12:00 AM ET and December 31, 2026, 11:59 PM ET. Otherwise, this market will resolve to "No".

The resolution source for this market will be the CDC Measles (Rubeola) counter (see: https://www.cdc.gov/measles/data-research/index.html) at the resolution time. If the counter becomes unavailable, another credible source will be used.

Note: Only cases reported by the CDC Measles (Rubeola) counter will qualify, regardless of reports from U.S. State agencies or other sources.

Clarifications:

- {'adapterAddress': '0x65070BE91477460D8A7AeEb94ef92fe056C2f2A7', 'clearBook': False, 'content': 'The prior clarification issued at 3 PM ET on October 8 was issued in error. Trading fees have not been activated as of the time of this clarification.', 'createdAt': '2026-10-08T20:09:05.493274Z', 'eventId': 91942, 'id': 29233, 'marketId': 716942, 'notifyDiscord': True, 'questionId': '0x8e39bf8209a753b0bf2e78acb67d632707b29548b0ab014ce0f23c6d2599f40d', 'queuedAt': '2026-10-08T20:09:31.831525Z', 'scheduledFor': '2026-10-08T20:04:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0x36c4b83a03ef0fb734fcf618345c52a6787882a85d842cf53e3ac08287a08e15', 'txTimestamp': '2026-10-08T20:13:57.248052Z'}

## 14. Will Avengers: Doomsday have the best domestic opening weekend in 2026?

- id 678447 · lane culture · created 2025-11-12 · resolves 2027-02-01 (57.6 days)
- event: Which movie has biggest opening weekend in 2026?
- the event's other outcomes: Dune: Messiah, Spider-Man: Brand New Day
- resolution source: https://www.the-numbers.com/movies/year/2026

Rules:

This market will resolve according to the title of the movie with the highest domestic 3-day opening weekend gross among all movies in 2026.

This market will resolve as soon as the relevant final (i.e., not studio estimates) 3-day opening weekend figures are available, and no later than January 31, 2027, 11:59 PM ET. For each movie, the primary resolution source is the opening weekend figure in the "Weekend Box Office Performance" table on that movie's The Numbers page, accessible via https://www.the-numbers.com/movies/year/2026. If The Numbers does not have a final figure for a movie by January 31, 2027, 11:59 PM ET, that movie's "Weekend" figure for its first 3-day weekend on the "Domestic Weekend" tab of its Box Office Mojo (https://www.boxofficemojo.com/) release page will be used.

Movies will be ranked by domestic 3-day opening weekend gross. If two or more movies are tied, ties will be broken by alphabetical order of the movies' titles. This market will resolve to the movie in 1st place after applying this ranking.

This market will resolve according to the figures for each movie's 3-day opening weekend (Friday, Saturday, Sunday), regardless of whether the movie has a 4 or 5-day opening weekend, and regardless of whether domestic refers to only the USA, or to USA and Canada, etc.

A listed movie may resolve to "No" as soon as finalized figures show it cannot finish in 1st place.

If neither source has a final figure for a movie by January 31, 2027, 11:59 PM ET, that movie's figure will be the one The Numbers reports at that time, or, if The Numbers reports none, the one Box Office Mojo reports at that time. A movie for which neither source reports any figure by January 31, 2027, 11:59 PM ET will not be considered.

Clarifications:

- {'adapterAddress': '0x2F5e3684cb1F318ec51b00Edba38d79Ac2c0aA9d', 'clearBook': False, 'content': 'This market’s rules have been updated for clarity.', 'createdAt': '2026-11-10T23:08:45.96526Z', 'eventId': 79836, 'id': 30817, 'marketId': 678447, 'negRiskRequestId': '0x1c65b0e052d5c9d76b5c44a8da37cc60d215e158a5c1bc523cdb896646f11518', 'notifyDiscord': False, 'questionId': '0x7aa82c31937c91b1fc3d1f37ef60d3a0e8bded16eddd3c3cbcdd8e63dd606808', 'queuedAt': '2026-11-10T23:09:15.501475Z', 'scheduledFor': '2026-11-10T23:09:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0x1c154242333c314100843c159a2d54b00fbb8a3fed95652ebc38d25585e04453', 'txTimestamp': '2026-11-10T23:10:33.366246Z'}

## 15. Pedro Sánchez out as PM of Spain by December 31, 2026?

- id 802374 · lane geopolitics · created 2025-12-02 · resolves 2027-01-01 (26.6 days)
- event: Pedro Sánchez out as PM of Spain by...?
- the event's other outcomes: February 15, 2027, February 28, 2027, January 7, 2027, January 15, 2027, January 22, 2027, January 31, 2027

Rules:

This market will resolve to “Yes” if Pedro Sánchez ceases to be Prime Minister of Spain for any period of time between market creation and the specified date (ET). Otherwise, this market will resolve to “No”.

An announcement of Pedro Sánchez's resignation/removal before this market's end date will immediately resolve this market to "Yes", regardless of when the announced resignation/removal goes into effect.

If the specified individual is detained, effectively removed from the specified position, or otherwise permanently prevented from fulfilling the duties of the specified position within this market’s timeframe, it will qualify for a “Yes” resolution.

The resolution source for this market will be official information from Pedro Sánchez and the government of Spain; however, a consensus of credible reporting may also be used.

Clarifications:

- {'adapterAddress': '0x65070BE91477460D8A7AeEb94ef92fe056C2f2A7', 'clearBook': False, 'content': "This market's language has been updated for clarity.", 'createdAt': '2026-03-19T00:45:36.798951Z', 'eventId': 96069, 'id': 4667, 'marketId': 802374, 'notifyDiscord': True, 'questionId': '0x56edcf9df9ba98226a18d1d72ad8b5a0f42ae04b579239e65efa1581425501f7', 'queuedAt': '2026-03-19T00:45:40.357245Z', 'scheduledFor': '2026-03-19T00:45:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0x0a2a565e6642bdde57de0077719f0bb26eeec517f023ba36a1abf59a5b034029', 'txTimestamp': '2026-03-19T00:47:10.444873Z'}
- {'adapterAddress': '0x65070BE91477460D8A7AeEb94ef92fe056C2f2A7', 'clearBook': True, 'content': "Per the rules, 'This market will resolve to “Yes” if Pedro Sánchez ceases to be Prime Minister of Spain for any period of time between market creation and the specified date (ET). Otherwise, this market will resolve to “No”.'\n\nPedro Sánchez continuing as Prime Minister in an acting or caretaker capacity will not be considered a cessation of office.", 'createdAt': '2026-10-08T14:37:56.843333Z', 'eventId': 96069, 'id': 29068, 'marketId': 802374, 'notifyDiscord': False, 'questionId': '0x56edcf9df9ba98226a18d1d72ad8b5a0f42ae04b579239e65efa1581425501f7', 'queuedAt': '2026-10-08T14:38:55.63699Z', 'scheduledFor': '2026-10-08T14:30:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0xa73b342a7a651980c642c2d7a1a03e751a5e813b6292697c92db19ef8cdc81da', 'txTimestamp': '2026-10-08T14:40:22.581667Z'}

## 16. Will there be at least 8500 measles cases in the U.S. in 2026?

- id 7402970 · lane weather · created 2026-11-27 · resolves 2027-01-01 (26.6 days)
- event: Measles cases in U.S. in 2026?
- the event's other outcomes: ↑7k, ↑7.5k, ↑8k, ↑9k, ↑10k, ↑12.5k
- resolution source: https://www.cdc.gov/measles/data-research/index.html

Rules:

This market will resolve to "Yes" if there have been the specified amount or more confirmed cases of Measles (Rubeola) in humans in the territory of the United States of America in 2026 according to the CDC case counter between January 1, 2026, 12:00 AM ET and December 31, 2026, 11:59 PM ET. Otherwise, this market will resolve to "No".

The resolution source for this market will be the CDC Measles (Rubeola) counter (see: https://www.cdc.gov/measles/data-research/index.html) at the resolution time. If the counter becomes unavailable, another credible source will be used.

Note: Only cases reported by the CDC Measles (Rubeola) counter will qualify, regardless of reports from U.S. State agencies or other sources.

## 17. Pedro Sánchez out as PM of Spain by January 15, 2027?

- id 5730983 · lane geopolitics · created 2026-10-15 · resolves 2027-01-16 (41.6 days)
- event: Pedro Sánchez out as PM of Spain by...?
- the event's other outcomes: December 31, 2026, February 15, 2027, February 28, 2027, January 7, 2027, January 22, 2027, January 31, 2027

Rules:

This market will resolve to “Yes” if Pedro Sánchez ceases to be Prime Minister of Spain for any period of time between market creation and the specified date (ET). Otherwise, this market will resolve to “No”.

Pedro Sánchez continuing as Prime Minister in an acting or caretaker capacity will not be considered a cessation of office.

An announcement of Pedro Sánchez's resignation/removal before this market's end date will immediately resolve this market to "Yes", regardless of when the announced resignation/removal goes into effect.

If the specified individual is detained, effectively removed from the specified position, or otherwise permanently prevented from fulfilling the duties of the specified position within this market’s timeframe, it will qualify for a “Yes” resolution.

The resolution source for this market will be official information from Pedro Sánchez and the government of Spain; however, a consensus of credible reporting may also be used.

## 18. Will Benjamin Netanyahu be the next leader out before 2027?

- id 2750302 · lane geopolitics · created 2026-07-01 · resolves 2027-01-01 (26.6 days)
- event: Next leader out of power before 2027?
- the event's other outcomes: Abbas - President of Palestine, al-Sharaa - Syria President, Albanese - Australia PM, Díaz-Canel - Cuba President, Erdoğan - Türkiye President, Kim - Supreme Leader of North Korea, Lecornu - France PM, Lula da Silva - Brazil President, Macron - France President, Merz - German Chancellor, Milei - Argentina President, Newsom - California Governor, None before 2027, Putin - Russia President, Rodríguez - Venezuela Acting President, Sheinbaum - Mexico President, Sánchez - Spanish PM, Takaichi - Japan PM, Trump - USA President, Xi - General Secretary of the CCP, Zelenskyy - Ukraine President

Rules:

This market will resolve according to the first listed individual who ceases to occupy their listed office.

An announcement of a resignation/removal, or a scheduled departure from office due to the outcome of an election, will not alone qualify.

Only permanent removal from office will qualify for resolution. Temporary removals, such as impeachment suspensions (e.g., Yoon Suk Yeol's recent impeachment), temporary invocation of the 25th Amendment, or any similar provisional transfers of power, will not count.

Additionally, if an individual continues in a caretaker or interim role (e.g., Gabriel Attal remaining as caretaker Prime Minister of France), they will not be considered to have ceased occupying the office for the purposes of this market.

If this criterion has not been met for any of the listed individuals by December 31, 2026, 11:59 PM ET, this market will resolve to “None before 2027”. No additional individuals will be added to this market after its creation.

The resolution source for this market will be a consensus of credible reporting.

## 19. Will the highest temperature in Chicago be between 42-43°F on December 7?

- id 7598262 · lane weather · created 2026-12-05 · resolves 2026-12-07 (1.9 days)
- event: Highest temperature in Chicago on December 7?
- the event's other outcomes: 33°F or below, 34-35°F, 36-37°F, 38-39°F, 40-41°F, 44-45°F, 46-47°F, 48-49°F, 50-51°F, 52°F or higher
- resolution source: https://aviationweather.gov/api/data/metar?ids=KORD&format=raw&date=2026-12-08T09:00:00Z&hours=30

Rules:

This market will resolve to the temperature range that contains the highest temperature reported at Chicago O'Hare Intl Airport (KORD) on 7 Dec '26.

The qualifying value is the highest temperature reported in the hourly temperature remark of any routine (METAR) observation for Chicago O'Hare Intl Airport (KORD) on that date, in tenths of a degree Celsius as reported. A report whose line begins with SPECI is a special observation and does not count. Every other report is routine, including one issued off the nominal hour and one that carries no METAR or SPECI label.

For How to Read the METAR Report, see: https://polymarket-upload.s3.us-east-2.amazonaws.com/market_products/Weather/How+to+Read+the+METAR+Report.pdf

The hourly temperature remark is the group beginning with the letter T followed by exactly eight digits. After the T, one digit for sign (0 positive, 1 negative) and three for tenths of a degree Celsius give the temperature; the following four are the dew point and are not used. T01390133 is 13.9°C; T10171022 is −1.7°C.

If a routine observation does not carry the hourly temperature remark, the temperature group in the body of that observation governs for that observation, in whole degrees Celsius as reported. It appears as temperature and dew point separated by a slash, with M marking a negative value: 18/12 is 18°C; M11/M17 is −11°C. An observation that reports no temperature in either place is disregarded.

Each market in this event states its range in whole degrees Fahrenheit. The qualifying value is converted using °F = °C × 9/5 + 32 and rounded to the nearest whole degree, with a value ending in exactly half rounded up to the next higher whole degree, and that whole Fahrenheit value determines which range contains it. For example, 18.3°C is 64.94°F and counts as 65°F; 17.8°C is 64.04°F and counts as 64°F; 19°C is 66.2°F and counts as 66°F; −22.5°C is exactly −8.5°F and counts as −8°F.

An observation counts if its time stamp, converted to the station's local time (including any daylight-saving shift in effect), falls on the observation date.

This market will resolve at the issuance of the first METAR observation for the station on the day following the observation date or by 11:59 PM ET on the day following the observation date, whichever comes first. Resolution is determined from the observations the resolution source shows for the observation date.

In the event that the Aviation Weather Center has published no routine observation reporting a temperature for the observation date by 11:59 PM ET on the day following the observation date, the Weather Underground Daily Observations table will be used as the resolution source. In the event that neither source has published data sufficient to determine a temperature for the observation date by 11:59 PM ET on the day following the observation date, this market will resolve to the lowest bracket.

The report the resolution source shows for a given observation time is the one that counts, whether or not it is marked as a correction (COR). Changes to observations within this market's timeframe will be considered until the first datapoint for the following date has been published, after which any alterations will not be considered. Where the first routine observation for the following date is published before that deadline, resolution is determined from a read taken after it. Where it is not, resolution is determined from a read taken at that deadline.

In the case that the Resolution Source publishes data, sufficient to settle a Market, that is clearly erroneous and the result of technical or operational error, or of unauthorized interference with the Resolution Source or its data, the Market may remain open for a period of up to seven (7) calendar days (ET) from the time of the original release, in anticipation of a correction by the Resolution Source. If the Resolution Source publishes a corrected value within that period, that value will be eligible for resolution. If no corrected value is published within that period, Polymarket will issue a Clarification to determine whether the originally published value may be eligible for resolution, or whether other action is required to preserve the orderly functioning of the Market.

The resolution source for this market will be the routine observations for Chicago O'Hare Intl Airport (KORD) published here:
https://aviationweather.gov/api/data/metar?ids=KORD&format=raw&date=2026-12-08T09:00:00Z&hours=30

## 20. Will the highest temperature in Amsterdam be 6°C on December 7?

- id 7596788 · lane weather · created 2026-12-05 · resolves 2026-12-07 (1.9 days)
- event: Highest temperature in Amsterdam on December 7?
- the event's other outcomes: 2°C or below, 3°C, 4°C, 5°C, 7°C, 8°C, 9°C, 10°C, 11°C, 12°C or higher
- resolution source: https://aviationweather.gov/api/data/metar?ids=EHAM&format=raw&date=2026-12-08T02:00:00Z&hours=30

Rules:

This market will resolve to the temperature range that contains the highest temperature reported at Amsterdam Airport Schiphol (EHAM) on 7 Dec '26.

The qualifying value is the highest temperature reported in the hourly temperature remark of any routine (METAR) observation for Amsterdam Airport Schiphol (EHAM) on that date, in tenths of a degree Celsius as reported. A report whose line begins with SPECI is a special observation and does not count. Every other report is routine, including one issued off the nominal hour and one that carries no METAR or SPECI label.

For How to Read the METAR Report, see: https://polymarket-upload.s3.us-east-2.amazonaws.com/market_products/Weather/How+to+Read+the+METAR+Report.pdf

The hourly temperature remark is the group beginning with the letter T followed by exactly eight digits. After the T, one digit for sign (0 positive, 1 negative) and three for tenths of a degree Celsius give the temperature; the following four are the dew point and are not used. T01390133 is 13.9°C; T10171022 is −1.7°C.

If a routine observation does not carry the hourly temperature remark, the temperature group in the body of that observation governs for that observation, in whole degrees Celsius as reported. It appears as temperature and dew point separated by a slash, with M marking a negative value: 18/12 is 18°C; M11/M17 is −11°C. An observation that reports no temperature in either place is disregarded.

Each market in this event states its range in whole degrees Celsius. The qualifying value is rounded to the nearest whole degree, with a value ending in exactly half rounded up to the next higher whole degree, and that whole Celsius value determines which range contains it. For example, 13.9°C counts as 14°C; 17.4°C counts as 17°C; 16.5°C counts as 17°C; −1.7°C counts as −2°C; −8.5°C counts as −8°C.

An observation counts if its time stamp, converted to the station's local time (including any daylight-saving shift in effect), falls on the observation date.

This market will resolve at the issuance of the first METAR observation for the station on the day following the observation date or by 11:59 PM ET on the day following the observation date, whichever comes first. Resolution is determined from the observations the resolution source shows for the observation date.

In the event that the Aviation Weather Center has published no routine observation reporting a temperature for the observation date by 11:59 PM ET on the day following the observation date, the Weather Underground Daily Observations table will be used as the resolution source. In the event that neither source has published data sufficient to determine a temperature for the observation date by 11:59 PM ET on the day following the observation date, this market will resolve to the lowest bracket.

The report the resolution source shows for a given observation time is the one that counts, whether or not it is marked as a correction (COR). Changes to observations within this market's timeframe will be considered until the first datapoint for the following date has been published, after which any alterations will not be considered. Where the first routine observation for the following date is published before that deadline, resolution is determined from a read taken after it. Where it is not, resolution is determined from a read taken at that deadline.

In the case that the Resolution Source publishes data, sufficient to settle a Market, that is clearly erroneous and the result of technical or operational error, or of unauthorized interference with the Resolution Source or its data, the Market may remain open for a period of up to seven (7) calendar days (ET) from the time of the original release, in anticipation of a correction by the Resolution Source. If the Resolution Source publishes a corrected value within that period, that value will be eligible for resolution. If no corrected value is published within that period, Polymarket will issue a Clarification to determine whether the originally published value may be eligible for resolution, or whether other action is required to preserve the orderly functioning of the Market.

The resolution source for this market will be the routine observations for Amsterdam Airport Schiphol (EHAM) published here:
https://aviationweather.gov/api/data/metar?ids=EHAM&format=raw&date=2026-12-08T02:00:00Z&hours=30

## 21. Will the total domestic gross for "Avengers: Doomsday" be less than $1B by January 31?

- id 7512268 · lane culture · created 2026-12-01 · resolves 2027-02-01 (57.6 days)
- event: "Avengers: Doomsday" total domestic gross by January 31?
- the event's other outcomes: 1-1.1B, 1.1-1.2B, 1.2-1.3B, 1.3-1.4B, 1.4-1.5B, 1.5B+

Rules:

This market will resolve according to how much "Avengers: Doomsday" box office will gross domestically from its opening through January 31, 2027.

This market will resolve as soon as a final (i.e., not studio estimates) cumulative figure through January 31, 2027 is available, and no later than March 2, 2027, 11:59 PM ET. The primary resolution source is the "Total Gross" figure for January 31, 2027 in the "Daily Box Office Performance" table on the "Box Office" tab of this movie's The Numbers (https://www.the-numbers.com/) page. If The Numbers does not have a final figure by March 2, 2027, 11:59 PM ET, this market will resolve according to the "To Date" figure for January 31, 2027 on the "Domestic Daily" tab of this movie's Box Office Mojo (https://www.boxofficemojo.com/) release page. If a source lists no figure for January 31, 2027, its figure for the most recent listed date before January 31, 2027 will be used.

If neither source has a final figure by March 2, 2027, 11:59 PM ET, this market will resolve according to the figure The Numbers reports at that time, or, if The Numbers reports none, the figure Box Office Mojo reports at that time. If neither source reports any figure by March 2, 2027, 11:59 PM ET, this market will resolve to the lowest bracket.

If the reported value falls exactly between two brackets, then this market will resolve to the higher range bracket.

This market will resolve according to the cumulative domestic gross until and including January 31, 2027, regardless of whether domestic refers to only the USA, or to USA and Canada, etc.

## 22. US x Iran effective ceasefire continues through December 7, 2026?

- id 7489691 · lane geopolitics · created 2026-11-30 · resolves 2026-12-07 (2.3 days)
- event: US-Iran effective ceasefire continues through...?
- the event's other outcomes: December 3, 2026, December 15, 2026, December 22, 2026, December 31, 2026, January 15, 2027, January 31, 2027

Rules:

This market will resolve to “No” if the United States takes a qualifying military action against Iran between market creation and the specified date, 11:59 PM Iran Standard Time. Otherwise this market will resolve to “Yes.”

A qualifying military action refers to an air strike or a surface-to-surface missile strike, initiated by the United States, that directly impacts Iran. An air strike includes bombs, air-to-surface missiles, and air-launched drones. A surface-to-surface missile strike includes one-way attack drones and surface-to-surface missiles such as cruise or ballistic missiles.

The following actions do not constitute a qualifying military action:
Munitions destroyed or intercepted before impact;
Surface-to-air missile strikes;
Small-arms fire;
Ground incursions;
Cyber operations;
Naval gunfire and artillery fire;
Howitzers, artillery pieces, mortars, and rocket artillery (e.g. MLRS systems);
Minor surface-to-surface strikes, including short range loitering munitions, FPV drones, and ATGM strikes;
Any threat, authorization, or announcement of force that has not been executed.

Any munition that is intercepted or destroyed before impact does not constitute a qualifying military action. Debris, fragments, or any wreckage from intercepted munitions that land on Iran do not constitute a military action regardless of any damage incurred.

“Iran” refers to the terrestrial territory of Iran, including its internal waters. Iran’s maritime territory and airspace are not encompassed. Where territorial borders are disputed, all territory claimed by and under the de facto control of Iran as of market creation will qualify.

The occurrence, attribution, and timing of a qualifying military action will be primarily determined based on a consensus of information available from the resolution sources. No single statement, denial, or presentation of evidence will govern where it is contradicted by the totality of information.

Unless a qualifying military action has already been established by a consensus of information available from the resolution sources, this market will remain open until 11:59 PM Iran Standard Time on the third calendar date following the specified date. If multiple sources conflict regarding the occurrence, attribution, or timing of a potentially-qualifying incident at 11:59 PM Iran Standard Time on the third calendar date following the specified date, the incident will be adjudicated based on the totality of information available from the resolution sources at that time.

The resolution sources for this market will be official information from the governments and militaries of the United States and Iran and a consensus of credible reporting.

## 23. Government shutdown by December 12?

- id 6364436 · lane politics · created 2026-10-28 · resolves 2026-12-13 (7.6 days)
- event: Government shutdown by...?
- the event's other outcomes: December 31, December 31, 2027

Rules:

This market will resolve to "Yes" if the United States federal government enters a shutdown due to a lapse in appropriations by the specified date, 11:59 PM ET. Otherwise, this market will resolve to "No".

A U.S. federal government shutdown is considered to have gone into effect when there is a lapse in appropriations that results in federal government agencies suspending non-excepted operations, typically including the furlough of non-excepted federal employees.

A lapse in appropriations occurs when Congress fails to enact, or the President fails to sign into law, legislation providing funding authority for federal government operations by an applicable deadline, resulting in a funding lapse. A lapse in appropriations where no federal agencies cease or suspend non-excepted operations will not qualify as a shutdown.

Partial shutdowns qualify. A shutdown affecting one or more, but not all, federal agencies constitutes a shutdown.

The following will qualify as a shutdown:

- An official directive from the Office of Management and Budget (OMB) ordering heads of affected agencies to execute shutdown plans (e.g., an instruction to "execute plans for an orderly shutdown") that is in effect by the specified date and time
- An official operating status published by the U.S. Office of Personnel Management (OPM) indicating that, due to a lapse in appropriations, federal government operations are suspended, reduced, or vary by agency (e.g., a notice that "due to a partial lapse in appropriations, Federal Government operations vary by agency")

The following will not qualify as a shutdown:

- A technical lapse in appropriations where OMB or other authorized authority directs agencies to continue normal or substantially normal operations
- Government closures or operating status changes resulting solely from Federal holidays, inclement weather, natural disasters, or other emergencies, unless such closures coincide with a qualifying shutdown caused by a lapse in appropriations

The primary resolution source for this market will be official information from the United States government, including the U.S. Office of Personnel Management (OPM); however, a consensus of credible reporting may also be used.

## 24. Will the highest temperature in Paris be 2°C on December 7?

- id 7596470 · lane weather · created 2026-12-05 · resolves 2026-12-07 (1.9 days)
- event: Highest temperature in Paris on December 7?
- the event's other outcomes: 0°C, 1°C, 3°C, 4°C, 5°C, 6°C, 7°C, 8°C or higher, -1°C, -2°C or below
- resolution source: https://aviationweather.gov/api/data/metar?ids=LFPB&format=raw&date=2026-12-08T02:00:00Z&hours=30

Rules:

This market will resolve to the temperature range that contains the highest temperature reported at Paris-Le Bourget Airport (LFPB) on 7 Dec '26.

The qualifying value is the highest temperature reported in the hourly temperature remark of any routine (METAR) observation for Paris-Le Bourget Airport (LFPB) on that date, in tenths of a degree Celsius as reported. A report whose line begins with SPECI is a special observation and does not count. Every other report is routine, including one issued off the nominal hour and one that carries no METAR or SPECI label.

For How to Read the METAR Report, see: https://polymarket-upload.s3.us-east-2.amazonaws.com/market_products/Weather/How+to+Read+the+METAR+Report.pdf

The hourly temperature remark is the group beginning with the letter T followed by exactly eight digits. After the T, one digit for sign (0 positive, 1 negative) and three for tenths of a degree Celsius give the temperature; the following four are the dew point and are not used. T01390133 is 13.9°C; T10171022 is −1.7°C.

If a routine observation does not carry the hourly temperature remark, the temperature group in the body of that observation governs for that observation, in whole degrees Celsius as reported. It appears as temperature and dew point separated by a slash, with M marking a negative value: 18/12 is 18°C; M11/M17 is −11°C. An observation that reports no temperature in either place is disregarded.

Each market in this event states its range in whole degrees Celsius. The qualifying value is rounded to the nearest whole degree, with a value ending in exactly half rounded up to the next higher whole degree, and that whole Celsius value determines which range contains it. For example, 13.9°C counts as 14°C; 17.4°C counts as 17°C; 16.5°C counts as 17°C; −1.7°C counts as −2°C; −8.5°C counts as −8°C.

An observation counts if its time stamp, converted to the station's local time (including any daylight-saving shift in effect), falls on the observation date.

This market will resolve at the issuance of the first METAR observation for the station on the day following the observation date or by 11:59 PM ET on the day following the observation date, whichever comes first. Resolution is determined from the observations the resolution source shows for the observation date.

In the event that the Aviation Weather Center has published no routine observation reporting a temperature for the observation date by 11:59 PM ET on the day following the observation date, the Weather Underground Daily Observations table will be used as the resolution source. In the event that neither source has published data sufficient to determine a temperature for the observation date by 11:59 PM ET on the day following the observation date, this market will resolve to the lowest bracket.

The report the resolution source shows for a given observation time is the one that counts, whether or not it is marked as a correction (COR). Changes to observations within this market's timeframe will be considered until the first datapoint for the following date has been published, after which any alterations will not be considered. Where the first routine observation for the following date is published before that deadline, resolution is determined from a read taken after it. Where it is not, resolution is determined from a read taken at that deadline.

In the case that the Resolution Source publishes data, sufficient to settle a Market, that is clearly erroneous and the result of technical or operational error, or of unauthorized interference with the Resolution Source or its data, the Market may remain open for a period of up to seven (7) calendar days (ET) from the time of the original release, in anticipation of a correction by the Resolution Source. If the Resolution Source publishes a corrected value within that period, that value will be eligible for resolution. If no corrected value is published within that period, Polymarket will issue a Clarification to determine whether the originally published value may be eligible for resolution, or whether other action is required to preserve the orderly functioning of the Market.

The resolution source for this market will be the routine observations for Paris-Le Bourget Airport (LFPB) published here:
https://aviationweather.gov/api/data/metar?ids=LFPB&format=raw&date=2026-12-08T02:00:00Z&hours=30

## 25. Will any state enact a data center moratorium by December 31?

- id 2839991 · lane politics · created 2026-07-08 · resolves 2027-01-01 (26.6 days)
- event: Will any state enact a data center moratorium by December 31?

Rules:

This market will resolve to "Yes" if any U.S. state enacts legislation that establishes a statewide moratorium on new data centers by December 31, 2026, 11:59 PM ET. Otherwise, this market will resolve to "No".

A qualifying moratorium must temporarily or indefinitely prohibit, suspend, or pause the approval, permitting, construction, connection to the electrical grid or other utility infrastructure, or operation of new data centers, or a defined category of new data centers, within that state.

Qualifying legislation includes any state bill that establishes such a data center moratorium.

Qualifying legislation must be enacted into law in accordance with the applicable state’s constitutional and legal procedures. This generally requires final passage by the relevant state legislature and approval by the governor, becoming law without signature, or taking effect through a veto override or other lawful mechanism. Legislation that does not become law under the applicable state process, including vetoed bills that do not take effect, does not qualify.

The primary resolution sources for this market will be official state legislative trackers, governor’s office announcements, secretary of state records, and other official information from the relevant state government; however, a consensus of credible reporting may also be used.

## 26. Will a polynomial-time classical factoring algorithm be found by December 31, 2026?

- id 7492401 · lane tech · created 2026-12-01 · resolves 2027-01-01 (26.6 days)
- event: Will a polynomial-time classical factoring algorithm be found by...?
- the event's other outcomes: December 31, 2027, March 31, 2027

Rules:

This market will resolve to "Yes" if a polynomial-time classical factoring algorithm is found between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to "No".

A polynomial-time classical factoring algorithm is a non-quantum algorithm that factors every integer greater than 1 into primes in time polynomial in the integer's bit length. A randomized algorithm qualifies if its expected running time is polynomial on every input. An algorithm is considered found when any of the conditions below is first met for it. This includes an algorithm that was published or proposed before market creation, if it is first shown to meet this definition between market creation and the specified date, 11:59 PM ET.

Such an algorithm will be considered found if any of the following occurs:
1. A peer-reviewed article presenting such an algorithm, or proving that an existing algorithm is such an algorithm, with a complete proof of the algorithm's correctness and polynomial running time, is published in one of the qualifying journals listed below.
2. The Clay Mathematics Institute, the American Mathematical Society, the International Mathematical Union, the Association for Computing Machinery, the National Academy of Sciences of the United States, the Royal Society, or the French Academy of Sciences officially recognizes in a written communication that such an algorithm has been found, including that an existing algorithm has been shown to be such an algorithm, by reference to a specific written work.
3. At least two of the sources listed below publish reporting describing such an algorithm as having been found by reference to a specific publicly available written work, and no listed source has published reporting that the work has been formally retracted or withdrawn by its authors or a publishing journal, or that it contains an identified error that has not been publicly corrected or addressed by its authors.

Under (1), the qualifying journals are Annals of Mathematics, Acta Mathematica, Publications mathématiques de l'IHÉS, the Journal of the American Mathematical Society, the Journal of the ACM, Nature, Science, the Proceedings of the National Academy of Sciences, Proceedings of the Royal Society A, and Comptes Rendus Mathématique. An article is published when the peer-reviewed accepted version first appears online, whether or not a print version has appeared.

Under (3), reporting that only relays or attributes a claim, such as that a person or organization says, claims, announced, or asserts that it has found such an algorithm, will not count; the source must itself describe such an algorithm as found. Reporting under (3) means articles, features, encyclopedia entries, and official announcements published under a listed source's editorial responsibility; user-submitted content and discussion forums will not count. Republished wire content counts only toward the source that originated it, and sources under common ownership or control count as one source. Public debate, criticism, or competing analyses of a written work will not stop it from counting; only a formal retraction or withdrawal by its authors or a publishing journal, or an identified error that its authors have not publicly corrected or addressed, will. Under (1), news sections, editorials, and News & Views pieces will not count. A preprint, blog post, or machine-checked formal proof will not count on its own, but may be the written work referred to above.

Quantum algorithms, including Shor's algorithm, algorithms whose running time is subexponential but not polynomial, such as the number field sieve, algorithms that work only for special classes of integers, algorithms whose polynomial running time rests on unproven conjectures or heuristic assumptions, and partial results will not count. Factoring specific numbers, including RSA challenge numbers, will not count unless the algorithm used also meets the definition above. A computer-assisted proof counts if it meets one of the conditions above.

The resolution sources for this market are the Clay Mathematics Institute, the American Mathematical Society, the International Mathematical Union, the Association for Computing Machinery, the Institut Mittag-Leffler, the Institut des Hautes Études Scientifiques, the National Academy of Sciences of the United States, the Royal Society, the French Academy of Sciences, the Max Planck Society, the American Association for the Advancement of Science, Nature, Science, the Proceedings of the National Academy of Sciences, Annals of Mathematics, Quanta Magazine, Scientific American, Reuters, the Associated Press, Bloomberg, the Financial Times, The Wall Street Journal, The New York Times, The Washington Post, The Economist, the BBC, and The Guardian.

## 27. Military action against Crimean Bridge by December 15?

- id 7337257 · lane geopolitics · created 2026-11-25 · resolves 2026-12-16 (10.6 days)
- event: Military action against Crimean Bridge by...?
- the event's other outcomes: December 31

Rules:

This market will resolve to “Yes” if a qualifying military action impacts the Crimean Bridge between market creation and the specified date, 11:59 PM Moscow Time (MSK). Otherwise this market will resolve to “No.”

The Crimean Bridge (Kerch Bridge) refers to the bridge across the Kerch Strait connecting the Taman Peninsula with the Kerch Peninsula, including its road and rail sections, spans, arches, and supporting piers.

A qualifying military action refers to an air strike, a surface-to-surface missile strike, or a naval drone strike that impacts the Crimean Bridge. An air strike includes bombs, air-to-surface missiles, and air-launched drones. A surface-to-surface missile strike includes one-way attack drones and surface-to-surface missiles such as cruise or ballistic missiles. A naval drone strike includes uncrewed surface or underwater vessels carrying explosives.

The following actions do not constitute a qualifying military action: 
Munitions destroyed or intercepted before impact;
Surface-to-air missile strikes;
Small-arms fire;
Ground incursions;
Cyber operations;
Naval gunfire and artillery fire;
Howitzers, artillery pieces, mortars, and rocket artillery (e.g. MLRS systems);
Minor surface-to-surface strikes, including short range loitering munitions, FPV drones, and ATGM strikes;
Any threat, authorization, or announcement of force that has not been executed.

Any munition that is intercepted or destroyed before impact does not constitute a qualifying military action. Debris, fragments, or any wreckage from intercepted munitions that land on the Crimean Bridge do not constitute a military action regardless of any damage incurred.

A military action will be considered to impact the Crimean Bridge if it directly impacts any part of the bridge structure, including its road and rail sections, spans, arches, or supporting piers. Impacts on land-based approaches, nearby ferry crossings, or air defense positions around the bridge do not qualify.

The occurrence and timing of a qualifying military action will be primarily determined based on a consensus of information available from the resolution sources. No single statement, denial, or presentation of evidence will govern where it is contradicted by the totality of information.

Unless a qualifying military action has already been established by a consensus of information available from the resolution sources, this market will remain open until 11:59 PM MSK on the third calendar date following the specified date. If multiple sources conflict regarding the occurrence or timing of a potentially-qualifying incident at 11:59 PM MSK on the third calendar date following the specified date, the incident will be adjudicated based on the totality of information available from the resolution sources at that time.

The resolution sources for this market will be official information from the governments and militaries of Ukraine and Russia and a consensus of credible reporting.

## 28. Will it snow in Milwaukee on New Year's Eve 2026?

- id 7592449 · lane weather · created 2026-12-04 · resolves 2026-12-31 (25.9 days)
- event: Where will it snow on New Year's Eve 2026?
- the event's other outcomes: Buffalo, Burlington, VT, Chicago, Cleveland, Minneapolis, New York City, Philadelphia, Salt Lake City, Syracuse
- resolution source: https://forecast.weather.gov/product.php?site=NWS&issuedby=MKE&product=CLI&format=CI&version=1&glossary=0

Rules:

This market will resolve to "Yes" if the National Weather Service Daily Climate Report (CLI) for Milwaukee Mitchell International Airport headed "CLIMATE SUMMARY FOR DECEMBER 31 2026" and issued on January 1, 2027 reports a "YESTERDAY" value under "SNOWFALL (IN)" of 0.1 or more. Otherwise, this market will resolve to "No". A trace ("T") or a missing value ("MM") counts as less than 0.1.

That report covers the full day of December 31, 2026. CLI reports issued on December 31, 2026, which cover only part of the day and label it "TODAY", will not be considered, nor will any CLI headed with another date.

This market will resolve after 11:59 PM ET on January 1, 2027, based on the reports the National Weather Service has published by that time. If no such report is available by that time, this market will resolve to "No". Missing data is not treated as a clearly erroneous report under the following paragraph.

If the Resolution Source publishes a clearly erroneous report because of a technical or operational error or unauthorized interference, this market may remain open for up to seven (7) calendar days ET awaiting a correction. A correction published in that window is eligible. Otherwise, Polymarket will issue a Clarification.

Changes to the December 31, 2026 snowfall value, including a corrected CLI, will be considered until 11:59 PM ET on January 1, 2027, after which any alterations will not be considered. The only exception is a correction of a clearly erroneous report under the preceding paragraph, which will be used even if published after that point.

Resolution Source: National Weather Service Daily Climate Report for Milwaukee Mitchell International Airport (CLIMKE): https://forecast.weather.gov/product.php?site=NWS&issuedby=MKE&product=CLI&format=CI&version=1&glossary=0. Archive of past CLIMKE reports: https://mesonet.agron.iastate.edu/wx/afos/list.phtml?by=pil&pil=CLIMKE

## 29. US x Iran effective ceasefire continues through January 15, 2027?

- id 7503885 · lane geopolitics · created 2026-12-01 · resolves 2027-01-16 (41.6 days)
- event: US-Iran effective ceasefire continues through...?
- the event's other outcomes: December 3, 2026, December 7, 2026, December 15, 2026, December 22, 2026, December 31, 2026, January 31, 2027

Rules:

This market will resolve to “No” if the United States takes a qualifying military action against Iran between market creation and the specified date, 11:59 PM Iran Standard Time. Otherwise this market will resolve to “Yes.”

A qualifying military action refers to an air strike or a surface-to-surface missile strike, initiated by the United States, that directly impacts Iran. An air strike includes bombs, air-to-surface missiles, and air-launched drones. A surface-to-surface missile strike includes one-way attack drones and surface-to-surface missiles such as cruise or ballistic missiles.

The following actions do not constitute a qualifying military action:
Munitions destroyed or intercepted before impact;
Surface-to-air missile strikes;
Small-arms fire;
Ground incursions;
Cyber operations;
Naval gunfire and artillery fire;
Howitzers, artillery pieces, mortars, and rocket artillery (e.g. MLRS systems);
Minor surface-to-surface strikes, including short range loitering munitions, FPV drones, and ATGM strikes;
Any threat, authorization, or announcement of force that has not been executed.

Any munition that is intercepted or destroyed before impact does not constitute a qualifying military action. Debris, fragments, or any wreckage from intercepted munitions that land on Iran do not constitute a military action regardless of any damage incurred.

“Iran” refers to the terrestrial territory of Iran, including its internal waters. Iran’s maritime territory and airspace are not encompassed. Where territorial borders are disputed, all territory claimed by and under the de facto control of Iran as of market creation will qualify.

The occurrence, attribution, and timing of a qualifying military action will be primarily determined based on a consensus of information available from the resolution sources. No single statement, denial, or presentation of evidence will govern where it is contradicted by the totality of information.

Unless a qualifying military action has already been established by a consensus of information available from the resolution sources, this market will remain open until 11:59 PM Iran Standard Time on the third calendar date following the specified date. If multiple sources conflict regarding the occurrence, attribution, or timing of a potentially-qualifying incident at 11:59 PM Iran Standard Time on the third calendar date following the specified date, the incident will be adjudicated based on the totality of information available from the resolution sources at that time.

The resolution sources for this market will be official information from the governments and militaries of the United States and Iran and a consensus of credible reporting.

## 30. Will OpenAI announce another Millennium Prize solution by December 31, 2026?

- id 4412200 · lane tech · created 2026-09-09 · resolves 2027-01-01 (26.6 days)
- event: OpenAI announces another Millennium Prize solution by...?
- the event's other outcomes: December 31, 2027
- resolution source: https://www.claymath.org/millennium-problems/

Rules:

This market will resolve to "Yes" if OpenAI, or an official representative of OpenAI, announces that OpenAI has solved any of the qualifying Millennium Prize Problems between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to "No".

The qualifying problems are the Riemann Hypothesis, P versus NP, the Yang-Mills existence and mass gap problem, the Hodge Conjecture, and the Birch and Swinnerton-Dyer Conjecture (https://www.claymath.org/millennium-problems/). Announcements concerning the Navier-Stokes existence and smoothness problem will not qualify.

A qualifying announcement must express that the problem has been solved; announcements of partial results or progress toward a solution will not qualify. The announcement must present the solution as the work of OpenAI, its researchers, or its models, alone or jointly with outside researchers. An announcement that only credits or congratulates outside researchers, including researchers who used OpenAI's models, compute, or research credits, will not qualify. No further confirmation from Clay Math Institute or any other organization is required.

The primary resolution source for this market will be official information from OpenAI and/or its official representatives; however, a consensus of credible reporting may also be used.

## 31. Israel x Iran ceasefire continues through December 15?

- id 6367369 · lane geopolitics · created 2026-10-28 · resolves 2026-12-16 (10.6 days)
- event: Israel x Iran ceasefire continues through...?
- the event's other outcomes: December 2, December 3, December 4, December 5, December 6, December 11, December 18, December 25, December 31

Rules:

This market will resolve to "Yes" if a state of ceasefire remains in effect between Israel and Iran through the listed date, 11:59 PM Iran Standard Time (IRST). Otherwise this market will resolve to “No”. 

A state of ceasefire will be considered to no longer be in effect between Israel and Iran if either Israel or Iran takes a qualifying military action against the other country between market creation and the listed date, 11:59 PM IRST.

A qualifying military action refers to an air strike or a surface-to-surface missile strike, initiated by Israel or Iran, that directly impacts the other country. An air strike includes bombs, air-to-surface missiles, and air-launched drones. A surface-to-surface missile strike includes one-way attack drones and surface-to-surface missiles such as cruise or ballistic missiles.

The following actions do not constitute a qualifying military action:
Munitions destroyed or intercepted before impact;
Surface-to-air missile strikes;
Small-arms fire;
Ground incursions;
Cyber operations;
Naval gunfire and artillery fire;
Howitzers, artillery pieces, mortars, and rocket artillery (e.g. MLRS systems);
Minor surface-to-surface strikes, including short range loitering munitions, FPV drones, and ATGM strikes;
Any threat, authorization, or announcement of force that has not been executed.

Any munition that is intercepted or destroyed before impact does not constitute a qualifying military action. Debris, fragments, or any wreckage from intercepted munitions that land on Israel or Iran do not constitute a military action regardless of any damage incurred.

A military action will be considered to impact Israel or Iran if it directly impacts the terrestrial territory of Israel or Iran, including any internal waters. Maritime territory and airspace are not encompassed. Where territorial borders are disputed, all territory claimed by and under the de facto control of the relevant state as of market creation will qualify.

The occurrence, attribution, and timing of a qualifying military action will be primarily determined based on a consensus of information available from the resolution sources. Where multiple sources conflict regarding the occurrence, attribution, or timing of a relevant military action, this market will remain open until the earlier of: i) the confirmation of the occurrence, attribution, and timing of the action based on a consensus of information available from the resolution sources or ii) 3 full calendar days (IRST) from the date of the first credibly reported evidence of the action. If this period would extend past the end date, this market will remain open to allow for 3 full calendar days to pass. If, at the end of the third calendar day, conflicting reports remain as to the occurrence, attribution, or timing of the action, this market will resolve based on the totality of information available from the resolution sources at that time. No single statement, denial, or presentation of evidence will govern where it is contradicted by the totality of information.

The resolution sources for this market will be official information from the governments and militaries of Israel and Iran and credible reporting.

## 32. Will the highest temperature in Wellington be 19°C on December 7?

- id 7596530 · lane weather · created 2026-12-05 · resolves 2026-12-07 (1.9 days)
- event: Highest temperature in Wellington on December 7?
- the event's other outcomes: 14°C or below, 15°C, 16°C, 17°C, 18°C, 20°C, 21°C, 22°C, 23°C, 24°C or higher
- resolution source: https://aviationweather.gov/api/data/metar?ids=NZWN&format=raw&date=2026-12-07T14:00:00Z&hours=30

Rules:

This market will resolve to the temperature range that contains the highest temperature reported at Wellington Intl Airport (NZWN) on 7 Dec '26.

The qualifying value is the highest temperature reported in the hourly temperature remark of any routine (METAR) observation for Wellington Intl Airport (NZWN) on that date, in tenths of a degree Celsius as reported. A report whose line begins with SPECI is a special observation and does not count. Every other report is routine, including one issued off the nominal hour and one that carries no METAR or SPECI label.

For How to Read the METAR Report, see: https://polymarket-upload.s3.us-east-2.amazonaws.com/market_products/Weather/How+to+Read+the+METAR+Report.pdf

The hourly temperature remark is the group beginning with the letter T followed by exactly eight digits. After the T, one digit for sign (0 positive, 1 negative) and three for tenths of a degree Celsius give the temperature; the following four are the dew point and are not used. T01390133 is 13.9°C; T10171022 is −1.7°C.

If a routine observation does not carry the hourly temperature remark, the temperature group in the body of that observation governs for that observation, in whole degrees Celsius as reported. It appears as temperature and dew point separated by a slash, with M marking a negative value: 18/12 is 18°C; M11/M17 is −11°C. An observation that reports no temperature in either place is disregarded.

Each market in this event states its range in whole degrees Celsius. The qualifying value is rounded to the nearest whole degree, with a value ending in exactly half rounded up to the next higher whole degree, and that whole Celsius value determines which range contains it. For example, 13.9°C counts as 14°C; 17.4°C counts as 17°C; 16.5°C counts as 17°C; −1.7°C counts as −2°C; −8.5°C counts as −8°C.

An observation counts if its time stamp, converted to the station's local time (including any daylight-saving shift in effect), falls on the observation date.

This market will resolve at the issuance of the first METAR observation for the station on the day following the observation date or by 11:59 PM ET on the day following the observation date, whichever comes first. Resolution is determined from the observations the resolution source shows for the observation date.

In the event that the Aviation Weather Center has published no routine observation reporting a temperature for the observation date by 11:59 PM ET on the day following the observation date, the Weather Underground Daily Observations table will be used as the resolution source. In the event that neither source has published data sufficient to determine a temperature for the observation date by 11:59 PM ET on the day following the observation date, this market will resolve to the lowest bracket.

The report the resolution source shows for a given observation time is the one that counts, whether or not it is marked as a correction (COR). Changes to observations within this market's timeframe will be considered until the first datapoint for the following date has been published, after which any alterations will not be considered. Where the first routine observation for the following date is published before that deadline, resolution is determined from a read taken after it. Where it is not, resolution is determined from a read taken at that deadline.

In the case that the Resolution Source publishes data, sufficient to settle a Market, that is clearly erroneous and the result of technical or operational error, or of unauthorized interference with the Resolution Source or its data, the Market may remain open for a period of up to seven (7) calendar days (ET) from the time of the original release, in anticipation of a correction by the Resolution Source. If the Resolution Source publishes a corrected value within that period, that value will be eligible for resolution. If no corrected value is published within that period, Polymarket will issue a Clarification to determine whether the originally published value may be eligible for resolution, or whether other action is required to preserve the orderly functioning of the Market.

The resolution source for this market will be the routine observations for Wellington Intl Airport (NZWN) published here:
https://aviationweather.gov/api/data/metar?ids=NZWN&format=raw&date=2026-12-07T14:00:00Z&hours=30

## 33. Will no qualifying US-Iran senior diplomatic meeting take place by December 31, 2026?

- id 4867865 · lane geopolitics · created 2026-09-22 · resolves 2027-01-01 (26.6 days)
- event: Where will the next US-Iran senior diplomatic meeting take place...?
- the event's other outcomes: Austria, Egypt, Iran, Iraq, Italy, Kazakhstan, Oman, Other, Other - Europe, Other - Middle East/North Africa, Pakistan, Qatar, Russia, Saudi Arabia, Switzerland, Turkey, UAE, USA
- resolution source: https://www.aljazeera.com/news/2026/6/22/us-iran-agree-on-roadmap-towards-final-deal-in-switzerland-talks

Rules:

On June 22, the first round of U.S.-Iran diplomatic talks in Switzerland concluded, with mediators reporting progress toward a roadmap for a final deal and follow-on technical talks expected to continue (see: https://www.aljazeera.com/news/2026/6/22/us-iran-agree-on-roadmap-towards-final-deal-in-switzerland-talks).

This market will resolve according to the country in which the next direct or indirect senior-level diplomatic meeting between the United States and Iran begins by December 31, 2026, 11:59 PM ET.

A diplomatic meeting occurs when representatives of both listed countries who are acting in an official capacity and are authorized to engage in diplomacy on behalf of their respective governments or governing authorities deliberately meet for the purpose of diplomacy or negotiation. A qualifying meeting need not result in any agreement, joint statement, or further engagement.

A diplomatic meeting is senior-level if each listed entity is represented by a head of state, a head of government, or a vice president; a foreign minister; a minister of cabinet rank; the secretary or head of a national security council; the presiding officer of a national legislature; a special envoy; or another individual designated by the head of state or head of government to conduct diplomatic negotiations on their behalf. Individuals authorized only for technical, implementation, monitoring, staff-level, preparatory, or working-group-level talks will not be considered designated to conduct diplomatic negotiations on behalf of the head of state or head of government. This definition includes, but is not limited to, all of the following individuals: for the United States, Donald Trump, JD Vance, Marco Rubio, Scott Bessent, Steve Witkoff and Jared Kushner; and for Iran, Mojtaba Khamenei, Masoud Pezeshkian, Abbas Araghchi and Mohammad Bagher Ghalibaf. In each case, a qualifying representative must participate in the meeting.

A direct meeting refers to a diplomatic meeting where the representatives of both countries directly interact with each other in person. Meetings conducted through translators qualify, provided direct, face-to-face communication occurs. An indirect meeting refers to a meeting conducted indirectly through designated mediators or facilitators. A qualifying indirect meeting must meet both of the following criteria (i) the designated intermediaries act with the knowledge and authorization of both entities; (ii) representatives of both entities are physically present in the same facility, venue, or city as part of a single organized round of talks convened for the purpose of diplomatic engagement, with the intermediary conveying communications between the representatives or delegations on the same day. “The same day” means the same calendar day local time at the meeting location.

Sessions, proceedings, or convenings of standing international organizations, treaty bodies, or recurring multilateral summits or conferences (e.g., the United Nations General Assembly, G7, and G20 summits) do not qualify, unless a qualifying and deliberate diplomatic meeting between representatives of the listed countries is separately held alongside such a convening.

The following do not qualify as either a direct or indirect diplomatic meeting: chance encounters; standalone exchanges limited to greetings, courtesies, or photo opportunities; meetings conducted remotely, by telephone, or by any other means where the relevant representatives are not physically present at the same facility, venue, or city on the same day; discussions involving persons not authorized to engage in diplomacy or negotiation on behalf of their respective governments.

If a qualifying senior-level diplomatic meeting occurs in more than one country, resolution will be based on the country where the first qualifying senior-level diplomatic session begins.

If the next qualifying senior-level diplomatic meeting begins in any country in the Middle East or North Africa other than the listed options, this market will resolve to “Other - Middle East/North Africa.”

If the next qualifying senior-level diplomatic meeting begins in any country in Europe other than the listed options, this market will resolve to “Other - Europe.”

For purposes of this market, countries’ regions will be determined based on the U.S. State Department’s regional classifications in the “Countries and Areas List” (https://www.state.gov/countries-and-areas-list). Any country classified as part of “Europe and Eurasia” will be considered to be in Europe. Any country classified as part of “Near East (Middle East and North Africa)” will be considered to be in the Middle East/North Africa.

If the next qualifying senior-level diplomatic meeting begins in any unlisted country that is not classified in either specified region, this market will resolve to “Other.”

If no qualifying senior-level diplomatic meeting begins by December 31, 2026, 11:59 PM ET, this market will resolve to “No Meeting by December 31.”

The resolution sources for this market will be official information from the governments of the United States and Iran, and a consensus of credible reporting.

## 34. Pete Hegseth out as Secretary of Defense by December 31?

- id 1811265 · lane politics · created 2026-03-31 · resolves 2027-01-01 (26.6 days)
- event: Pete Hegseth out as Secretary of Defense by...
- the event's other outcomes: June 30, 2027

Rules:

This market will resolve to “Yes” if Pete Hegseth ceases to be U.S. Secretary of Defense for any period of time between market creation and the specified date (ET). Otherwise, this market will resolve to “No”.

An announcement of Pete Hegseth's resignation/removal before this market's end date will immediately resolve this market to "Yes", regardless of when the announced resignation/removal goes into effect.

The resolution source for this market will be official information from Pete Hegseth and the U.S. government; however, a consensus of credible reporting may also be used.

## 35. US x Iran Effective Ceasefire by December 31?

- id 6831497 · lane geopolitics · created 2026-11-08 · resolves 2026-12-31 (26.3 days)
- event: US x Iran Effective Ceasefire begins by...? (2 week pause)
- the event's other outcomes: November 22, November 30

Rules:

This market will resolve to “Yes” if a continuous 14-day period during which the United States does not take a qualifying military action against Iran is completed, where the first day of that period is between market creation and the specified date (Iran Standard Time). Otherwise, this market will resolve to “No.”

The first day of the 14-day period will be the calendar date (Iran Standard Time) after the most recent qualifying military action. Military actions occurring before market creation are not qualifying military actions. Where no qualifying military action has occurred after market creation, the first day of the 14-day period will be the date of market creation (Iran Standard Time). The period runs through 11:59 PM Iran Standard Time on the 14th calendar day.

A qualifying military action refers to an air strike or a surface-to-surface missile strike, initiated by the United States, that directly impacts Iran. An air strike includes bombs, air-to-surface missiles, and air-launched drones. A surface-to-surface missile strike includes one-way attack drones and surface-to-surface missiles such as cruise or ballistic missiles.

The following actions do not constitute a qualifying military action:
Munitions destroyed or intercepted before impact;
Surface-to-air missile strikes;
Small-arms fire;
Ground incursions;
Cyber operations;
Naval gunfire and artillery fire;
Howitzers, artillery pieces, mortars, and rocket artillery (e.g. MLRS systems);
Minor surface-to-surface strikes, including short range loitering munitions, FPV drones, and ATGM strikes;
Any threat, authorization, or announcement of force that has not been executed.

Any munition that is intercepted or destroyed before impact does not constitute a qualifying military action. Debris, fragments, or any wreckage from intercepted munitions that land on Iran do not constitute a military action regardless of any damage incurred.

“Iran” refers to the terrestrial territory of Iran, including its internal waters. Iran’s maritime territory and airspace are not encompassed. Where territorial borders are disputed, all territory claimed by and under the de facto control of Iran as of market creation will qualify.

The occurrence, attribution, and timing of a qualifying military action will be primarily determined based on a consensus of information available from the resolution sources. To allow for the reporting of any qualifying military action occurring within a 14-day period, that period will not be considered completed until 11:59 PM Iran Standard Time on the third calendar date following its 14th day; only qualifying military actions occurring within the 14-day period will be considered for that period. If multiple sources conflict regarding the occurrence, attribution, or timing of a potentially-qualifying incident at that time, the incident will be adjudicated based on the totality of information available from the resolution sources at that time. No single statement, denial, or presentation of evidence will govern where it is contradicted by the totality of information.

The resolution sources for this market will be official information from the governments and militaries of the United States and Iran and a consensus of credible reporting.

Clarifications:

- {'adapterAddress': '0x65070BE91477460D8A7AeEb94ef92fe056C2f2A7', 'clearBook': True, 'content': "We're aware of the dispute on this market. If a clarification is to be issued, it will be at 6 PM ET on December 4. If no statement is issued at that time, then there will be no clarification from the Polymarket Team. The order book will be cleared at 6 PM ET, regardless of whether a clarification is made.", 'createdAt': '2026-12-04T21:52:58.899535Z', 'eventId': 1337182, 'id': 47444, 'marketId': 6831497, 'notifyDiscord': True, 'questionId': '0xd8bdd4b75eea591479a942ec64c84fafd9b14eb25ce3619ad79c57c0b645091a', 'queuedAt': '2026-12-04T21:53:00.847143Z', 'scheduledFor': '2026-12-04T21:49:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0x939f077c916f3c01a001824be2c3cd0dde7914a714ed1a453ed0b754b2d6b593', 'txTimestamp': '2026-12-04T21:53:07.610637Z'}
- {'adapterAddress': '0x65070BE91477460D8A7AeEb94ef92fe056C2f2A7', 'clearBook': True, 'content': 'Per the rules, “A qualifying military action refers to an air strike or a surface-to-surface missile strike, initiated by the United States, that directly impacts Iran.”\n\nThe New York Times reported on December 2, 2026, citing US officials, that “Over the past 10 days, American warplanes have struck Iranian air defense missile sites and cruise missile launch sites along the strait almost every other day” (see: https://www.nytimes.com/2026/12/02/us/politics/iran-trump-iran-war-hormuz.html).\n\nThis constitutes a consensus of credible reporting that a qualifying military action occurred on at least two dates on or after November 22, 2026 (Iran Standard Time). No 14-day period may begin before November 24, 2026 (Iran Standard Time). This report does not conclusively establish the occurrence of any later military action; military actions occurring on or after November 24 must be separately established through the resolution sources.', 'createdAt': '2026-12-04T22:00:19.574178Z', 'eventId': 1337182, 'id': 47447, 'marketId': 6831497, 'notifyDiscord': True, 'questionId': '0xd8bdd4b75eea591479a942ec64c84fafd9b14eb25ce3619ad79c57c0b645091a', 'queuedAt': '2026-12-04T23:00:01.443636Z', 'scheduledFor': '2026-12-04T23:00:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0xaf102cf4c16d23f394f6a0bd78673491fe3f187857d4d6d7403607bdcdda23a5', 'txTimestamp': '2026-12-04T23:00:09.261672Z'}

## 36. Marco Rubio out as Secretary of State by December 31, 2026?

- id 6723101 · lane politics · created 2026-11-05 · resolves 2027-01-01 (26.6 days)
- event: Marco Rubio out as Secretary of State by...?
- the event's other outcomes: March 31, 2027

Rules:

This market will resolve to “Yes” if Marco Rubio ceases to be U.S. Secretary of State for any period of time between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to “No”.

An announcement of Marco Rubio's resignation/removal by this market's end date will immediately resolve this market to "Yes", regardless of when the announced resignation/removal goes into effect.

The resolution source for this market will be official information from Marco Rubio and the U.S. government; however, a consensus of credible reporting may also be used.

## 37. Will there be 9 earthquakes of 5.5 or above magnitude worldwide?

- id 7402464 · lane weather · created 2026-11-27 · resolves 2026-12-06 (1.4 days)
- event: How many 5.5 or above earthquakes worldwide November 30 - December 6?
- the event's other outcomes: 7, 8, 10, 11, 12, 13, more than 13, ≤6
- resolution source: https://earthquake.usgs.gov/earthquakes/search/

Rules:

This market will resolve according to the total number of earthquakes with a magnitude of 5.5 or higher that occur anywhere on Earth between November 30, 2026, 12:00 AM UTC and December 6, 2026, 11:59 PM UTC.

The resolution source for this market is the United States Geological Survey (USGS) Earthquake Hazards Program, with the minimum magnitude set to 5.5 and the date parameters set to the relevant dates for this market's timeframe (https://earthquake.usgs.gov/earthquakes/search/).

If an earthquake of substantial size has occurred within this market's timeframe but not yet appeared on the resolution source, this market may remain open until 48 hours after the market's closing time, or until the earthquake in question otherwise appears on the resolution source. If such an earthquake has not appeared on the resolution source by that time, another credible resolution source will be used.

This market may not resolve until the timeframe of this market has concluded. If a qualifying earthquake has been recorded on the final day, this market may remain open for 24 hours to allow for revisions to the recorded magnitude. After 24 hours, this market will resolve according to the latest provided data.

If no earthquake data for this market's timeframe has been published on the resolution source by 48 hours after the market's closing time, this market will resolve to the lowest bracket.

## 38. Israel x Iran ceasefire continues through December 11?

- id 7485810 · lane geopolitics · created 2026-11-30 · resolves 2026-12-12 (6.6 days)
- event: Israel x Iran ceasefire continues through...?
- the event's other outcomes: December 2, December 3, December 4, December 5, December 6, December 15, December 18, December 25, December 31

Rules:

This market will resolve to "Yes" if a state of ceasefire remains in effect between Israel and Iran through the listed date, 11:59 PM Iran Standard Time (IRST). Otherwise this market will resolve to “No”.

A state of ceasefire will be considered to no longer be in effect between Israel and Iran if either Israel or Iran takes a qualifying military action against the other country between market creation and the listed date, 11:59 PM IRST.

A qualifying military action refers to an air strike or a surface-to-surface missile strike, initiated by Israel or Iran, that directly impacts the other country. An air strike includes bombs, air-to-surface missiles, and air-launched drones. A surface-to-surface missile strike includes one-way attack drones and surface-to-surface missiles such as cruise or ballistic missiles.

The following actions do not constitute a qualifying military action:
Munitions destroyed or intercepted before impact;
Surface-to-air missile strikes;
Small-arms fire;
Ground incursions;
Cyber operations;
Naval gunfire and artillery fire;
Howitzers, artillery pieces, mortars, and rocket artillery (e.g. MLRS systems);
Minor surface-to-surface strikes, including short range loitering munitions, FPV drones, and ATGM strikes;
Any threat, authorization, or announcement of force that has not been executed.

Any munition that is intercepted or destroyed before impact does not constitute a qualifying military action. Debris, fragments, or any wreckage from intercepted munitions that land on Israel or Iran do not constitute a military action regardless of any damage incurred.

A military action will be considered to impact Israel or Iran if it directly impacts the terrestrial territory of Israel or Iran, including any internal waters. Maritime territory and airspace are not encompassed. Where territorial borders are disputed, all territory claimed by and under the de facto control of the relevant state as of market creation will qualify.

The occurrence, attribution, and timing of a qualifying military action will be primarily determined based on a consensus of information available from the resolution sources. Where multiple sources conflict regarding the occurrence, attribution, or timing of a relevant military action, this market will remain open until the earlier of: i) the confirmation of the occurrence, attribution, and timing of the action based on a consensus of information available from the resolution sources or ii) 3 full calendar days (IRST) from the date of the first credibly reported evidence of the action. If this period would extend past the end date, this market will remain open to allow for 3 full calendar days to pass. If, at the end of the third calendar day, conflicting reports remain as to the occurrence, attribution, or timing of the action, this market will resolve based on the totality of information available from the resolution sources at that time. No single statement, denial, or presentation of evidence will govern where it is contradicted by the totality of information.

The resolution sources for this market will be official information from the governments and militaries of Israel and Iran and credible reporting.

## 39. Will "Avengers: Doomsday" Opening Weekend Box Office be between 360m and 400m?

- id 6439063 · lane culture · created 2026-10-30 · resolves 2026-12-20 (14.9 days)
- event: "Avengers: Doomsday" Opening Weekend Box Office
- the event's other outcomes: 260m-300m, 300m-340m, 340m-360m, 400m+, <260m

Rules:

This market will resolve according to how much "Avengers: Doomsday" will gross domestically on its 3-day opening weekend (December 18 - 20).

This market will resolve as soon as a final (i.e., not studio estimates) opening weekend figure is available, and no later than January 20, 2027, 11:59 PM ET. The primary resolution source is the opening weekend figure in the "Weekend Box Office Performance" table on the "Box Office" tab of this movie's The Numbers (https://www.the-numbers.com/) page. If The Numbers does not have a final figure by January 20, 2027, 11:59 PM ET, this market will resolve according to the "Weekend" figure for the movie's first weekend on the "Domestic Weekend" tab of this movie's Box Office Mojo (https://www.boxofficemojo.com/) release page.

If neither source has a final figure by January 20, 2027, 11:59 PM ET, this market will resolve according to the figure The Numbers reports at that time, or, if The Numbers reports none, the figure Box Office Mojo reports at that time. If neither source reports any figure by January 20, 2027, 11:59 PM ET, this market will resolve to the lowest bracket. If "Avengers: Doomsday" is not released by January 20, 2027, 11:59 PM ET, this market will resolve to the lowest bracket.

If the reported value falls exactly between two brackets, then this market will resolve to the higher range bracket.

This market will resolve according to the figure for the 3-day weekend (which typically includes Thursday's previews), regardless of whether domestic refers to only the USA, or to USA and Canada, etc.

Clarifications:

- {'adapterAddress': '0x69c47De9D4D3Dad79590d61b9e05918E03775f24', 'clearBook': False, 'content': 'This market’s rules have been updated for clarity.', 'createdAt': '2026-11-10T22:43:25.476144Z', 'eventId': 1285841, 'id': 30777, 'marketId': 6439063, 'negRiskRequestId': '0xe631f384c6b8718eee4c460d4b00455040dca17c9e38721f5ab0c2d0f06374cf', 'notifyDiscord': False, 'questionId': '0x32a89385e38f1791ed662cd571f158dec053d9138bd3ba1f7391cde816b38704', 'queuedAt': '2026-11-10T22:44:08.034115Z', 'scheduledFor': '2026-11-10T22:44:00Z', 'showInFrontend': True, 'state': 'success', 'txHash': '0x4cde7616cfb0060763f644d53a1713603147e137383a4e81beead47f53b0c532', 'txTimestamp': '2026-11-10T22:44:08.034115Z'}

## 40. Will the highest temperature in London be 8°C on December 7?

- id 7596455 · lane weather · created 2026-12-05 · resolves 2026-12-07 (1.9 days)
- event: Highest temperature in London on December 7?
- the event's other outcomes: 4°C or below, 5°C, 6°C, 7°C, 9°C, 10°C, 11°C, 12°C, 13°C, 14°C or higher
- resolution source: https://aviationweather.gov/api/data/metar?ids=EGLC&format=raw&date=2026-12-08T03:00:00Z&hours=30

Rules:

This market will resolve to the temperature range that contains the highest temperature reported at London City Airport (EGLC) on 7 Dec '26.

The qualifying value is the highest temperature reported in the hourly temperature remark of any routine (METAR) observation for London City Airport (EGLC) on that date, in tenths of a degree Celsius as reported. A report whose line begins with SPECI is a special observation and does not count. Every other report is routine, including one issued off the nominal hour and one that carries no METAR or SPECI label.

For How to Read the METAR Report, see: https://polymarket-upload.s3.us-east-2.amazonaws.com/market_products/Weather/How+to+Read+the+METAR+Report.pdf

The hourly temperature remark is the group beginning with the letter T followed by exactly eight digits. After the T, one digit for sign (0 positive, 1 negative) and three for tenths of a degree Celsius give the temperature; the following four are the dew point and are not used. T01390133 is 13.9°C; T10171022 is −1.7°C.

If a routine observation does not carry the hourly temperature remark, the temperature group in the body of that observation governs for that observation, in whole degrees Celsius as reported. It appears as temperature and dew point separated by a slash, with M marking a negative value: 18/12 is 18°C; M11/M17 is −11°C. An observation that reports no temperature in either place is disregarded.

Each market in this event states its range in whole degrees Celsius. The qualifying value is rounded to the nearest whole degree, with a value ending in exactly half rounded up to the next higher whole degree, and that whole Celsius value determines which range contains it. For example, 13.9°C counts as 14°C; 17.4°C counts as 17°C; 16.5°C counts as 17°C; −1.7°C counts as −2°C; −8.5°C counts as −8°C.

An observation counts if its time stamp, converted to the station's local time (including any daylight-saving shift in effect), falls on the observation date.

This market will resolve at the issuance of the first METAR observation for the station on the day following the observation date or by 11:59 PM ET on the day following the observation date, whichever comes first. Resolution is determined from the observations the resolution source shows for the observation date.

In the event that the Aviation Weather Center has published no routine observation reporting a temperature for the observation date by 11:59 PM ET on the day following the observation date, the Weather Underground Daily Observations table will be used as the resolution source. In the event that neither source has published data sufficient to determine a temperature for the observation date by 11:59 PM ET on the day following the observation date, this market will resolve to the lowest bracket.

The report the resolution source shows for a given observation time is the one that counts, whether or not it is marked as a correction (COR). Changes to observations within this market's timeframe will be considered until the first datapoint for the following date has been published, after which any alterations will not be considered. Where the first routine observation for the following date is published before that deadline, resolution is determined from a read taken after it. Where it is not, resolution is determined from a read taken at that deadline.

In the case that the Resolution Source publishes data, sufficient to settle a Market, that is clearly erroneous and the result of technical or operational error, or of unauthorized interference with the Resolution Source or its data, the Market may remain open for a period of up to seven (7) calendar days (ET) from the time of the original release, in anticipation of a correction by the Resolution Source. If the Resolution Source publishes a corrected value within that period, that value will be eligible for resolution. If no corrected value is published within that period, Polymarket will issue a Clarification to determine whether the originally published value may be eligible for resolution, or whether other action is required to preserve the orderly functioning of the Market.

The resolution source for this market will be the routine observations for London City Airport (EGLC) published here:
https://aviationweather.gov/api/data/metar?ids=EGLC&format=raw&date=2026-12-08T03:00:00Z&hours=30

## 41. Will Satoshi move any Bitcoin in 2026?

- id 1144471 · lane crypto · created 2026-01-09 · resolves 2027-01-01 (26.6 days)
- event: Will Satoshi move any Bitcoin by...?
- the event's other outcomes: December 31, 2027, June 30, 2027
- resolution source: https://intel.arkm.com/explorer/entity/satoshi-nakamoto

Rules:

This market will resolve to “Yes” if any wallet labeled as belonging to Satoshi Nakamoto on Arkham’s Intel Explorer shows an “Outflow” or “Swaps” transaction at any time between January 9, 2026, 1:00 PM ET and December 31, 2026, 11:59 PM ET. Otherwise, this market will resolve to “No.”

The resolution source for this market is Arkham’s Intel Explorer, specifically the entity page for Satoshi Nakamoto available at https://intel.arkm.com/explorer/entity/satoshi-nakamoto

If Arkham becomes permanently unavailable, this market will resolve based on a consensus of credible sources.

## 42. Jensen Huang announced resignation or removal again by December 31, 2026?

- id 7287077 · lane tech · created 2026-11-23 · resolves 2027-01-01 (26.6 days)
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

## 43. Will Justin Bieber have the greatest number of monthly Spotify listeners this month?

- id 7575408 · lane culture · created 2026-12-04 · resolves 2026-12-31 (26.1 days)
- event: Top Spotify Artist in December?
- the event's other outcomes: Ariana Grande, Bad Bunny, Billie Eilish, Bruno Mars, Coldplay, Drake, Ed Sheeran, Lady Gaga, Mariah Carey, Michael Jackson, Rihanna, Shakira, Taylor Swift, The Weeknd

Rules:

This market will resolve according to the listed artist with the greatest number of monthly listeners according to Spotify on December 31, 2026, 12:00 PM ET.

The monthly listener count is listed on each artist's public Spotify profile. Only primary artist profiles will qualify; features or collaborations under another artist profile will not count towards the featured artist's total.

In the event of an exact tie for the number of monthly listeners, this market will resolve in favor of the listed artist whose name comes first in alphabetical order.

If Spotify is down at the listed time on the listed date, this market will resolve based on the most recent available data.

The resolution source for this market will be Spotify.

This market and these products have not been endorsed by Spotify. Any references to Spotify, Spotify charts, streaming data, or any associated marks are descriptive only and do not indicate an endorsement of this product or any affiliation between Spotify and Polymarket. Spotify and related marks are the property of Spotify AB and its group companies.

## 44. Russia military action against an EU country by December 31, 2026?

- id 4713962 · lane geopolitics · created 2026-09-19 · resolves 2027-01-01 (26.6 days)
- event: Russia military action against EU country by...?
- the event's other outcomes: December 31, 2027

Rules:

This market will resolve to "Yes" if Russia takes a qualifying military action against an EU member state between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to "No".

A qualifying military action refers to an air strike or a surface-to-surface missile strike, initiated by Russia, that directly impacts an EU member state. An air strike includes bombs, air-to-surface missiles, and air-launched drones. A surface-to-surface missile strike includes one-way attack drones and surface-to-surface missiles such as cruise or ballistic missiles.

The qualifying military action must be carried out by the armed forces of Russia. Actions carried out by private military contractors, mercenaries, proxy forces, or the armed forces of any other state, including Belarus, will not qualify.

An "EU member state" refers to any of the 27 member states of the European Union as of market creation: Austria, Belgium, Bulgaria, Croatia, Cyprus, Czechia, Denmark, Estonia, Finland, France, Germany, Greece, Hungary, Ireland, Italy, Latvia, Lithuania, Luxembourg, Malta, Netherlands, Poland, Portugal, Romania, Slovakia, Slovenia, Spain, and Sweden.

The following actions do not constitute a qualifying military action:
Munitions destroyed or intercepted before impact;
Surface-to-air missile strikes;
Small-arms fire;
Ground incursions;
Cyber operations;
Naval gunfire and artillery fire;
Howitzers, artillery pieces, mortars, and rocket artillery (e.g. MLRS systems);
Minor surface-to-surface strikes, including short range loitering munitions, FPV drones, and ATGM strikes;
Sabotage, arson, or other covert acts not carried out with the munitions described above;
Any threat, authorization, or announcement of force that has not been executed.

Any munition that is intercepted or destroyed before impact does not constitute a qualifying military action. Debris, fragments, or any wreckage from intercepted munitions that land on an EU member state do not constitute a military action regardless of any damage incurred.

Munitions that enter the territory of an EU member state in the course of a Russian attack on a non-EU country, including Ukraine, will not qualify unless a consensus of information available from the resolution sources indicates that the munition was directed at a target within the EU member state. A strike on an EU member state that is claimed by the Russian government or military will qualify.

The territory of an EU member state refers to its terrestrial territory, including its internal waters. Maritime territory and airspace are not encompassed. Territories of member states to which the EU treaties do not apply, including Greenland, the Faroe Islands, and the overseas countries and territories associated with the EU, will not qualify. Where territorial borders are disputed, all territory claimed by and under the de facto control of the EU member state as of market creation will qualify.

The occurrence, attribution, and timing of a qualifying military action will be primarily determined based on a consensus of information available from the resolution sources. Where multiple sources conflict regarding the occurrence, attribution, or timing of a relevant military action, this market will remain open until the earlier of: i) the confirmation of the occurrence, attribution, and timing of the action based on a consensus of information available from the resolution sources or ii) 3 full calendar days (ET) from the date of the first credibly reported evidence of the action. If this period would extend past the end date, this market will remain open to allow for 3 full calendar days to pass. At the end of the third calendar day, if conflicting reports remain, the incident will be adjudicated based on the totality of information available from the resolution sources at that time. No single statement, denial, or presentation of evidence will govern where it is contradicted by the totality of information.

The resolution sources for this market will be official information from the governments and militaries of Russia and the relevant EU member state, official information from NATO and the European Union, and a consensus of credible reporting.

## 45. US announces end of Iranian blockade by December 31, 2026?

- id 3128886 · lane geopolitics · created 2026-07-27 · resolves 2027-01-01 (26.6 days)
- event: US announces end of Iranian blockade by...?
- the event's other outcomes: December 15, February 28, January 31, March 31

Rules:

On July 13, 2026, Trump announced the United States would reinstate its naval blockade of Iran, targeting Iranian ships and customers.

This market will resolve to “Yes” if the United States government, or an authorized representative of the United States government, publicly and officially announces the end, termination, lifting, or suspension of the United States’ naval blockade on Iranian ships and ships of Iranian customers, between market creation and the specified date, 11:59 PM ET. Otherwise, this market will resolve to “No”.

An announcement qualifies if it communicates that the United States will generally cease blocking vessel traffic for Iranian ships and customers, including an announcement that the blockade will not take effect at all, even if some restrictions remain (for example, an imposition of fees). An announcement does not qualify if it reflects only a limited or partial change that stops short of a general end or suspension of the blockade, for example, an exemption for a specific vessel, cargo, or port.

A qualifying announcement must be a declarative statement of the United States government’s present termination or suspension of the blockade, previously-unannounced prior termination or suspension of the blockade, or definitive decision to terminate or suspend the blockade.

A qualifying announcement must clearly and unambiguously identify the end or suspension of the blockade. Statements that merely allude to, reference, or describe an end to the blockade, without clearly communicating it, do not qualify. The announcement need not use specific terminology or reference the end of a blockade by name; an announcement of a resumption of prior obligations, the maintenance of a status quo, or a return to a previously agreed baseline qualifies, provided the substantive policy of ending or suspending the blockade is clearly and unambiguously communicated.

A qualifying announcement must be made through official channels, by an individual acting in an official capacity. Statements made incidentally or informally in a context not intended for official communication do not qualify.

The following do not qualify:

Anonymous, unattributed, or leaked statements not confirmed as official;
Statements by persons not authorized to speak for the United States government;
Third-party speculation, analysis, or predictions that the United States government will announce or implement an end to the blockade;
Satirical, fabricated, hacked, or impersonated communications; and
Statements that describe a prospective, contingent, probable, or conditional end to the blockade rather than announcing a present and decided position.

Once a qualifying announcement is made, this market will resolve to “Yes” regardless of whether it is later reversed, or whether the blockade actually ends in practice.

Resolution will be based on official information from the United States government, including the President, the Department of Defense, the Department of State, and United States Central Command (CENTCOM), or the official representatives of the United States government.

## 46. Will "The Debut" be nominated for Best Picture at the 99th Academy Awards?

- id 3902573 · lane culture · created 2026-08-26 · resolves 2027-01-21 (46.4 days)
- event: Oscars 2027: Best Picture Nominations 
- the event's other outcomes: All of a Sudden, Avengers: Doomsday, Behemoth!, Digger, Disclosure Day, Dune: Part Three, Elsinore, Fatherland, Fjord, I Play Rocky, La Bola Negra, Michael, Obsession, Project Hail Mary, The Adventures of Cliff Booth, The Drama, The Invite, The Odyssey, The Social Reckoning, Wild Horse Nine, You Can See Everything
- resolution source: https://www.oscars.org/

Rules:

The Academy Awards are presented annually by the Academy of Motion Picture Arts and Sciences (AMPAS) to honor outstanding artistic and technical achievements in film. For the 99th Academy Awards in 2027, nominations are scheduled to be announced on January 21, followed by the ceremony on March 14, 2027.

This market will resolve to "Yes" if the listed film is nominated for the 99th Academy Award for Best Picture. If a film is not officially nominated for the Academy Award for Best Picture when the 2027 nominees are announced, the corresponding market will immediately resolve to "No".

If, for any reason, no nominations are declared by March 14, 2027, 11:59 PM ET,  this market will resolve to "No".

The primary resolution source for this market will be official information from the Academy Awards and AMPAS, including data from their website (e.g., https://www.oscars.org/) and the live broadcast of the award ceremony; however, a consensus of credible reporting may also be used.

## 47. Will Avengers: Doomsday be the top grossing movie of 2026?

- id 678416 · lane culture · created 2025-11-12 · resolves 2027-01-08 (33.6 days)
- event: Highest grossing movie in 2026?
- the event's other outcomes: Backrooms, Dune: Messiah, Hoppers, Jumanji 3, Michael, Minions & Monsters, Obsession, Project Hail Mary, Scream 7, Spider-Man: Brand New Day, Star Wars: The Mandalorian and Grogu, The Devil Wears Prada 2, The Hunger Games: Sunrise on the Reaping, The Odyssey, The Super Mario Galaxy Movie, Toy Story 5, Wicked: For Good, Wuthering Heights
- resolution source: https://www.boxofficemojo.com/year/2026/?grossesOption=calendarGrosses

Rules:

This market will resolve according to the title of the film with the highest 2026 gross according to the "Gross" column on https://www.boxofficemojo.com/year/2026/?grossesOption=calendarGrosses once data for December 31 is made available. 

Note: This market is about the movie's domestic calendar gross in 2026 - dates outside of 2026 will not count toward this movie's gross.

In the event of an exact tie the film that comes first alphabetically will be considered the winner.

If there is no final data available by January 7, 2027, 11:59 PM ET, another credible resolution source will be chosen.

## 48. Kimberly Powell announced resignation or removal by December 31, 2026?

- id 6975336 · lane tech · created 2026-11-11 · resolves 2027-01-01 (26.6 days)
- event: NVIDIA VP Kimberly Powell announced resignation or removal by...?

Rules:

This market will resolve to “Yes” if Kimberly Powell’s departure through resignation or removal as Vice President of Healthcare at NVIDIA is officially announced by December 31, 2026, 11:59 PM ET. Otherwise, this market will resolve to “No”.

The departure will be considered to be announced when Kimberly Powell, NVIDIA, or their authorized representatives publicly and definitively announce that Powell has resigned or been removed, or will resign or be removed, as Vice President of Healthcare at NVIDIA. Such an announcement will qualify regardless of when the specified person formally leaves the position; resignation includes retiring or stepping down from the position, including to take another role at NVIDIA, and removal includes dismissal or termination by NVIDIA. A change in the title of the position, including a promotion, will not be considered a departure if Powell continues to lead NVIDIA’s healthcare business.

Only announcements which are framed as announcing a departure through resignation or removal intended to be effective within 18 months of the date of the announcement will qualify (e.g., neither “I will leave office in 2 years,” nor “I will not be in office forever,” would qualify).

Announcements of temporary leaves of absence, dated suspensions, indefinite suspensions, administrative leaves, or other temporary changes to the specified person’s duties in the specified position do not qualify.

The following do not qualify as public and definitive announcements: statements that the specified person is considering or open to departing; conditional statements that the specified person will depart only if certain conditions are met; the announcement of an offer of resignation that requires acceptance and remains pending or has been refused; media reports that the specified person plans to depart; statements made in sarcasm or jest; and statements by persons other than the specified person, the relevant authority governing the specified position, or their respective authorized representatives.

If the specified person holds the specified position on a predefined term with a scheduled end date, only announcements that they will depart the position prior to the scheduled end of their term qualify.

If the specified person formally ceases to hold the specified position before the end of their scheduled term through such a departure without a qualifying announcement, the market will resolve to “Yes” if a qualifying resignation or removal occurs by the specified date, 11:59 PM ET. If the specified person ceases to hold the specified position by any other means, this market will resolve to “No”.

The primary resolution sources for this market will be official information from Kimberly Powell and NVIDIA; however, a consensus of credible reporting may also be used.

## 49. Will OpenRouter process less than 260T tokens the week of November 30?

- id 7308354 · lane tech · created 2026-11-24 · resolves 2026-12-07 (1.6 days)
- event: OpenRouter token usage week of November 30?
- the event's other outcomes: 260-270T, 270-280T, 280-290T, 290T+
- resolution source: https://openrouter.ai/rankings

Rules:

This market will resolve according to the total number of tokens processed on OpenRouter for the week of November 30 to December 6, 2026.

The total number of tokens is the weekly total displayed in the Top Models chart on OpenRouter's AI Model Rankings page (https://openrouter.ai/rankings#top-models). OpenRouter's weeks run from 12:00 AM UTC on Monday to 11:59 PM UTC on Sunday, and a week's figures continue to update until the following week's figures are first displayed.

This market will resolve according to the total displayed for the week of November 30 to December 6, 2026 once the figures for the week of December 7, 2026 are first displayed. If the figures for the week of December 7, 2026 have not been displayed by 11:59 PM ET on December 11, 2026, this market will resolve according to the total displayed for the week of November 30 to December 6, 2026 at that time.

This market will resolve based on the total as displayed on the chart, including any rounding applied by OpenRouter. If the displayed total falls exactly on the boundary between two brackets, this market will resolve to the higher bracket.

The resolution source for this market is https://openrouter.ai/rankings.

## 50. Will FUT Win the PGL Major Singapore 2026?

- id 6684992 · lane esports · created 2026-11-04 · resolves 2026-12-15 (9.6 days)
- event: PGL Major Singapore 2026: Winner
- the event's other outcomes: Aurora, Falcons, FURIA, G2, Legacy, MOUZ, Natus Vincere, Ninjas in Pyjamas, Spirit, THE ONE (1win), Vitality
- resolution source: https://www.hltv.org/events/8302/pgl-major-singapore-2026

Rules:

This market will resolve according to the winner of the PGL Major Singapore 2026, currently scheduled for November 24, 2026 to December 13, 2026.

If this tournament is postponed after January 12, 2027, 11:59 PM ET, canceled, or a winner has not been declared within this timeframe, this market will resolve to "Other."

If multiple teams are declared winner, this market will resolve in favor of the team whose listed team name comes first alphabetically.

The resolution source for this market will be HLTV (https://www.hltv.org/events/8302/pgl-major-singapore-2026); however, a consensus of credible reporting may also be used.
