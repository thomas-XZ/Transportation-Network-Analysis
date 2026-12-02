# SI 608 Project Proposal

**Project Name: Reachability, Vulnerability, and Neighborhood Differences in Five U.S. Transit Networks**

## Project Members

- Zhihan Cen (zhihanc)
- Shiting Feng (fshiting)
- Xu Zhang (thomasxz)
- Zixiang Wang (zixiangw)

## Problem Definition and Motivation

- **Goal:** Compare scheduled transit reachability in New York City, Chicago, Los Angeles, Boston, and Seattle. Test how key transfer stops affect access and whether neighborhood conditions are associated with different access or disruption losses.
- **Why networks for this topic:** Lists of stops and routes do not show how trips connect or where transfers create bottlenecks. In our first graph, stops are nodes and consecutive stops on scheduled trips are directed edges labeled with route, mode, travel time, and trip frequency. In a second graph, routes are nodes. An edge means passengers could transfer between those routes at a shared station or nearby stops.
- **Motivation:** Two neighborhoods may have similar numbers of nearby stops but very different travel options because of service frequency and transfer points. A hub disruption may also affect neighborhoods differently, especially where many households have no vehicle.
- **Scope:** We will use schedules published by selected agencies in the [GTFS](https://gtfs.org/) format and Census tract estimates. We will study modeled access and disruptions, not actual delays or the travel choices of individual residents.



## Research Questions

1. **Reachability:** What share of destinations is reachable within 45 minutes at weekday 8 a.m., weekday noon, and Saturday midnight (12 a.m. Sunday)? We expect fewer reachable destinations when service is less frequent. Static paths should overstate access because they omit waiting.
2. **Network vulnerability:** Do removals of central transfer stops reduce connectivity and reachability more than removals of equal numbers of random stops? We expect larger losses from targeted removals.
3. **Neighborhood differences:** Within each city, does reachability differ between census tracts with lower versus higher incomes or shares of households without vehicles? We expect differences but will test their direction.
4. **Unequal disruption effects:** Do central-stop removals cause larger reachability losses in lower-income or higher no-vehicle tracts? We expect larger losses where residents have fewer alternative paths. No-vehicle households are a proxy for potential transit dependence, not observed riders.



## Datasets and Data Collection

- **GTFS Schedule datasets:** Download the agencies' ZIP files. [GTFS.org](https://gtfs.org/documentation/schedule/reference/) documents the format and does not host these datasets.
  - **New York:** [MTA schedule datasets](https://catalog.data.gov/dataset/mta-general-transit-feed-specification-gtfs-static-data) for subway and buses. Several ZIP files must be merged to build the full network.
  - **Chicago:** [CTA bus and rail dataset](https://www.transitchicago.com/developers/gtfs/).
  - **Los Angeles:** Separate [LA Metro bus](https://gitlab.com/LACMTA/gtfs_bus) and [rail](https://gitlab.com/LACMTA/gtfs_rail) datasets.
  - **Boston:** [MBTA dataset and field documentation](https://github.com/mbta/gtfs-documentation/blob/master/reference/gtfs.md).
  - **Seattle:** [King County Metro](https://metro.kingcounty.gov/gtfs/) and [Sound Transit](https://www.soundtransit.org/help-contacts/business-information/open-transit-data-otd/otd-downloads) datasets.
- **Network and time fields:** `stops.txt` supplies nodes, consecutive `stop_times.txt` entries supply edges, and routes, trips, and calendars add mode and time. These agency-wide datasets support many dated trips. We will report actual counts after download. Optional station, transfer, frequency, and shape fields will be used only where present. [MBTA documentation](https://github.com/mbta/gtfs-documentation/blob/master/reference/gtfs.md) lists `frequencies.txt` as absent. Scheduled data do not show ridership or delays.
- **Neighborhood data:** Use [2020–2024 ACS tract estimates](https://api.census.gov/data/2024/acs/acs5.html) for [total households and households without vehicles, B08201](https://api.census.gov/data/2024/acs/acs5/groups/B08201.html) and [median household income, B19013](https://api.census.gov/data/2024/acs/acs5/groups/B19013.html). [2024 TIGER/Line tract and city boundaries](https://www.census.gov/geographies/mapping-files/2024/geo/tiger-line-file.html) support geographic joins. The ACS period predates the 2026 service dates we plan to study.
- **Collection:** About 13 GTFS ZIPs, five state-level ACS API requests, and ten state boundary files need no scraping. At an assumed 100 MB per transit ZIP and 1 MB/s, transit transfer would take about 22 minutes. We budget two hours for retrieval and a day for initial checks, then update these estimates using measured sizes.



## Methodology and Analysis Plan

- **Build:** Validate IDs, calendars, and times after midnight. Harmonize platforms and IDs across ZIP files. Build directed stop and route-transfer graphs for each city.
- **Analyze networks:** For the stop-level graph, compare connected components, network efficiency, degree, and betweenness across cities, accounting for network size. For the route-transfer graph, calculate degree and betweenness centrality to identify important connecting routes. We will also examine whether stops with high betweenness or large disruption impacts tend to connect highly central routes. From tract origins, compute the share of sampled destination stops reachable within 45 minutes at the three departure times, including waiting and transfers. Compare with static shortest paths.
- **Simulate disruption:** Remove the top 1%, 3%, and 5% of stops by betweenness, then repeat with 30 random selections at each level. Recalculate connectivity and sampled reachability.
- **Connect to neighborhoods:** For each tract inside the city boundary, find stops within 800 meters of a representative tract point. A tract with no qualifying stop gets zero reachability. Compare household-weighted reachability and absolute and relative disruption losses between the highest and lowest within-city quintiles of income and no-vehicle share. Test other walking distances.



## Evaluation Plan

- **Data and routing checks:** Validate GTFS files and compare sample trip sequences with agency timetables and maps. Trace sample journeys by hand to verify waiting, riding, and transfer times. Confirm tract IDs and spatial joins, and report missing ACS estimates and tracts with no nearby stop.
- **Research comparisons:** For question 1, compare the three departure times with static paths. For question 2, compare targeted losses with the distribution from 30 random trials. For questions 3 and 4, report within-city gaps between high and low tract groups, with both baseline access and baseline-adjusted disruption loss.
- **Uncertainty and limits:** Inspect ACS margins of error and rerun comparisons with different stop-merging distances, walking radii, and sampled destinations. Report unstable results and runtime. No observed closure data provide ground truth for the simulations, and tract results cannot establish individual behavior or causation.



## Timeline and Work Allocation



### Timeline

All five cities follow the same five milestones in parallel. Work on each city advances as its data are ready. One member leads each milestone across cities, with help and review from the team.

1. **Data ready (Oct. 7–18), led by Zhihan Cen:** Archive and validate each city's GTFS files. Combine platforms where appropriate. Handle IDs consistently across ZIP files and standardize GTFS times, including those after midnight. Prepare the ACS socioeconomic data and Census tract boundaries. Document dates, counts, and data issues. **Deliverable: cleaned and consistently formatted GTFS data for each city, along with prepared ACS data and tract boundaries, ready for network construction and geographic mapping.**
2. **Networks and geography ready (Oct. 19–Nov. 1), led by Shiting Feng:** Build a directed stop graph and a route-transfer graph for each city, check sample routes, and compute structural measures. Link Census tract representative points to nearby transit stops and identify tracts without qualifying stops. Provide centrality rankings and network graphs that can be reused for vulnerability analysis. **Deliverable: both network graphs for each city, a table of structural measures, tract-to-stop mappings, and centrality rankings for subsequent analyses.**
3. **Reachability ready (Nov. 2–15), led by Xu Zhang:** Calculate each city's 45-minute reachability at the selected times and compare with static paths. Analyze baseline reachability across socioeconomic groups using the ACS data. Develop reusable time-dependent routing functions for the subsequent vulnerability simulations. **Deliverable: 45-minute reachability results for each city at the selected departure times, with static-path baseline results, socioeconomic accessibility comparisons, and reusable routing functions.**
4. **Vulnerability and synthesis ready (Nov. 16–Dec. 6), led by Zixiang Wang:** Run each city's stop-removal tests and sensitivity checks using the network graphs, centrality rankings, and routing functions developed in earlier milestones. Analyze accessibility losses across socioeconomic groups to address RQ4. Prepare comparative figures. **Deliverable: vulnerability and sensitivity results for each city, socioeconomic comparisons of disruption impacts, and comparative figures summarizing the final analyses.**
5. **Final report (Dec. 7-9), all members:** Each member completes the final report section corresponding to the milestone they led. All members then review and revise the complete report together. **Deliverable: completed final report ready for submission.**

Midpoint reviews are assigned **Oct. 28** and due **Nov. 18**. The final report is due **Dec. 9**.

## Backup Plan

- If one selected city, such as New York, fails data checks before midpoint review, retain at least four complete systems and deepen the analysis.
- If routing is too slow, reduce and document the origin sample.
- If transfer data are missing, use a stated walking rule and test other thresholds.
- If a tract lacks a valid ACS estimate or representative stop, report the exclusion or zero-stop result and test how it affects group comparisons.
- If tract routing becomes too costly, keep all four questions but use a fixed, stratified tract sample for repeated removal tests and report sampling uncertainty.

