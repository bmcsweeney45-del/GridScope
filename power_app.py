"""
Name:        Brian McSweeney
Section:     CS230-6
Data:        Global Power Plant Database (World Resources Institute), filtered to six
             countries: Brazil, Canada, France, Germany, India, United Kingdom
             (power_plants_6_countries.csv)
URL:        https://gridscope-mcsweeney.streamlit.app/

Description:
This app helps a renewable-energy infrastructure investor compare six countries'
power plant bases. The Home page sets up the question and data cautions. Energy
Mix shows each country's renewable vs fossil share of installed capacity. Largest
Plants ranks the biggest assets by fuel and country. Utilization compares capacity
factors (actual output vs maximum possible output) by fuel. The Map shows where
plants of the selected fuels are and how big they are.

LLM used:    Claude (Anthropic). AI-generated features and helpers are labeled
             "AI-GENERATED (Claude)". Skill-tagged blocks (#[...]) carry no AI label:
             each one's Method line says how I worked with the code (IDENTIFY & EXPLAIN,
             AUGMENT, REVISE, REWRITE). Where I changed AI code, the AI original is
             commented out directly above my version with a "My change:" note explaining why.

             References:
- World Resources Institute, Global Power Plant Database v1.3.0 (data source and
  estimated_generation_note columns): https://datasets.wri.org/dataset/globalpowerplantdatabase
- Streamlit docs (st.slider, st.multiselect, st.pydeck_chart, st.cache_data): https://docs.streamlit.io
- Streamlit Community Cloud deployment docs: https://docs.streamlit.io/deploy
- pandas docs (groupby, pivot_table, isin): https://pandas.pydata.org/docs
- matplotlib docs (bar, barh, hist): https://matplotlib.org/stable
- pydeck ScatterplotLayer docs: https://deckgl.readthedocs.io
- Fraunhofer ISE, Net Public Electricity Generation in Germany in 2018 (Home page caution):
  https://www.energie.fraunhofer.de/content/dam/energie/en/documents/01_PDF_PR/Dokumente_PR_2019/190102_ise_Stromerzeugung_2018_2_en.pdf

Skill tags (search the file for #[ to find each one):
  #[DICT_DRIVEN]     IDENTIFY & EXPLAIN  FUEL_COLORS drives every chart, map dot and legend
  #[INPUT_CHECK]     AUGMENT             column check + try/except added around the AI's load_data()
  #[REUSE_FUNC]      REWRITE             three repeated st.selectbox lines -> country_picker()
  #[LOOP_VS_PANDAS]  AUGMENT             loop + dict check added beside the AI's groupby
  #[MANUAL_CALC]     AUGMENT             loop for min/max/mean added beside pandas
  #[DEPLOY]          REVISE              AI's data/ path changed so the app runs on Streamlit Cloud
"""

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import pydeck as pdk
import math

# ============================================================
# #[DEPLOY] - Method: REVISE
# How I deployed: power_app.py, power_plants_6_countries.csv, and requirements.txt
# (streamlit, pandas, matplotlib, pydeck) sit in the root of one GitHub repo, and
# Streamlit Community Cloud runs power_app.py from that repo. Cloud installs only what
# requirements.txt lists, so every third-party import above must be in that file
# (math is built into Python, so it is not listed).
# Before: the AI pointed DATA_PATH to a "data/" subfolder.
# After: DATA_PATH is just the file name, because the CSV sits next to power_app.py.
# Why: the repo has no data/ folder, so on Cloud the AI's path raised FileNotFoundError
# every time. A plain relative path works on my laptop and on Cloud, and the
# INPUT_CHECK block below shows a readable message if the CSV is ever missing.
# ============================================================
# AI original:
# DATA_PATH = "data/power_plants_6_countries.csv"
# My change: CSV is saved in the same folder as power_app.py (the repo root on Streamlit Cloud)
DATA_PATH = "power_plants_6_countries.csv"

st.set_page_config(page_title="Power Plant Explorer", layout="wide")


# ============================================================
# #[DICT_DRIVEN] - Method: IDENTIFY & EXPLAIN
# FUEL_COLORS maps each fuel name to one hex color. Every visual looks colors up here
# instead of hard-coding them: the Energy Mix bars, the Largest Plants bars, the
# Utilization histogram, the map dots (through hex_to_rgb) and the map legend.
# So Solar is the same yellow on every page, and changing a color is a one-line edit.
# .get(fuel, DEFAULT_COLOR) means a fuel missing from the dictionary gets gray
# instead of crashing with a KeyError.
# Worked example (map dots): "Solar" -> FUEL_COLORS.get("Solar", DEFAULT_COLOR) -> "#F2B701"
# -> hex_to_rgb() -> [242, 183, 1], a yellow dot. A fuel that is not a key, e.g. "Petcoke"
# -> .get() returns DEFAULT_COLOR "#B0B0B0" -> [176, 176, 176], a gray dot, and no KeyError.
# Checked by hand: F2 = 15*16 + 2 = 242, B7 = 11*16 + 7 = 183, B0 = 11*16 + 0 = 176.
# STAT_FUNCS and COUNTRY_ZOOM below follow the same pattern: a lookup table
# replaces a chain of if/elif statements.
# ============================================================
FUEL_COLORS = {"Solar": "#F2B701", "Wind": "#5DA5DA", "Hydro": "#1F4E79",
               "Biomass": "#6B8E23", "Coal": "#4D4D4D", "Gas": "#E07B39",
               "Oil": "#8B4513", "Nuclear": "#9467BD", "Waste": "#A0522D",
               "Storage": "#17BECF", "Geothermal": "#D62728",
               "Wave and Tidal": "#2CA02C", "Other": "#7F7F7F", "Cogeneration": "#BCBD22"}
DEFAULT_COLOR = "#B0B0B0"   # used by .get() for any fuel not in the dictionary

RENEWABLES = ["Solar", "Wind", "Hydro", "Biomass", "Geothermal", "Wave and Tidal"]
FOSSILS = ["Coal", "Gas", "Oil"]
# AI-GENERATED (Claude) - load_data(); my edits inside are marked "My change" or #[INPUT_CHECK]
@st.cache_data
def load_data(path=DATA_PATH):
    df = pd.read_csv(path)
    # AI original (9 columns):
    # keep = ["country_long", "name", "capacity_mw", "latitude", "longitude",
    #         "primary_fuel", "owner", "commissioning_year", "estimated_generation_gwh_2017"]
    # My change: dropped owner and commissioning_year. They are 61.1% and 72.8% missing
    # (owner is 0% filled for Brazil), and no page uses them.
    keep = ["country_long", "name", "capacity_mw", "latitude", "longitude",
            "primary_fuel", "estimated_generation_gwh_2017"]

    # #[INPUT_CHECK] part 1 - Method: AUGMENT
    # Before: the AI used `keep` right away with no check (AI original below).
    # After: the app first checks that the CSV has every column in `keep`, and raises a
    # ValueError that names any missing ones.
    # Why: without the check, a renamed or missing column crashes with a raw KeyError.
    # Part 2 (below load_data) turns this ValueError into a readable message.
    # AI original (no check between building `keep` and using it):
    # df = df[keep].rename(columns={"country_long": "country",
    #                               "estimated_generation_gwh_2017": "est_gen_gwh_2017"})
    missing = set(keep) - set(df.columns)
    if missing:
        raise ValueError("missing column(s): " + ", ".join(sorted(missing)))
    df = df[keep].rename(columns={"country_long": "country",
                                  "estimated_generation_gwh_2017": "est_gen_gwh_2017"})

    # capacity factor = actual output / max possible output (MW * 8,760 hrs / 1,000 = GWh)
    df["capacity_factor"] = df["est_gen_gwh_2017"] / (df["capacity_mw"] * 8.76)

    # AI original:
    # df["size_class"] = df["capacity_mw"].apply(
    #     lambda mw: "Large (100+ MW)" if mw >= 100 else "Small (<100 MW)")
    # My change: "Small" held 10,074 of 11,323 plants, and 5,670 of those are under 10 MW,
    # so a 1 MW site and a 99 MW plant got the same label. Split it into three classes.
    df["size_class"] = df["capacity_mw"].apply(
        lambda mw: "Large (100+ MW)" if mw >= 100
        else ("Medium (10 to <100 MW)" if mw >= 10 else "Small (<10 MW)"))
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


# AI original:
# def plant_radius(mw, scale=0.5, min_px=2):
#     # square root so an 8,535 MW dam is ~92x a 1 MW plant's radius, not 8,535x
#     return max(math.sqrt(mw) * scale, min_px)
# My change: the layer below caps dots at radius_max_pixels. With scale=0.5 and a 15 px cap,
# every plant of 900 MW or more (268 plants) drew at the same 15 px, so the map could not
# tell a 900 MW plant from the 8,535 MW dam. With scale=0.35 and a 35 px cap, the largest
# plant is 32 px, so the cap never applies and size keeps meaning size.
# Trade-off: plants under ~33 MW all sit at the 2 px minimum.
def plant_radius(mw, scale=0.35, min_px=2):
    # square root so dot AREA grows with MW (radius^2 ~ MW): 100 MW = 3.5 px,
    # 900 MW = 10.5 px, 8,535 MW = 32.3 px
    return max(math.sqrt(mw) * scale, min_px)


# ============================================================
# AI-GENERATED (Claude) - Map fix 2: slider range that fits the selected data
# ============================================================
def slider_max(data, country, fuels, round_to=10):
    # largest plant among the selected fuels in this country, rounded DOWN
    # to a multiple of round_to (e.g. 72.2 -> 70, 1200 -> 1200), never below round_to
    selected = data[(data["country"] == country) & (data["primary_fuel"].isin(fuels))]
    if selected.empty:
        return round_to                      # no fuels picked: any small range works
    # AI original:
    # return math.ceil(selected["capacity_mw"].max() / round_to) * round_to
    # My change: rounding up put the top notch above the largest plant (8,535 MW -> 8,550),
    # so the slider's maximum always showed "No plants match". Rounding down keeps the
    # largest plant in range; the floor of one step stops the range collapsing to 0-0.
    # int() drops the decimals, so for positive numbers it rounds down
    return max(int(selected["capacity_mw"].max() / round_to) * round_to, round_to)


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
# def renew_fossil_split(mix_pct, renewable_fuels=RENEWABLES, fossil_fuels=["Coal", "Gas", "Oil"]):
# My change: the default list was typed inside the def line, a second copy of the fuel
# list that could drift from the rest of the app; it now points to the shared FOSSILS constant
def renew_fossil_split(mix_pct, renewable_fuels=RENEWABLES, fossil_fuels=FOSSILS):
    renew = mix_pct[mix_pct.index.isin(renewable_fuels)].sum()
    fossil = mix_pct[mix_pct.index.isin(fossil_fuels)].sum()
    return renew, fossil          # two values, unpacked as renew_pct, fossil_pct


# My addition: used by the Top 3 callout on the Largest Plants page
def cf_is_plant_specific(data, country, fuel, tolerance=0.01):
    # The source model gives many fuels one country-wide capacity factor (e.g. all 780
    # UK wind plants = 28.8%). Only treat a plant's value as its own if the fuel's
    # values in that country actually vary, using the same 0.01 rule as the Utilization page.
    values = data[(data["country"] == country)
                  & (data["primary_fuel"] == fuel)]["capacity_factor"].dropna()
    return len(values) > 1 and values.max() - values.min() >= tolerance


# My addition: "1 plant" vs "2 plants" for captions whose count can be 1
def plant_count(n):
    return f"{n:,} plant" if n == 1 else f"{n:,} plants"


# My addition: used by the Home page caution, so the overseas counts come from the data.
# Each box (lat_min, lat_max, lon_min, lon_max) covers the home territory and nearby
# islands; any plant outside it is counted as overseas.
HOME_BOX = {"France": (41.0, 51.5, -5.5, 10.0),          # mainland + Corsica
            "United Kingdom": (49.5, 61.5, -9.0, 3.0)}   # GB + N. Ireland + offshore wind


def count_overseas(data, country):
    lat_min, lat_max, lon_min, lon_max = HOME_BOX[country]
    rows = data[data["country"] == country]
    inside = rows[(rows["latitude"] >= lat_min) & (rows["latitude"] <= lat_max)
                  & (rows["longitude"] >= lon_min) & (rows["longitude"] <= lon_max)]
    return len(rows) - len(inside)


# My addition: used only by the Utilization caption. Reads the source's 2017 estimate
# notes separately, so load_data() stays unchanged. Returns two values: solar plants
# whose estimate ignores plant age, and all solar plants. Returns 0, 0 if the CSV has
# no notes column.

@st.cache_data
def solar_age_counts(path=DATA_PATH):
    raw = pd.read_csv(path)
    solar = raw[raw["primary_fuel"] == "Solar"]
    n_no_age = 0
    try:
        for index, row in solar.iterrows():
            if "NO-AGE" in str(row["estimated_generation_note_2017"]):
                n_no_age = n_no_age + 1
    except KeyError:
        return 0, 0                          # no notes column in this CSV
    return n_no_age, len(solar)


# ============================================================
# #[REUSE_FUNC] - Method: REWRITE
# Before: the AI wrote the same country dropdown three times (Energy Mix, Utilization,
# Map); only the label and key changed. Each page keeps its AI original commented out
# directly above its call to country_picker().
# After: one function builds the sorted country list and returns the dropdown. `label`
# has a default, so most pages only pass a key; the Map page overrides the label.
# Why: the list is built in one place, so it is identical on every page and a change is
# made once. The key keeps each page's choice separate, so changing the country on one
# page doesn't change the others.
# ============================================================
def country_picker(data, key, label="Choose a country"):
    countries = sorted(set(data["country"].tolist()))   # same alphabetical list on every page
    return st.selectbox(label, countries, key=key)   # key keeps each page's choice separate


# #[INPUT_CHECK] part 2 - Method: AUGMENT
# AI original:
# df = load_data()
# My change: added error handling so a bad CSV shows one clear message per problem
# (missing, empty, wrong columns) instead of a red traceback, then stops the app.
try:
    df = load_data()
except FileNotFoundError:
    st.error(f"Could not find {DATA_PATH}. Make sure the CSV is in the same folder as power_app.py.")
    st.stop()
except pd.errors.EmptyDataError:
    st.error(f"{DATA_PATH} is empty. Download the dataset again.")
    st.stop()
except ValueError as err:
    st.error(f"{DATA_PATH} is not in the expected format ({err}).")
    st.stop()

# ============================================================
# AI-GENERATED (Claude) - Sidebar navigation: one radio button picks the page
# ============================================================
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

    # AI original:
    # low_carbon = country_summary(df, renewable_fuels=RENEWABLES + ["Nuclear"])
    # shown["Low-carbon share (%)"] = shown["Country"].map(low_carbon["renew_pct"]).round(1)
    # My change: France jumps from 31.2% to 88.3%, but the table never says why.
    # I kept the second call and added a "Nuclear (pts)" column = low-carbon minus renewable,
    # so the 57.1-point nuclear gap is visible instead of hidden in a subtraction.
    # (subtract the unrounded values, then round once, or India shows 2.7 instead of 2.8)
    low_carbon = country_summary(df, renewable_fuels=RENEWABLES + ["Nuclear"])
    low_carbon_pct = shown["Country"].map(low_carbon["renew_pct"])
    renew_pct_raw = shown["Country"].map(summary["renew_pct"])
    shown["Low-carbon share (%)"] = low_carbon_pct.round(1)
    shown["Nuclear (pts)"] = (low_carbon_pct - renew_pct_raw).round(1)

    st.dataframe(shown, hide_index=True)
    st.caption("Sorted by renewable share of installed capacity. Renewable = Solar, Wind, "
               "Hydro, Biomass, Geothermal, Wave and Tidal. Low-carbon = renewable + Nuclear.")

    # AI original:
    # st.subheader("Capacity by fuel (GW)")
    # pivot = pd.pivot_table(df, values="capacity_mw", index="country", columns="primary_fuel",
    #                        aggfunc="sum", fill_value=0) / 1000
    # st.dataframe(pivot.round(1))
    # My change: a fuel-by-country pivot repeated what the Energy Mix page already shows.
    # I pivoted on my new three-level size_class instead (see load_data), which answers the
    # "how big are the assets" part of the central question. I also (1) put the columns in
    # size order, since pivot_table sorts them alphabetically, (2) added a "Large share (%)"
    # column so countries can be compared on one number, and (3) sorted by that share.
    st.subheader("How much capacity sits in large plants?")
    size_pivot = pd.pivot_table(df, values="capacity_mw", index="country",
                                columns="size_class", aggfunc="sum", fill_value=0) / 1000
    # columns in size order (pivot_table sorts them alphabetically: Large, Medium, Small)
    size_pivot = size_pivot[["Large (100+ MW)", "Medium (10 to <100 MW)", "Small (<10 MW)"]]
    size_pivot["Large share (%)"] = (size_pivot["Large (100+ MW)"]
                                     / (size_pivot["Large (100+ MW)"]
                                        + size_pivot["Medium (10 to <100 MW)"]
                                        + size_pivot["Small (<10 MW)"])
                                     * 100)
    size_pivot = size_pivot.sort_values("Large share (%)", ascending=False).round(1)
    st.dataframe(size_pivot)
    n_large = (df["size_class"] == "Large (100+ MW)").sum()
    st.caption(f"Capacity in GW. A high large share means capacity is concentrated in a few "
               f"big assets: {n_large:,} of the {len(df):,} plants are 100 MW or more.")

    st.subheader("Read this first")

    # AI original (only these two bullets had typed-in numbers):
    #     "- **Overseas plants are included:** France has 67 plants outside mainland Europe "
    #     "(e.g., Guadeloupe, Martinique, Réunion, French Guiana) and the UK has 1 (Cayman Islands).\n"
    #     "- **Coverage of small renewables is incomplete.** This dataset lists 5.1 GW of "
    #     "wind and 6.8 GW of solar for Germany, while Fraunhofer ISE reports about 59 GW of wind "
    # My change: these numbers (67, 1, 5.1, 6.8) were typed in; now count_overseas() and a
    # loop over Germany's plants compute them, so the caution always matches the CSV.
    n_fr_overseas = count_overseas(df, "France")
    n_uk_overseas = count_overseas(df, "United Kingdom")
    de_wind_mw = 0
    de_solar_mw = 0
    for index, row in df[df["country"] == "Germany"].iterrows():
        if row["primary_fuel"] == "Wind":
            de_wind_mw = de_wind_mw + row["capacity_mw"]
        elif row["primary_fuel"] == "Solar":
            de_solar_mw = de_solar_mw + row["capacity_mw"]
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
        f"- **Overseas plants are included:** France has {plant_count(n_fr_overseas)} outside mainland Europe "
        f"(e.g., Guadeloupe, Martinique, Réunion, French Guiana) and the UK has {n_uk_overseas:,} (Cayman Islands).\n"
        f"- **Coverage of small renewables is incomplete.** This dataset lists {de_wind_mw / 1000:.1f} GW of "
        f"wind and {de_solar_mw / 1000:.1f} GW of solar for Germany, while Fraunhofer ISE reports about 59 GW of wind "
        "and 45.5 GW of solar installed by late 2018. Germany's low renewable share here "
        "reflects missing data, not Germany's real grid. Other countries may be undercounted too.")

elif page == "Energy Mix":
    # ============================================================
    # AI-GENERATED (Claude) - Feature 2: Energy Mix page
    # Question: for a chosen country, what share of capacity comes
    # from renewables vs fossil fuels?
    # ============================================================
    st.header("Energy Mix: Where Does Each Country's Capacity Come From?")

    # #[REUSE_FUNC] call site 1 (see country_picker)
    # AI original:
    # country = st.selectbox("Choose a country", sorted(df["country"].unique()), key="mix_country")
    country = country_picker(df, key="mix_country")

    # AI original:
    # min_mw = st.slider("Only count plants at least this big (MW)", 0, 9000, 0, step=50)
    # My change: same fix as the Map page. A fixed 0-9,000 range meant most of the slider
    # showed nothing (UK's largest plant is far below 9,000 MW). slider_max() stops it at
    # this country's largest plant, rounded down to a multiple of 50 to match the step.
    all_fuels_here = df[df["country"] == country]["primary_fuel"].unique()
    top_mw = slider_max(df, country, all_fuels_here, round_to=50)
    min_mw = st.slider("Only count plants at least this big (MW)", 0, top_mw, 0, step=50)
    subset = df[(df["country"] == country) & (df["capacity_mw"] >= min_mw)]

    if subset.empty:
        st.warning("No plants match those settings. Try lowering the minimum size.")
    else:
        # total MW per fuel, then each fuel's % of the country total
        mix = subset.groupby("primary_fuel")["capacity_mw"].sum().sort_values(ascending=False)
        mix_pct = mix / mix.sum() * 100

        # renewable vs fossil split
        # AI original:
        # fossil = ["Coal", "Gas", "Oil"]
        # renew_pct = mix_pct[mix_pct.index.isin(RENEWABLES)].sum()
        # fossil_pct = mix_pct[mix_pct.index.isin(fossil)].sum()
        # My change: the same math now comes from renew_fossil_split(), which uses the
        # shared RENEWABLES and FOSSILS lists, so the fuel lists are defined only once
        renew_pct, fossil_pct = renew_fossil_split(mix_pct)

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
                   "share. Waste, Storage, Cogeneration, and Other are also excluded "
                   "from both, so the two shares can add up to less than 100%.")
        # AI original:
        # st.caption(f"Shares cover only the {len(subset):,} plants in {country} of at least {min_mw:,} MW.")
        # My change: plant_count() so one plant reads "1 plant", not "1 plants"
        st.caption(f"Shares cover only the {plant_count(len(subset))} in {country} of at least {min_mw:,} MW.")
        # ============================================================
        # #[LOOP_VS_PANDAS] - Method: AUGMENT (my code, not AI-generated)
        # Question: how many MW of each fuel does this country have?
        # Before: the AI answered it with one pandas groupby (AI original below; it is
        # still used above for the chart).
        # After: I added a loop + dictionary that keeps one running total per fuel, and an
        # expander that compares both answers and says whether they match.
        # Why: the loop shows what groupby does step by step; pandas does the same in one
        # line and is faster on large data. The check proves both give the same totals for
        # whatever country and size are selected.
        # ============================================================
        # AI original (kept live above as `mix`; my loop is added beside it):
        # mix = subset.groupby("primary_fuel")["capacity_mw"].sum().sort_values(ascending=False)

        loop_mw = {}                                         # fuel -> total MW
        for index, row in subset.iterrows():
            fuel = row["primary_fuel"]
            if fuel in loop_mw:
                loop_mw[fuel] = loop_mw[fuel] + row["capacity_mw"]   # add to running total
            else:
                loop_mw[fuel] = row["capacity_mw"]                   # first plant of this fuel

        # compare the two answers fuel by fuel, in parallel lists (largest fuel first,
        # because `mix` is already sorted)
        fuel_names = []
        loop_totals = []
        pandas_totals = []
        differences = []
        both_match = len(loop_mw) == len(mix)               # same number of fuels?
        for fuel in mix.index:
            gap = abs(loop_mw.get(fuel, 0) - mix[fuel])
            fuel_names.append(fuel)
            loop_totals.append(round(loop_mw.get(fuel, 0), 3))
            pandas_totals.append(round(mix[fuel], 3))
            differences.append(round(gap, 3))
            # adding in a different order can leave tiny float gaps, so allow 0.001 MW
            if gap >= 0.001:
                both_match = False
        compare = pd.DataFrame({"Fuel": fuel_names, "Loop + dict (MW)": loop_totals,
                                "Pandas groupby (MW)": pandas_totals,
                                "Difference (MW)": differences})

        with st.expander("Check: loop + dictionary vs pandas"):
            st.dataframe(compare, hide_index=True)
            if both_match:
                which = "the only fuel" if len(mix) == 1 else f"all {len(mix)} fuels"
                st.success(f"Both methods give the same total for {which}.")
            else:
                st.error("The loop and pandas totals don't match.")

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

    # AI original:
    # if not countries or not fuels:
    #     st.info("Pick at least one country and at least one fuel to see the largest plants.")
    # else:
    #     top = get_top_plants(df, countries, fuels, n=top_n)
    # My change: get_top_plants() moved above the if, so an empty result gets its own
    # message (e.g. Geothermal with only countries that have none) instead of an empty chart
    top = get_top_plants(df, countries, fuels, n=top_n)
    if not countries or not fuels:
        st.info("Pick at least one country and at least one fuel to see the largest plants.")
    elif len(top) == 0:
        st.warning("None of the selected countries have plants of the selected fuels. "
                   "Try adding countries or fuels.")
    else:
        # AI original:
        # st.subheader(f"Top {len(top)} plants by installed capacity")
        # My change: plant_count() so one plant reads "Top 1 plant", not "Top 1 plants"
        st.subheader(f"Top {plant_count(len(top))} by installed capacity")
        table = top[["name", "country", "primary_fuel", "capacity_mw"]].rename(
            columns={"name": "Plant", "country": "Country",
                     "primary_fuel": "Fuel", "capacity_mw": "Capacity (MW)"})
        table["Capacity (MW)"] = table["Capacity (MW)"].round(1)   # display only; chart uses full values
        st.dataframe(table, hide_index=True)

        # ============================================================
        # AI original:
        # st.markdown("**Top 3 at a glance**")
        # for i, row in top.head(3).iterrows():
        #     st.write(f"#{i + 1} {row['name']} ({row['country']}, {row['primary_fuel']}): "
        #              f"{row['capacity_mw']:,.0f} MW")
        # My change: the callouts only repeated the table's first 3 rows. I added each plant's
        # capacity factor (same 0% = "no estimate" rule as the map) so the callouts show that
        # big is not the same as productive.
        # Second change: my first version compared Walney 3 (28.8%) with Kamuthi (21.5%), but
        # all 780 UK wind plants share that 28.8%. It is the model's country-wide average, not
        # Walney's own output. Now a value is only called the plant's own when that fuel's
        # values vary within the country (cf_is_plant_specific); otherwise it is labeled.
        st.markdown("**Top 3 at a glance**")
        for i, row in top.head(3).iterrows():
            cf = row["capacity_factor"]
            if pd.isna(cf) or cf == 0:
                cf_text = "no output estimate"
            elif cf_is_plant_specific(df, row["country"], row["primary_fuel"]):
                cf_text = f"{cf:.1%} estimated capacity factor"
            else:
                cf_text = (f"{cf:.1%} capacity factor (a country-wide average for "
                           f"{row['country']} {row['primary_fuel'].lower()}, not this plant's own)")
            st.write(f"#{i + 1} {row['name']} ({row['country']}, {row['primary_fuel']}): "
                     f"{row['capacity_mw']:,.0f} MW, {cf_text}")

        fig = plot_top_plants(top, title=f"Top {plant_count(len(top)).title()} by Capacity")
        st.pyplot(fig)

        if len(top) < top_n:
            verb = "matches" if len(top) == 1 else "match"
            st.caption(f"Only {plant_count(len(top))} {verb} your filters, fewer than the "
                       f"{top_n} you asked for.")
        st.caption("Ranked by installed capacity (MW), the most a plant can produce at "
                   "once. A large plant is not necessarily the most productive: see the "
                   "Utilization page.")
        # AI original:
        # st.caption("Hydro is left out by default because large dams (up to 8,535 MW) "
        #            "would take every spot. Add it to compare.")
        # My change: the largest dam's size comes from the data instead of being typed in
        max_hydro = df[df["primary_fuel"] == "Hydro"]["capacity_mw"].max()
        st.caption(f"Hydro is left out by default because large dams (up to {max_hydro:,.0f} MW) "
                   "would take every spot. Add it to compare.")


elif page == "Utilization":
    # ============================================================
    # AI-GENERATED (Claude) - Feature 4: Utilization page
    # Question: do plants of each fuel actually run as hard as
    # their size suggests?
    # ============================================================
    st.header("Utilization: Do Plants Run as Hard as Their Size Suggests?")
    st.write("Capacity factor = energy a plant actually produced in a year ÷ what it "
             "would produce running at full power all year. 100% means never off.")

    # #[REUSE_FUNC] call site 2 (see country_picker)
    # AI original:
    # country = st.selectbox("Choose a country", sorted(df["country"].unique()), key="util_country")
    country = country_picker(df, key="util_country")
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
    # My addition: Brazil's 12 waste plants are estimated at exactly 0%, a data gap, not real
    # output. The AI's table showed 0.0% with no note, as if it were real.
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
    # AI original: no branches here, so both cases fell into the "same value" elif below and
    # read wrong, e.g. "All 1 Solar plants ... one country-wide average" and
    # "All 12 Waste plants ... given the same estimated capacity factor (0.0%)".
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

        # ============================================================
        # #[MANUAL_CALC] - Method: AUGMENT (my code, not AI-generated)
        # Before: the AI's page only used pandas .median(), .min() and .max() (AI original
        # below; it is still used above for the caption).
        # After: my own loop finds the lowest, highest, and average capacity factor: start
        # min and max at the first plant, update them when a plant beats them, and keep a
        # running sum for the average. The expander compares each result to pandas .min(),
        # .max(), .mean() and says whether all three match.
        # Why: it shows how these statistics are calculated without library functions,
        # and proves my loop gives the same answers as pandas.
        # ============================================================
        # AI original (kept live above; my loop is added beside it):
        # st.caption(f"{len(values)} plants. Median {values.median():.1%}, "
        #            f"range {values.min():.1%} to {values.max():.1%}.")

        low = values.iloc[0]                 # start min and max at the first plant
        high = values.iloc[0]
        total = 0.0
        for cf in values:
            if cf < low:
                low = cf                     # new lowest so far
            if cf > high:
                high = cf                    # new highest so far
            total = total + cf               # running sum for the average
        avg = total / len(values)

        loop_results = [low * 100, high * 100, avg * 100]
        pandas_results = [values.min() * 100, values.max() * 100, values.mean() * 100]
        matches = []
        for i in range(len(loop_results)):
            matches.append(abs(loop_results[i] - pandas_results[i]) < 0.000001)
        manual = pd.DataFrame({"Statistic": ["Minimum", "Maximum", "Average"],
                               "My loop (%)": [round(x, 2) for x in loop_results],
                               "Pandas (%)": [round(x, 2) for x in pandas_results],
                               "Match": matches})
        with st.expander("Check: my loop vs pandas .min(), .max(), .mean()"):
            st.dataframe(manual, hide_index=True)
            if False not in matches:
                st.success("My loop and pandas give the same minimum, maximum, and average.")
            else:
                st.error("My loop and pandas results don't match.")

    # AI original:
    # st.caption("Caution: generation values are 2017 *estimates* from a model, not measured "
    #            "output. For most fuels in most countries the model gives every plant the same "
    #            "country-wide average, so Median, Average, and Max match. 3,733 of 3,740 solar "
    #            "estimates do not account for plant age.")
    # My change: the solar counts (3,733 of 3,740) were typed in; now they come from the
    # source's estimate notes, and the sentence is skipped if the CSV lacks that column
    n_no_age, n_solar = solar_age_counts()
    age_note = ""
    if n_no_age > 0:
        age_note = (f" {n_no_age:,} of {n_solar:,} solar estimates do not account "
                    "for plant age.")
    st.caption("Caution: generation values are 2017 *estimates* from a model, not measured "
               "output. For most fuels in most countries the model gives every plant the same "
               "country-wide average, so Median, Average, and Max match." + age_note)

elif page == "Map":
    # ============================================================
    # AI-GENERATED (Claude) - Feature 5: Map page
    # Question: where are the plants of the fuels I care about,
    # and how big are they?
    # ============================================================
    st.header("Map: Where Are the Plants, and How Big Are They?")

    # #[REUSE_FUNC] call site 3 (see country_picker)
    # AI original:
    # country = st.selectbox("Country to map", sorted(df["country"].unique()), key="map_country")
    country = country_picker(df, key="map_country", label="Country to map")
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
           #                      zoom=COUNTRY_ZOOM.get(country, 4))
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
            # min/max limits keep every dot between 2 and 35 px in radius, whatever happens.
            # ============================================================
            # AI original (Map fix 1): radius_min_pixels=2, radius_max_pixels=15
            # My change: radius_max_pixels 15 -> 35 to go with the new plant_radius scale,
            # so the cap is only a safety limit and never flattens the largest plants.
            layer = pdk.Layer("ScatterplotLayer", data=points,
                              get_position=["longitude", "latitude"],
                              get_fill_color="color", get_radius="radius",
                              radius_units="'pixels'", radius_min_pixels=2,
                              radius_max_pixels=35, opacity=0.7,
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

            # AI original:
            # st.caption(f"Showing {len(points):,} plants. Dots are placed at plant locations "
            #            "from the source data and sized by installed capacity (MW), not by "
            #            "actual output. Hover over a dot for details.")
            # My change: plant_count() so one plant reads "1 plant", not "1 plants"
            st.caption(f"Showing {plant_count(len(points))}. Dots are placed at plant locations "
                       "from the source data and sized by installed capacity (MW), not by "
                       "actual output. Hover over a dot for details.")
