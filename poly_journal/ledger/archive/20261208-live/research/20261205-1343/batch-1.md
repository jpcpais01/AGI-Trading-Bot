# Blind market sheets, batch 1 of 5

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
