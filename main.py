# Data management interface for fetching and loading weather station data
# Use fetch functions to download data from APIs and save to CSV
# Use load functions to read cached data from CSV files

import os
import pandas as pd
import requests
import json
from io import StringIO
from datetime import datetime, timedelta

DATA_FOLDER = 'data'
STATIONS_CSV = os.path.join(DATA_FOLDER, 'stations.csv')
RAINFALL_CSV = os.path.join(DATA_FOLDER, 'daily_rainfall.csv')

def ensure_data_folder():
    """Create data folder if it doesn't exist."""
    os.makedirs(DATA_FOLDER, exist_ok=True)

def extract_station_data(station):
    """Extract station data from dict format."""
    if isinstance(station, dict):
        lat = station.get('station_latitude') or station.get('latitude') or station.get('lat')
        lon = station.get('station_longitude') or station.get('longitude') or station.get('lon') or station.get('lng')
        if lat and lon:
            return {
                'station_id': station.get('station_no', station.get('stationId', station.get('station_id', station.get('id', 'Unknown')))),
                'latitude': float(lat),
                'longitude': float(lon),
                'name': station.get('station_name', station.get('stationName', station.get('name', 'Unknown')))
            }
    return None

def parse_json_data(data):
    """Parse JSON data and extract stations."""
    stations = []
    if isinstance(data, list):
        data_list = data
    elif isinstance(data, dict):
        data_list = data.get('stations', data.get('data', data.get('results', [data])))
        if not isinstance(data_list, list):
            data_list = [data_list]
    else:
        return stations
    
    for item in data_list:
        station = extract_station_data(item)
        if station:
            stations.append(station)
    return stations

def fetch_stations():
    """Fetch all weather stations from SEPA API and save to CSV."""
    print("Fetching all weather stations from SEPA API...")
    ensure_data_folder()
    
    endpoints = [
        ('https://timeseries.sepa.org.uk/KiWIS/KiWIS', {
            'service': 'kisters', 'type': 'queryServices', 'datasource': '0',
            'request': 'getstationlist', 'stationparameter_name': 'Rain',
            'flatten': 'true', 'returnfields': 'station_name,station_no,station_latitude,station_longitude',
            'format': 'json'
        }),
        ('https://www2.sepa.org.uk/rainfall/api/Stations', {'format': 'json'}),
        ('https://www2.sepa.org.uk/rainfall/api/Stations', {'csv': 'true'})
    ]
    
    stations_data = []
    for url, params in endpoints:
        try:
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                if 'csv' in params.get('csv', ''):
                    df = pd.read_csv(StringIO(response.text))
                    lat_col = next((c for c in df.columns if 'lat' in c.lower()), None)
                    lon_col = next((c for c in df.columns if 'lon' in c.lower() or 'lng' in c.lower()), None)
                    id_col = next((c for c in df.columns if 'id' in c.lower() or 'station' in c.lower()), None)
                    name_col = next((c for c in df.columns if 'name' in c.lower()), None)
                    if lat_col and lon_col:
                        for _, row in df.iterrows():
                            if pd.notna(row[lat_col]) and pd.notna(row[lon_col]):
                                stations_data.append({
                                    'station_id': row[id_col] if id_col and pd.notna(row[id_col]) else 'Unknown',
                                    'latitude': float(row[lat_col]),
                                    'longitude': float(row[lon_col]),
                                    'name': row[name_col] if name_col and pd.notna(row[name_col]) else 'Unknown'
                                })
                else:
                    stations_data.extend(parse_json_data(response.json()))
                if stations_data:
                    print(f"  Fetched {len(stations_data)} stations from {url}")
                    break
        except Exception as e:
            print(f"  Error with {url}: {e}")
            continue
    
    # Remove duplicates
    seen = set()
    unique_stations = []
    for station in stations_data:
        key = (round(station['latitude'], 4), round(station['longitude'], 4))
        if key not in seen:
            seen.add(key)
            unique_stations.append(station)
    
    if not unique_stations:
        raise Exception("Could not fetch station data from SEPA API")
    
    stations_df = pd.DataFrame(unique_stations)
    stations_df.to_csv(STATIONS_CSV, index=False)
    print(f"Saved {len(stations_df)} stations to {STATIONS_CSV}")
    return stations_df

def fetch_daily_rainfall_5years(max_stations=None):
    """Fetch daily rainfall data for last year for all stations and save to CSV.
    
    Args:
        max_stations: Maximum number of stations to fetch (None for all stations)
    """
    print("Fetching daily rainfall data for last year...")
    ensure_data_folder()
    
    # Load stations
    if not os.path.exists(STATIONS_CSV):
        print("Stations CSV not found. Fetching stations first...")
        stations_df = fetch_stations()
    else:
        stations_df = pd.read_csv(STATIONS_CSV)
    
    # Filter to valid station IDs
    stations_df = stations_df[stations_df['station_id'] != 'Unknown'].copy()
    stations_df = stations_df[stations_df['station_id'].astype(str).str.isdigit()]
    
    # Limit to max_stations if specified
    if max_stations is not None:
        stations_df = stations_df.head(max_stations)
        print(f"Limiting to first {max_stations} stations...")
    
    print(f"Fetching rainfall data for {len(stations_df)} stations...")
    
    all_rainfall_data = []
    current_year = datetime.now().year
    
    for idx, row in stations_df.iterrows():
        station_id = int(row['station_id'])
        station_name = row['name']
        print(f"  Fetching data for station {station_id} ({station_name})...")
        
        try:
            url = f"https://www2.sepa.org.uk/rainfall/api/Daily/{station_id}"
            params = {'csv': 'true', 'all': 'true'}
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                df = pd.read_csv(StringIO(response.text))
                if len(df.columns) >= 2:
                    df.columns = ['Timestamp', 'Rainfall_mm']
                    df['Timestamp'] = pd.to_datetime(df['Timestamp'], dayfirst=True, errors='coerce')
                    df['Rainfall_mm'] = pd.to_numeric(df['Rainfall_mm'], errors='coerce').fillna(0)
                    
                    # Filter to last year
                    cutoff_date = datetime(current_year - 1, 1, 1)
                    df = df[df['Timestamp'] >= cutoff_date]
                    
                    if not df.empty:
                        df['station_id'] = station_id
                        df['station_name'] = station_name
                        df['latitude'] = row['latitude']
                        df['longitude'] = row['longitude']
                        all_rainfall_data.append(df)
                        print(f"    Got {len(df)} days of data")
        except Exception as e:
            print(f"    Error fetching data for station {station_id}: {e}")
            continue
    
    if not all_rainfall_data:
        raise Exception("Could not fetch rainfall data for any stations")
    
    # Combine all data
    combined_df = pd.concat(all_rainfall_data, ignore_index=True)
    combined_df = combined_df[['station_id', 'station_name', 'latitude', 'longitude', 'Timestamp', 'Rainfall_mm']]
    combined_df = combined_df.sort_values(['station_id', 'Timestamp'])
    
    combined_df.to_csv(RAINFALL_CSV, index=False)
    print(f"\nSaved {len(combined_df)} daily rainfall records to {RAINFALL_CSV}")
    print(f"  Covering {combined_df['station_id'].nunique()} stations")
    print(f"  Date range: {combined_df['Timestamp'].min()} to {combined_df['Timestamp'].max()}")
    
    return combined_df

def load_stations():
    """Load stations data from CSV."""
    if not os.path.exists(STATIONS_CSV):
        raise FileNotFoundError(f"Stations CSV not found at {STATIONS_CSV}. Run fetch_stations() first.")
    return pd.read_csv(STATIONS_CSV)

def load_daily_rainfall():
    """Load daily rainfall data from CSV."""
    if not os.path.exists(RAINFALL_CSV):
        raise FileNotFoundError(f"Rainfall CSV not found at {RAINFALL_CSV}. Run fetch_daily_rainfall_5years() first.")
    df = pd.read_csv(RAINFALL_CSV)
    df['Timestamp'] = pd.to_datetime(df['Timestamp'])
    return df

def get_station_rainfall(station_id, start_date=None, end_date=None):
    """Get rainfall data for a specific station."""
    df = load_daily_rainfall()
    df = df[df['station_id'] == station_id].copy()
    
    if start_date:
        df = df[df['Timestamp'] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df['Timestamp'] <= pd.to_datetime(end_date)]
    
    return df

def get_yearly_rainfall(year=None):
    """Get yearly rainfall totals for all stations."""
    df = load_daily_rainfall()
    
    if year:
        df = df[df['Timestamp'].dt.year == year]
    
    yearly_totals = df.groupby(['station_id', 'station_name', 'latitude', 'longitude', df['Timestamp'].dt.year])['Rainfall_mm'].sum().reset_index()
    yearly_totals.columns = ['station_id', 'station_name', 'latitude', 'longitude', 'year', 'yearly_rainfall_mm']
    
    return yearly_totals

def get_monthly_rainfall(month=None):
    """Get monthly rainfall totals for all stations.
    
    Args:
        month: Month number (1-12) to filter, or None for all months
               For overlapping months (e.g., Dec from different years), all are included
    
    Returns:
        DataFrame with columns: station_id, station_name, latitude, longitude, month, monthly_rainfall_mm
    """
    df = load_daily_rainfall()
    
    # Extract month number (1-12) regardless of year
    df['month'] = df['Timestamp'].dt.month
    
    if month:
        df = df[df['month'] == month]
    
    # Group by station and month (combining same month from different years)
    monthly_totals = df.groupby(['station_id', 'station_name', 'latitude', 'longitude', 'month'])['Rainfall_mm'].sum().reset_index()
    monthly_totals.columns = ['station_id', 'station_name', 'latitude', 'longitude', 'month', 'monthly_rainfall_mm']
    
    return monthly_totals

if __name__ == "__main__":
    import sys

    max_stations_to_fetch = 1_000
        
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == 'fetch_stations':
            fetch_stations()
        elif command == 'fetch_rainfall':
            fetch_daily_rainfall_5years(max_stations=max_stations_to_fetch)
        elif command == 'fetch_all':
            fetch_stations()
            fetch_daily_rainfall_5years(max_stations=max_stations_to_fetch)
        else:
            print("Usage: python main.py [fetch_stations|fetch_rainfall|fetch_all]")
    else:
        print("Data Management Interface")
        print("=" * 50)
        print("\nFetch functions:")
        print("  fetch_stations()           - Fetch all weather stations")
        print("  fetch_daily_rainfall_5years() - Fetch daily rainfall for last 5 years")
        print("\nLoad functions:")
        print("  load_stations()            - Load stations from CSV")
        print("  load_daily_rainfall()      - Load daily rainfall from CSV")
        print("  get_station_rainfall(station_id) - Get rainfall for specific station")
        print("  get_yearly_rainfall(year)  - Get yearly totals for all stations")
        print("\nCommand line usage:")
        print("  python main.py fetch_stations")
        print("  python main.py fetch_rainfall")
        print("  python main.py fetch_all")

