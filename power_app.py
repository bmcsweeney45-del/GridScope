"""
TODO (student): replace this docstring with your own before submitting.
Required: name, section, dataset, app URL, short description, LLM(s) used, other references.
"""

# ============================================================
# AI-GENERATED (Claude) - Feature 1: data loading + page navigation
# Review every line before keeping it. If you change something,
# keep this original commented out directly above your version.
# ============================================================

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import pydeck as pdk   # AI-GENERATED (Claude) - Feature 5: needed for the map
import math            # AI-GENERATED (Claude) - Feature 5: math.sqrt for dot sizes

# AI original:
# DATA_PATH = "data/power_plants_6_countries.csv"
# My change: CSV is saved in the same folder as app.py
DATA_PATH = "power_plants_6_countries.csv"

st.set_page_config(page_title="Power Plant Explorer", layout="wide")

# ============================================================
# AI-GENERATED (Claude) - Feature 3 setup: shared constants
# Moved here from the Energy Mix page so every page uses the same
# fuel colors and the same definition of "renewable".
# ============================================================
# AI original:
# FUEL_COLORS = {"Solar": "#F2B701", "Wind": "#5DA5DA", "Hydro": "#1F4E79",
#                "Biomass": "#6B8E23", "Coal": "#4D4D4D", "Gas": "#E07B39",
#                "Oil": "#8B4513", "Nuclear": "#9467BD", "Waste": "#A0522D",
#                "Storage": "#17BECF", "Geothermal": "#D62728",
#                "Wave and Tidal": "#2CA02C"}
# My change: added Other and Cogeneration — the data has 14 fuels, the AI's dictionary had 12
FUEL_COLORS = {"Solar": "#F2B701", "Wind": "#5DA5DA", "Hydro": "#1F4E79",
               "Biomass": "#6B8E23", "Coal": "#4D4D4D", "Gas": "#E07B39",
               "Oil": "#8B4513", "Nuclear": "#9467BD", "Waste": "#A0522D",
               "Storage": "#17BECF", "Geothermal": "#D62728",
               "Wave and Tidal": "#2CA02C", "Other": "#7F7F7F", "Cogeneration": "#BCBD22"}
DEFAULT_COLOR = "#B0B0B0"   # used by .get() for any fuel not in the dictionary

RENEWABLES = ["Solar", "Wind", "Hydro", "Biomass", "Geothermal", "Wave and Tidal"]


@st.cache_data
def load_data(path=DATA_PATH):
    df = pd.read_csv(path)

    # keep only the columns the app uses
    # AI original:
    # keep = ["country_long", "name", "capacity_mw", "latitude", "longitude",
    #         "primary_fuel", "owner", "commissioning_year",
    #         "estimated_generation_gwh_2017"]
    # My change: dropped owner (61% missing) and commissioning_year (73% missing); no page uses them
    keep = ["country_long", "name", "capacity_mw", "latitude", "longitude",
            "primary_fuel", "estimated_generation_gwh_2017"]
    df = df[keep].rename(columns={"country_long": "country",
                                  "estimated_generation_gwh_2017": "est_gen_gwh_2017"})

    # capacity factor = actual output / max possible output (MW * 8,760 hrs / 1,000 = GWh)
    df["capacity_factor"] = df["est_gen_gwh_2017"] / (df["capacity_mw"] * 8.76)
    return df

# ============================================================
# AI-GENERATED (Claude) - Feature 3 helpers: used by the Largest Plants page
# ============================================================
def get_top_plants(data, countries, fuels, n=10):
    # keep rows whose country AND fuel are both in the user's selections
    matches = data[data["country"].isin(countries) & data["primary_fuel"].isin(fuels)]
    # biggest first, keep only the first n, renumber rows 0..n-1 for the chart
    return matches.sort_values("capacity_mw", ascending=False).head(n).reset_index(drop=True)


def plot_top_plants(top, title="Largest Power Plants", color_map=FUEL_COLORS):
    fig, ax = plt.subplots(figsize=(10, 5))

    # one ax.bar call per fuel so each fuel gets one legend entry;
    # x positions are the row numbers, so bars stay in size order
    for fuel in top["primary_fuel"].unique():
        rows = top[top["primary_fuel"] == fuel]
        ax.bar(rows.index, rows["capacity_mw"],
               color=color_map.get(fuel, DEFAULT_COLOR), label=fuel)

    # plant names under the bars (positions, not names, because some names repeat)
    labels = [f"{name} ({country})" for name, country in zip(top["name"], top["country"])]
    ax.set_xticks(range(len(top)))
    ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)

    ax.set_title(title, fontsize=14)
    ax.set_xlabel("Power plant (country)")
    ax.set_ylabel("Installed capacity (MW)")
    ax.legend(title="Primary fuel")
    fig.tight_layout()
    return fig


# ============================================================
# AI-GENERATED (Claude) - Feature 4 helpers: used by the Utilization page
# ============================================================
# radio label -> pandas function name
STAT_FUNCS = {"Median": "median", "Average": "mean", "Max": "max"}


def fuel_cf_table(data, country, stat="Median"):
    # only plants in this country that have a capacity factor
    rows = data[(data["country"] == country) & data["capacity_factor"].notna()]
    func = STAT_FUNCS.get(stat, "median")
    table = rows.groupby("primary_fuel")["capacity_factor"].agg([func, "count"])
    table.columns = ["cf", "plants"]
    table["cf"] = table["cf"] * 100          # 0.18 -> 18.0 (%)
    return table.sort_values("cf", ascending=False)


def plot_cf_hist(values, fuel, country, color_map=FUEL_COLORS, bin_width=0.05):
    bins = [i * bin_width for i in range(int(1 / bin_width) + 1)]   # 0, 0.05, ..., 1.0
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hist(values, bins=bins, color=color_map.get(fuel, DEFAULT_COLOR), edgecolor="white")
    ax.set_xlim(0, 1)
    ax.set_title(f"{country}: How Hard Do {fuel} Plants Run?", fontsize=14)
    ax.set_xlabel("Capacity factor (share of the year at full output)")
    ax.set_ylabel("Number of plants")
    fig.tight_layout()
    return fig


# ============================================================
# AI-GENERATED (Claude) - Feature 5 helpers: used by the Map page
# ============================================================
# starting zoom for each country (bigger country -> smaller number = zoomed out)
# AI original:
# COUNTRY_ZOOM = {"Brazil": 3.3, "Canada": 2.8, "France": 4.8,
#                 "Germany": 5.0, "India": 3.8, "United Kingdom": 4.6}
# ============================================================
# AI-GENERATED (Claude) - Map fix 3: zoom levels that fit each country's plants
# Each value fits the middle 96% of the country's plants (2nd-98th percentile of
# latitude and longitude) around the median center, in a map about 900 x 500 px,
# then is rounded down slightly for margin. France uses mainland plants only, so
# its 67 overseas plants don't force a zoomed-out view.
# ============================================================
COUNTRY_ZOOM = {"Brazil": 4.0, "Canada": 3.5, "France": 5.3,
                "Germany": 5.6, "India": 4.5, "United Kingdom": 5.0}


def hex_to_rgb(hex_color=DEFAULT_COLOR):
    # "#F2B701" -> "F2B701" -> ["F2", "B7", "01"] -> [242, 183, 1]
    h = hex_color.lstrip("#")
    return [int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)]


def plant_radius(mw, scale=0.5, min_px=2):
    # AI original comment:
    # # square root so an 8,535 MW dam is ~92x a 1 MW plant's radius, not 8,535x
    # My change: with scale=0.5 and the 2 px minimum, the largest dam is 46 px vs 2 px (23x)
    # square root so the biggest plants don't cover the map
    return max(math.sqrt(mw) * scale, min_px)


# ============================================================
# AI-GENERATED (Claude) - Map fix 2: slider range that fits the selected data
# ============================================================
def slider_max(data, country, fuels, round_to=10):
    # largest plant among the selected fuels in this country, rounded UP
    # to the next multiple of round_to (e.g. 72.2 -> 80, 1200 -> 1200)
    selected = data[(data["country"] == country) & (data["primary_fuel"].isin(fuels))]
    if selected.empty:
        return round_to                      # no fuels picked: any small range works
    return math.ceil(selected["capacity_mw"].max() / round_to) * round_to


def prepare_map_data(data, country, fuels, min_mw=0):
    rows = data[(data["country"] == country)
                & (data["primary_fuel"].isin(fuels))
                & (data["capacity_mw"] >= min_mw)].copy()
    rows["color"] = [hex_to_rgb(FUEL_COLORS.get(f, DEFAULT_COLOR)) for f in rows["primary_fuel"]]
    rows["radius"] = [plant_radius(mw) for mw in rows["capacity_mw"]]
    # tooltips can only show columns, so build ready-to-read text columns
    rows["mw_label"] = [f"{mw:,.1f}" for mw in rows["capacity_mw"]]
    # AI original:
    # rows["cf_label"] = [f"{cf:.1%}" if pd.notna(cf) else "No estimate"
    #                     for cf in rows["capacity_factor"]]
    # My change: a 0% estimate is missing data (Brazil Waste), same as on the Utilization page
    rows["cf_label"] = [f"{cf:.1%}" if pd.notna(cf) and cf > 0 else "No estimate"
                        for cf in rows["capacity_factor"]]
    return rows


# ============================================================
# AI-GENERATED (Claude) - Feature 6 helper: used by the Home page
# ============================================================
def country_summary(data, renewable_fuels=RENEWABLES):
    # plant count and total MW per country
    summary = data.groupby("country")["capacity_mw"].agg(["count", "sum"])
    summary.columns = ["plants", "total_mw"]
    # MW from renewable fuels only, per country
    renew_mw = data[data["primary_fuel"].isin(renewable_fuels)].groupby("country")["capacity_mw"].sum()
    summary["renew_pct"] = renew_mw / summary["total_mw"] * 100
    summary["total_gw"] = summary["total_mw"] / 1000        # 1 GW = 1,000 MW
    return summary.sort_values("renew_pct", ascending=False)


# AI original:
# df = load_data()
# My change: added error handling so a missing CSV shows a clear message instead of a crash
try:
    df = load_data()
except FileNotFoundError:
    st.error(f"Could not find {DATA_PATH}. Make sure the CSV is in the same folder as app.py.")
    st.stop()

# ---------------- sidebar navigation ----------------
st.sidebar.title("Power Plant Explorer")
page = st.sidebar.radio("Go to", ["Home", "Energy Mix", "Largest Plants",
                                  "Utilization", "Map"])

if page == "Home":
    # ============================================================
    # AI-GENERATED (Claude) - Feature 6: Home page
    # Explains who the app is for, what each page answers, and the
    # data cautions, before the user opens any page.
    # ============================================================
    st.title("Power Plant Explorer: 6 Countries")
    st.write(f"{len(df):,} power plants in Brazil, Canada, France, Germany, India, and the "
             "United Kingdom, from the Global Power Plant Database.")

    st.subheader("Who this is for")
    st.write("A **renewable-energy infrastructure investor** deciding which of these six "
             "countries' power plant base best fits renewable investment.")

    st.subheader("The central question")
    st.write("**Where is renewable capacity concentrated, how big are the assets, and how "
             "hard do they actually run?**")
    st.markdown(
        "- **Energy Mix**: What share of a country's capacity comes from renewables vs fossil fuels?\n"
        "- **Largest Plants**: Which are the biggest plants of the fuels I care about, in the countries I'm comparing?\n"
        "- **Utilization**: Do plants of each fuel actually run as hard as their size suggests?\n"
        "- **Map**: Where are the plants of the fuels I care about, and how big are they?")
    st.info("**How to use it:** pick a page in the sidebar on the left, then change the "
            "country, fuel, and size controls at the top of each page.")

    st.subheader("The six countries at a glance")
    summary = country_summary(df)
    shown = summary.reset_index()[["country", "plants", "total_gw", "renew_pct"]].rename(
        columns={"country": "Country", "plants": "Plants",
                 "total_gw": "Total capacity (GW)", "renew_pct": "Renewable share (%)"})
    shown["Total capacity (GW)"] = shown["Total capacity (GW)"].round(1)
    shown["Renewable share (%)"] = shown["Renewable share (%)"].round(1)
    st.dataframe(shown, hide_index=True)
    st.caption("Sorted by renewable share of installed capacity. Renewable = Solar, Wind, "
               "Hydro, Biomass, Geothermal, Wave and Tidal.")

    st.subheader("Read this first")
    st.markdown(
        "- **Capacity is not output.** MW is the most a plant *can* produce, not what it "
        "actually produces. A 100 MW solar farm produces far less in a year than a 100 MW "
        "nuclear plant.\n"
        "- **Generation values are 2017 model estimates**, not measured output. For most fuels "
        "the model gives every plant in a country the same value, so plant-by-plant "
        "comparisons only work for hydro, solar, and some wind.\n"
        "- **Nuclear is low-carbon but not counted as renewable**, so France's renewable share "
        "looks low even though its grid is mostly nuclear.\n"
        "- **Some fuels have no generation estimates:** Biomass, Storage, Cogeneration, "
        "Geothermal, and Wave and Tidal are left out of the Utilization page.\n"
        "- **Overseas plants are included:** France has 67 plants outside mainland Europe "
        "(e.g., Guadeloupe, Martinique, Réunion, French Guiana) and the UK has 1 (Cayman Islands).\n"
        "- **Coverage of small renewables is incomplete.** This dataset lists about 5 GW of "
        "wind and 7 GW of solar for Germany, while Fraunhofer ISE reports about 59 GW of wind "
        "and 45.5 GW of solar installed by late 2018. Germany's low renewable share here "
        "reflects missing data, not Germany's real grid. Other countries may be undercounted too.")

elif page == "Energy Mix":
    # ============================================================
    # AI-GENERATED (Claude) - Feature 2: Energy Mix page
    # Question: for a chosen country, what share of capacity comes
    # from renewables vs fossil fuels?
    # ============================================================
    st.header("Energy Mix: Where Does Each Country's Capacity Come From?")

    country = st.selectbox("Choose a country", sorted(df["country"].unique()))
    # AI original:
    # min_mw = st.slider("Only count plants at least this big (MW)", 0, 500, 0, step=10)
    # My first fix (5000) still left the warning unreachable for Brazil, Canada, and France
    # My change: 9000 is above Brazil's largest plant (8,535 MW), so every country can reach it
    min_mw = st.slider("Only count plants at least this big (MW)", 0, 9000, 0, step=50)
    subset = df[(df["country"] == country) & (df["capacity_mw"] >= min_mw)]

    if subset.empty:
        st.warning("No plants match those settings. Try lowering the minimum size.")
    else:
        # total MW per fuel, then each fuel's % of the country total
        mix = subset.groupby("primary_fuel")["capacity_mw"].sum().sort_values(ascending=False)
        mix_pct = mix / mix.sum() * 100

        # renewable vs fossil split
        fossil = ["Coal", "Gas", "Oil"]
        renew_pct = mix_pct[mix_pct.index.isin(RENEWABLES)].sum()
        fossil_pct = mix_pct[mix_pct.index.isin(fossil)].sum()

        c1, c2, c3 = st.columns(3)
        c1.metric("Total capacity", f"{mix.sum():,.0f} MW")
        c2.metric("Renewable share", f"{renew_pct:.1f}%")
        c3.metric("Fossil share", f"{fossil_pct:.1f}%")

        # horizontal bar chart of % share by fuel
        colors = [FUEL_COLORS.get(f, DEFAULT_COLOR) for f in mix_pct.index]

        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh(mix_pct.index, mix_pct.values, color=colors)
        ax.invert_yaxis()   # largest fuel on top
        ax.set_title(f"{country}: Share of Installed Capacity by Fuel", fontsize=14)
        ax.set_xlabel("Share of total capacity (%)")
        ax.set_ylabel("Primary fuel")
        for i, v in enumerate(mix_pct.values):
            ax.text(v + 0.5, i, f"{v:.1f}%", va="center", fontsize=9)
        st.pyplot(fig)

        st.caption("Capacity is the maximum a plant *can* produce, not what it actually "
                   "produces. Nuclear is low-carbon but not renewable, so it is in neither "
                   "share. Waste, Storage, and Other are also excluded from both.")
        st.caption(f"Shares cover only the {len(subset):,} plants in {country} of at least {min_mw:,} MW.")

elif page == "Largest Plants":
    # ============================================================
    # AI-GENERATED (Claude) - Feature 3: Largest Plants page
    # Question: which are the biggest plants of the fuels I care
    # about, in the countries I'm comparing?
    # ============================================================
    st.header("Largest Plants: The Biggest Assets by Fuel and Country")

    all_countries = sorted(df["country"].unique())
    all_fuels = sorted(df["primary_fuel"].unique())

    countries = st.multiselect("Countries to compare", all_countries, default=all_countries)
    # AI original:
    # fuels = st.multiselect("Fuels to include", all_fuels, default=["Solar", "Wind", "Hydro"])
    # My change: with Hydro included every bar was hydro, which hid the color-by-fuel feature
    fuels = st.multiselect("Fuels to include", all_fuels, default=["Solar", "Wind"])
    top_n = st.slider("How many plants to show", 5, 25, 10)

    if not countries or not fuels:
        st.info("Pick at least one country and at least one fuel to see the largest plants.")
    else:
        top = get_top_plants(df, countries, fuels, n=top_n)

        st.subheader(f"Top {len(top)} plants by installed capacity")
        table = top[["name", "country", "primary_fuel", "capacity_mw"]].rename(
            columns={"name": "Plant", "country": "Country",
                     "primary_fuel": "Fuel", "capacity_mw": "Capacity (MW)"})
        table["Capacity (MW)"] = table["Capacity (MW)"].round(1)   # display only; chart uses full values
        st.dataframe(table, hide_index=True)

        fig = plot_top_plants(top, title=f"Top {len(top)} Plants by Capacity")
        st.pyplot(fig)

        if len(top) < top_n:
            st.caption(f"Only {len(top)} plants match your filters, fewer than the "
                       f"{top_n} you asked for.")
        st.caption("Ranked by installed capacity (MW), the most a plant can produce at "
                   "once. A large plant is not necessarily the most productive: see the "
                   "Utilization page.")
        st.caption("Hydro is left out by default because large dams (up to 8,535 MW) would take every spot. Add it to compare.")


elif page == "Utilization":
    # ============================================================
    # AI-GENERATED (Claude) - Feature 4: Utilization page
    # Question: do plants of each fuel actually run as hard as
    # their size suggests?
    # ============================================================
    st.header("Utilization: Do Plants Run as Hard as Their Size Suggests?")
    st.write("Capacity factor = energy a plant actually produced in a year ÷ what it "
             "would produce running at full power all year. 100% means never off.")

    country = st.selectbox("Choose a country", sorted(df["country"].unique()), key="util_country")
    stat = st.radio("Statistic", list(STAT_FUNCS.keys()), horizontal=True)

    table = fuel_cf_table(df, country, stat=stat)
    shown = table.reset_index().rename(columns={"primary_fuel": "Fuel",
                                                "cf": f"{stat} capacity factor (%)",
                                                "plants": "Plants with data"})
    shown[f"{stat} capacity factor (%)"] = shown[f"{stat} capacity factor (%)"].round(1)
    st.dataframe(shown, hide_index=True)

    # fuels that exist in this country but have no generation estimates
    country_fuels = sorted(df[df["country"] == country]["primary_fuel"].unique())
    no_data = [f for f in country_fuels if f not in table.index]
    if no_data:
        st.caption("No generation estimates (left out of the table): " + ", ".join(no_data))
    # My change: Brazil's 12 waste plants are estimated at exactly 0%, a data gap, not real output
    zero_fuels = [f for f in table.index if table.loc[f, "cf"] == 0]
    if zero_fuels:
        st.caption("Estimated at 0% (treat as missing data, not real output): " + ", ".join(zero_fuels))

    # ---- one fuel up close ----
    st.subheader("One fuel up close")
    default_i = country_fuels.index("Solar") if "Solar" in country_fuels else 0
    fuel = st.selectbox("Fuel to look at", country_fuels, index=default_i)

    values = df[(df["country"] == country) & (df["primary_fuel"] == fuel)]["capacity_factor"].dropna()

    if values.empty:
        st.info(f"There is no capacity factor data for {fuel} in {country}. The source "
                "dataset has no generation estimates for this fuel (marked NO-ESTIMATION), "
                "so its utilization can't be calculated.")
    # My change: added two cases the AI's message described wrong
    # (1 plant is not a "country-wide average"; all zeros is missing data, not real output)
    elif len(values) == 1:
        st.info(f"Only one {fuel} plant in {country} has an estimate ({values.iloc[0]:.1%}), "
                "so there is no spread to chart.")
    elif values.max() == 0:
        st.info(f"All {len(values)} {fuel} plants in {country} are estimated at 0% output, which "
                "isn't realistic for working plants. Treat this as missing data.")
    elif values.max() - values.min() < 0.01:
        # every plant got (almost) the same value: a country-wide average, not plant data
        st.info(f"All {len(values)} {fuel} plants in {country} were given the same estimated "
                f"capacity factor ({values.mean():.1%}). The source applied one country-wide "
                "average to every plant, so there is no plant-by-plant spread to chart.")
    else:
        # AI original:
        # st.pyplot(plot_cf_hist(values, fuel, country))
        # My change: 0.05-wide bins put all 851 India solar plants into 3 bars; 0.01 shows the spread
        st.pyplot(plot_cf_hist(values, fuel, country, bin_width=0.01))
        st.caption(f"{len(values)} plants. Median {values.median():.1%}, "
                   f"range {values.min():.1%} to {values.max():.1%}.")

    st.caption("Caution: generation values are 2017 *estimates* from a model, not measured "
               "output. For most fuels in most countries the model gives every plant the same "
               "country-wide average, so Median, Average, and Max match. Almost all solar "
               "estimates (3,733 of 3,740 plants) do not account for plant age.")

elif page == "Map":
    # ============================================================
    # AI-GENERATED (Claude) - Feature 5: Map page
    # Question: where are the plants of the fuels I care about,
    # and how big are they?
    # ============================================================
    st.header("Map: Where Are the Plants, and How Big Are They?")

    country = st.selectbox("Choose a country", sorted(df["country"].unique()), key="map_country")
    country_fuels = sorted(df[df["country"] == country]["primary_fuel"].unique())
    default_fuels = [f for f in ["Solar", "Wind"] if f in country_fuels]
    fuels = st.multiselect("Fuels to show", country_fuels, default=default_fuels, key="map_fuels")
    # AI original:
    # min_mw = st.slider("Only show plants at least this big (MW)", 0, 9000, 0, step=50, key="map_mw")
    # ============================================================
    # AI-GENERATED (Claude) - Map fix 2: the slider stops at the largest selected plant
    # ============================================================
    top_mw = slider_max(df, country, fuels)
    min_mw = st.slider("Only show plants at least this big (MW)", 0, top_mw, 0, step=5, key="map_mw")

    if not fuels:
        st.info("Pick at least one fuel to see plants on the map.")
    else:
        points = prepare_map_data(df, country, fuels, min_mw=min_mw)

        if points.empty:
            st.info(f"No {', '.join(fuels)} plants in {country} are {min_mw:,} MW or larger. "
                    "Try a lower minimum size or more fuels.")
        else:
            # center on ALL of the country's plants so the view doesn't jump when filters change
            all_in_country = df[df["country"] == country]
            # AI original:
            # view = pdk.ViewState(latitude=all_in_country["latitude"].mean(),
            #                      longitude=all_in_country["longitude"].mean(),
            # My change: median, because France's 67 overseas plants pulled the mean ~1 degree south
            view = pdk.ViewState(latitude=all_in_country["latitude"].median(),
                                 longitude=all_in_country["longitude"].median(),
                                 zoom=COUNTRY_ZOOM.get(country, 4))

            # AI original:
            # layer = pdk.Layer("ScatterplotLayer", data=points,
            #                   get_position=["longitude", "latitude"],
            #                   get_fill_color="color", get_radius="radius",
            #                   radius_units="pixels", opacity=0.7,
            #                   stroked=True, get_line_color=[255, 255, 255],
            #                   line_width_min_pixels=0.5, pickable=True)
            # ============================================================
            # AI-GENERATED (Claude) - Map fix 1: dots render at the intended size
            # pydeck treats every text value as a code expression, so "pixels" was sent
            # as the expression @@=pixels instead of the word pixels. deck.gl couldn't
            # read it and fell back to "common" units, where 1 unit = 2^zoom pixels
            # (about 7x at zoom 2.8, 32x at zoom 5). The extra quotes ('pixels') tell
            # pydeck this is plain text, so it sends the word pixels unchanged. The
            # min/max limits keep every dot between 2 and 15 px in radius, whatever happens.
            # ============================================================
            layer = pdk.Layer("ScatterplotLayer", data=points,
                              get_position=["longitude", "latitude"],
                              get_fill_color="color", get_radius="radius",
                              radius_units="'pixels'", radius_min_pixels=2,
                              radius_max_pixels=15, opacity=0.7,
                              stroked=True, get_line_color=[255, 255, 255],
                              line_width_min_pixels=0.5, pickable=True)

            tooltip = {"html": "<b>{name}</b><br/>Fuel: {primary_fuel}<br/>"
                               "Capacity: {mw_label} MW<br/>Capacity factor: {cf_label}",
                       "style": {"backgroundColor": "#1F2937", "color": "white"}}

            st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view,
                                     tooltip=tooltip, map_style="light"))

            # legend: PyDeck has none, so build colored dots + counts in HTML
            counts = points["primary_fuel"].value_counts()
            legend = [f'<span style="color:{FUEL_COLORS.get(f, DEFAULT_COLOR)}; font-size:20px;">●</span> '
                      f'{f} ({counts.get(f, 0):,})' for f in fuels]
            st.markdown("&nbsp;&nbsp;&nbsp;".join(legend), unsafe_allow_html=True)

            st.caption(f"Showing {len(points):,} plants. Dots are placed at plant locations "
                       "from the source data and sized by installed capacity (MW), not by "
                       "actual output. Hover over a dot for details.")