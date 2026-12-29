# Day 10 · Pune maps

Start the app with [the local launcher](../README.md#run-locally-on-windows). The home page uses illustrative maps. Open a signed-in workspace to see database listings and forecasts.

## Partner walkthrough

1. In Availability, enable opportunities and save. Leave location consent off to try manual search first.
2. Open Trip map and select a Pune area. The circle shows the profile's straight-line travel limit. Select a ranked shift to see the orange pickup, expected pay, distance and openings. The green pin is your origin. Purple pins show the highest-ranked alternative at each other pickup. The dashed line shows straight-line distance. Toggle alternative pickups in the layer menu.
3. To try GPS, enable location consent in Availability and save. In Trip map select Browser GPS and click Get or refresh location. Allow the browser prompt on localhost or HTTPS. Repeat for a fresh fix. Denial or a reading outside the demo bounds uses the displayed manual area.
4. Browser readings go to the app for a preview and are never written to SQLite by this view. Saved profile uses the existing simulated location or home center. Marketplace and application eligibility always use the saved profile, so a preview can differ.
5. The route button sends both coordinates to the public OSRM service. Use manual areas for demos. A successful request draws a driving route for the current selection. Refreshing or changing the selection clears the result. Routing does not change the ranking, commute cost or eligibility. No live traffic or background tracking.
6. To withdraw consent, clear the checkbox in Availability and save. This deletes stored availability points. The location submitted for registration remains with the application.

### Compare pay after pickup

Choose a day and prioritize best match, highest hourly pay, highest take-home or nearest pickup. Pay sorting subtracts one-way straight-line travel cost. Hourly values use shift hours alone. Requesting a route shows a separate estimate using road distance. **Review in Marketplace** carries the selected shift into the review form. The marketplace rechecks eligibility against the saved profile and requires explicit submission.

## Approved company walkthrough

Register a warehouse, open Supply map, and choose a site, date and shift. The orange pin and circle mark the selected warehouse and radius. Blue pins mark other owned sites. **Focus on selected pickup** limits the map to that site and its area. The table still covers all areas. Toggle the forecast layer to isolate warehouses.

The available-now count respects travel limits and preferred shift. Forecast date changes area estimates and published requirements. Larger circles indicate more expected supply. Orange circles indicate staffing shortages and violet circles indicate no forecast shortfall. Hover for counts. Individual partner coordinates stay private.

Choose **Expected supply** or **Low supply**. A shortage heatmap appears when visible requirements exceed supply. The 14-day calendar shows supply minus requirements for each shift at the selected area. The map and calendar use the same scenario. See [range evaluation](intelligence/README.md) for coverage and assumptions.

## Verification

Run `.venv\Scripts\python.exe -B -m unittest discover -s tests`. The map tests use temporary SQLite accounts and mocked routing. For a browser check, verify map pan and zoom, location denial, refresh and route display using simulated Pune coordinates. OpenStreetMap tiles reveal the viewed region to the tile provider. Internet access is required for the basemap and public routing. Use a dedicated routing service before scaling beyond a demo.

