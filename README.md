# Scotland Weather Data Analysis

A Python project for analyzing rainfall, drought, and dry spell patterns across Scotland using data from the Scottish Environment Protection Agency (SEPA).

## Features

- **Station Mapping**: Visualize all SEPA weather stations on a map of Scotland
- **Yearly Rainfall Contours**: Generate contour plots showing yearly rainfall distribution
- **Monthly Rainfall Contours**: Display 12 monthly rainfall contour plots
- **Location-Specific Analysis**: Get rainfall bar charts for specific locations or stations
- **Drought Analysis**: Identify dry spells and calculate drought indicators across Scotland

## Installation

1. Clone or download this repository

2. Create a virtual environment:
```bash
python3 -m venv .venv
```

3. Activate the virtual environment:
   - On macOS/Linux:
     ```bash
     source .venv/bin/activate
     ```
   - On Windows:
     ```bash
     .venv\Scripts\activate
     ```

4. Install dependencies:
```bash
pip install -r requirements.txt
```

## Setup

Before using the analysis tools, you need to fetch and cache the weather data:

```bash
python3 main.py
```

This will:
- Fetch all weather station metadata and save to `data/stations.csv`
- Fetch daily rainfall data for the last year for all stations and save to `data/daily_rainfall.csv`

**Note**: The data fetching may take some time depending on the number of stations and API response times.

## Usage

### Station Map

Plot all SEPA weather stations on a map of Scotland:
```bash
python3 locations.py
```

### Yearly Rainfall Contour

Generate a contour plot of yearly rainfall:
```bash
python3 yearly_rainfall.py
```

The script supports configuration variables at the bottom:
- `year`: Year to plot (None for all available data)
- `min_rainfall`, `max_rainfall`: Color scale range (None for auto)
- `buffer_radius`: Buffer radius for contour extension
- `softness`: Opacity of contour overlay (0.0-1.0)
- `border_thickness`, `border_intensity`, `border_color`: Border styling

### Monthly Rainfall Contour

Generate 12 monthly rainfall contour plots:
```bash
python3 monthly_rainfall.py
```

### Rainfall at Specific Location

Get rainfall bar charts for a specific location or station:

**Using coordinates:**
```bash
python3 rainfall_at_location.py --latt 58 --long -4 -t Feb
python3 rainfall_at_location.py --latt 58 --long -4 -t all_monthly
python3 rainfall_at_location.py --latt 58 --long -4 -t all_daily
```

**Using station ID:**
```bash
python3 rainfall_at_location.py --station_id 494729 -t Feb
python3 rainfall_at_location.py --station_id 494729 -t all_daily
```

**Time options:**
- Month name (e.g., `Feb`, `February`): Shows daily rainfall for that month
- `all` or `all_monthly`: Shows monthly totals (all years combined)
- `all_daily`: Shows all daily data points

### Drought Analysis

Analyze drought and dry spell patterns:

**All data:**
```bash
python3 drought_analysis.py
```

**Specific month range:**
```bash
python3 drought_analysis.py -s Jan -e July
python3 drought_analysis.py --start_month January --end_month December
```

**Options:**
- `-s, --start_month`: Start month (inclusive)
- `-e, --end_month`: End month (inclusive)
- Months are year-agnostic (includes all years in the dataset)
- Supports wrap-around ranges (e.g., November to February)

## Output Files

### Data Files (in `data/` folder)
- `stations.csv`: Weather station metadata (ID, name, latitude, longitude)
- `daily_rainfall.csv`: Daily rainfall measurements for all stations
- `yearly_rainfall_data*.csv`: Aggregated yearly rainfall data
- `monthly_rainfall_data.csv`: Aggregated monthly rainfall data
- `dry_spells.csv`: Identified dry spell periods
- `drought_indicators.csv`: Drought status for each station
- `rainfall_deficits.csv`: Rainfall deficit calculations

### Image Files (in `images/` folder)
- `scotland_sepa_stations_map.png`: Map of all weather stations
- `scotland_map.png`: Basic map of Scotland
- `yearly_rainfall_contour*.png`: Yearly rainfall contour plots
- `monthly_rainfall_contour.png`: Monthly rainfall contour plots
- `rainfall_at_location_*.png`: Location-specific rainfall charts
- `drought_status_map.png`: Drought status visualization
- `dry_spell_duration_map.png`: Dry spell duration visualization

## Configuration

### Dry Spell Threshold

The dry spell threshold (default: 0.2 mm) can be adjusted in `drought_analysis.py`:
```python
DRY_SPELL_THRESHOLD_MM = 0.2  # Rainfall threshold in mm for considering a day as "dry"
```

### Data Fetching

In `main.py`, you can limit the number of stations fetched for testing:
```python
# In fetch_daily_rainfall_5years() function
max_stations = None  # Set to a number to limit, or None for all stations
```

## Project Structure

```
Weather/
├── main.py                 # Data management (fetch/load from CSV)
├── locations.py            # Station map visualization
├── map.py                  # Basic Scotland map
├── yearly_rainfall.py      # Yearly rainfall contour plots
├── monthly_rainfall.py      # Monthly rainfall contour plots
├── rainfall_at_location.py # Location-specific rainfall analysis
├── drought_analysis.py     # Drought and dry spell analysis
├── requirements.txt        # Python dependencies
├── README.md              # This file
├── data/                  # CSV data files (created after running main.py)
└── images/                # Generated plot images
```

## Data Sources

This project uses data from:
- **SEPA (Scottish Environment Protection Agency)**: Weather station metadata and rainfall data
  - KiWIS API for station information
  - Rainfall API for daily rainfall measurements

## Notes

- All data is cached locally in CSV files to avoid repeated API calls
- Longitude values should be negative for west (the program will auto-convert if positive)
- The drought analysis uses an adaptive lookback period (30-90 days) based on available data
- Map projections use Mercator for correct geographic proportions

## License

This project is for educational and research purposes. Please respect SEPA's data usage policies when using their APIs.

