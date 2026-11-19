# AI Declaration

Illustrative Q&A prepared from the midpoint report.

User: When we say 45-minute reachability, 45 minutes from where exactly? Like if I already walked 10 minutes to the bus does that count?
LLM: **The clock starts at the Census tract’s representative point.** The 45 minutes cover the full modeled trip:

- Walking to the first stop.
- Waiting for a scheduled departure and riding.
- Walking between nearby stops to transfer and waiting for the next service.

If the initial walk takes 10 minutes, there are 35 minutes left for the rest of the trip. Reachability is the share of study-network stops you can get to within that budget.

User: Why we start from a Census tract point instead of a transit stop? Wouldn’t the stop be an easier place to start?
LLM: Starting at a stop would assume the traveler has already reached transit. **A tract origin includes the cost of getting to the network**, which matters when comparing neighborhoods. A representative point gives each tract a consistent starting location, though people living in different parts of the tract may have different walks.

User: I’m confused about the 800 meters, 50 meters and 1.4 meters per second. Are these all doing the same thing?
LLM: They control three different parts of the model:

- **800 meters** determines which stops are eligible for the initial walk from the tract’s representative point.
- **50 meters** determines which nearby active stops can be linked by a walking transfer in the schedule-aware model.
- **1.4 meters per second** converts walking distance into time that counts against the 45-minute budget.

The radii describe which walks the model allows. The speed describes how much time those walks take.

User: We have two graphs, one for the stops and one for routes. Can you explain what an edge in each one actually means, because they both sounds like connections?
LLM: They represent different relationships:

- **Stop-level graph.** A directed edge links consecutive stops on a scheduled trip. Its direction represents the order the vehicle serves them.
- **Route-transfer graph.** An undirected edge links two routes if they share a stop or have stops close enough for a possible transfer.

The first graph describes movement between stops. The second describes which routes can connect. A route-transfer edge alone gives no departure or waiting time.

User: When there’s more than one GTFS file in a city, why do we need those source prefixes? Also why keep platforms separate if someone can transfer between them?
LLM: **A GTFS ID identifies something within its own feed.** Two datasets can reuse the same ID for different stops, routes, or trips. A source prefix keeps those records distinct when we combine feeds. Keeping platforms separate preserves which stop a trip serves. A walking link can represent a possible transfer between two platforms without treating them as the same stop.

User: What can we actually learn from GTFS and ACS together, since they aren’t even from the same time?
LLM: The sources describe different parts of the comparison:

- **GTFS** describes planned service for the selected study dates. It includes stops, routes, trips, stop times, and calendars.
- **ACS** provides tract estimates for household income and vehicle availability over 2020–2024.
- **Census tract boundaries** provide the geography for locating the origins.

Together they let us compare modeled access under the selected schedules with earlier neighborhood characteristics. They cannot tell us whether vehicles ran on time or how individual households traveled.

User: In New York the biggest component went from around 29% to almost all stops, so how come the reachability is nowhere close to that?
LLM: **Weak connectivity** asks whether stops are linked if we ignore edge direction. Adding nearby transfers between feeds can join previously separate parts of that graph. **Scheduled reachability** asks a tighter question. Can someone travel in the right direction, catch the departures and transfers, and arrive within 45 minutes? A stop can belong to the largest component and still be out of reach for that trip.

User: If a stop has a lot of connections, does that automatically mean it has high betweenness too? I mix these two up.
LLM: **Degree** counts a stop’s direct connections. **Betweenness** measures how often a stop lies on shortest paths between other stops. A stop with only a few connections can still have high betweenness if it links two parts of the network. These are structural measures. They do not directly tell us how many destinations a traveler can reach on a given timetable.

User: Sunday midnight means 12 a.m. at the start of Sunday right? What if a bus is technically on the Saturday schedule still?
LLM: Yes, the scenario starts at **Sunday 00:00**. A trip assigned to Saturday can keep running after the date changes. If it serves an eligible stop after midnight, a traveler starting on Sunday may still be able to board it. Looking only at trips assigned to the Sunday service day could miss those connections.

User: If the static graph uses travel times too, how come it gives way higher access? Is the whole difference just time waiting?
LLM: **The static model gives each edge a typical travel time** and lets a path use that edge without checking a departure. The scheduled model has to find a vehicle the traveler can catch at each boarding. A transfer may look fast on the static graph but become too slow if the connecting vehicle has just left. The gap reflects both the removal of timetable constraints and the use of typical edge times, so it cannot isolate waiting time by itself.

User: Noon and midnight are lower in all five. So can we write that morning is always easiest, or is that too much?
LLM: Keep the claim tied to the scenarios analyzed. **Weekday 8 a.m. had higher modeled reachability than weekday noon and Sunday midnight in all five study networks.** The weekday comparison uses two times on the selected Tuesday. The midnight comparison changes both time and service day, so it cannot isolate a time-of-day effect. These comparisons also do not establish a pattern for every date.

User: Chicago has the highest morning number, can I just call it the best transit system in our comparison?
LLM: Say that **Chicago had the highest weekday morning share of reachable study-network stops**, at 23.95%. Each percentage uses that city’s own set of stops from selected agencies. It describes access to those stops within 45 minutes, which is a narrower claim than ranking transit systems by how well they serve residents or connect them to jobs and services.

User: We already included all the stops, so what’s missing when we say they aren’t daily destinations? Stops are places too.
LLM: **A stop is a useful unit for measuring access to the transit network.** Counting reachable stops tells us how far someone can get through the network within the time budget. It gives each stop the same role as a destination, even though the places nearby may offer different opportunities. Reaching several stops on a corridor does not tell us how many jobs or services the traveler can access there.

User: Why make the income groups separately for every city then also weight by households? Aren’t we doing the same adjustment twice?
LLM: These steps answer different questions:

- **Within-city quintiles** determine which tracts belong to each group. A tract’s income is ranked against other tracts in the same city.
- **Household weighting** determines how much each tract contributes to its group’s average. A tract with more households contributes more to that average.

The same approach applies when grouping tracts by the share of households without vehicles.

User: I keep saying Chicago’s income gap is 6.78 percent, is that fine or what does percentage points do here?
LLM: Use **6.78 percentage points**. The report subtracts the reachability percentage of the lowest income quintile from that of the highest income quintile. A positive gap means the highest quintile had greater household-weighted reachability. A relative percent change would divide that difference by a baseline, which is a separate calculation.

User: The high no-vehicle tracts have more access everywhere but income goes both ways. How do we say this without sounding like transit is making people not buy cars?
LLM: Report the two patterns separately:

- **Vehicle availability.** Tracts with the highest shares of households without vehicles had higher modeled access than those with the lowest shares in all five cities at weekday 8 a.m.
- **Income.** The highest income quintile had higher modeled access in Boston, Chicago, and New York City. The direction reversed in Los Angeles and Seattle.

These are tract-level associations. They cannot establish how transit availability affects an individual household’s decision to own a vehicle.

User: When transfer radius increased from 50 to 100 meters the numbers go up. Does that mean 100 is more accurate and we should use it?
LLM: The comparison shows **sensitivity to the transfer rule**. The larger radius allows more possible walking links, and weekday morning reachability increased by about 1.7 to 5.9 percentage points across the five cities. To decide whether a radius is more realistic, we would need to assess whether people can actually walk between those stops. An increase in modeled access alone cannot answer that.

User: I see 60 matches in one section then 45 passes in another, are they checking the same thing or should we explain those separately?
LLM: Explain them separately because they check different steps:

- **The 60 connection checks** compare reconstructed timetable connections with the original GTFS records. They check whether the prepared connections preserve the sampled schedule information.
- **The 45 tract-time checks** compare routing results with an independent router for selected cases. They check agreement on the modeled travel calculations.

Both are checks on selected cases. Neither measures how long those journeys actually took in service.
