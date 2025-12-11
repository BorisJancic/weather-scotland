#!/usr/bin/env python3
"""
Plot rainfall bar chart for a specific location and time period.
Usage:
    python rainfall_at_location.py --latt 58 --long -4 -t Feb
    python rainfall_at_location.py --latt 58 --long -4 -t 2024
"""

import argparse
import os
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from datetime import datetime
from scipy.spatial.distance import cdist
from main import load_daily_rainfall, load_stations

def parse_time_argument(time_str):
    """
    Parse time argument to determine if it's a month, 'all'/'all_monthly', or 'all_daily'.
    Returns: (type, value) where type is 'month', 'all_monthly', or 'all_daily', 
             value is int (1-12 for month, None for all modes)
    """
    time_str = time_str.strip()
    time_lower = time_str.lower()
    
    # Check for 'All' modes
    if time_lower in ['all', 'all_monthly']:
        return ('all_monthly', None)
    if time_lower == 'all_daily':
        return ('all_daily', None)
    
    # Try to parse as month name
    month_names = {
        'january': 1, 'jan': 1,
        'february': 2, 'feb': 2,
        'march': 3, 'mar': 3,
        'april': 4, 'apr': 4,
        'may': 5,
        'june': 6, 'jun': 6,
        'july': 7, 'jul': 7,
        'august': 8, 'aug': 8,
        'september': 9, 'sep': 9, 'sept': 9,
        'october': 10, 'oct': 10,
        'november': 11, 'nov': 11,
        'december': 12, 'dec': 12
    }
    
    if time_lower in month_names:
        return ('month', month_names[time_lower])
    
    raise ValueError(f"Could not parse time argument '{time_str}'. Use a month name (e.g., 'Jan', 'February'), 'All'/'all_monthly', or 'all_daily'.")

def find_nearest_station(target_lat, target_lon, stations_df):
    """
    Find the nearest weather station to the given coordinates.
    Returns: (station_id, distance_km)
    """
    # Calculate distances using Haversine-like approach (Euclidean for small distances)
    # For Scotland, we can approximate with simple distance
    stations_df = stations_df.copy()
    stations_df['distance'] = np.sqrt(
        (stations_df['latitude'] - target_lat)**2 + 
        (stations_df['longitude'] - target_lon)**2
    ) * 111  # Approximate km per degree
    
    nearest_idx = stations_df['distance'].idxmin()
    nearest_station = stations_df.loc[nearest_idx]
    
    return nearest_station['station_id'], nearest_station['distance'], nearest_station

def filter_rainfall_by_time(rainfall_df, time_type, time_value):
    """
    Filter rainfall data by month or return all data.
    Returns: filtered DataFrame
    """
    if time_type == 'month':
        # Filter to specific month across all years
        rainfall_df = rainfall_df[rainfall_df['Timestamp'].dt.month == time_value].copy()
    elif time_type in ['all_monthly', 'all_daily']:
        # Return all data (no filtering)
        rainfall_df = rainfall_df.copy()
    
    return rainfall_df

def plot_rainfall_bar_chart(rainfall_df, station_info, time_type, time_value, target_lat, target_lon, filename):
    """
    Create a bar chart of rainfall over time.
    """
    if rainfall_df.empty:
        print(f"No rainfall data found for the specified time period.")
        return
    
    # Sort by date
    rainfall_df = rainfall_df.sort_values('Timestamp').copy()
    
    # Create figure
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # Prepare data for plotting
    if time_type == 'month':
        # For monthly data, show daily bars for the most recent year with data
        if not rainfall_df.empty:
            most_recent_year = rainfall_df['Timestamp'].dt.year.max()
            rainfall_df_month = rainfall_df[rainfall_df['Timestamp'].dt.year == most_recent_year].copy()
            if rainfall_df_month.empty:
                rainfall_df_month = rainfall_df.copy()
        else:
            rainfall_df_month = rainfall_df.copy()
        
        dates = rainfall_df_month['Timestamp']
        rainfall = rainfall_df_month['Rainfall_mm'].values
        x_labels = dates.dt.strftime('%Y-%m-%d').tolist()  # Convert to list for indexing
        month_name = datetime(2000, time_value, 1).strftime('%B')
        year_str = f" {dates.dt.year.iloc[0]}" if not dates.empty else ""
        title = f"Daily Rainfall in {month_name}{year_str} at {target_lat:.2f}°N, {abs(target_lon):.2f}°W"
        xlabel = "Date"
    elif time_type == 'all_monthly':
        # For all data, group by month only (combining all years)
        rainfall_df['Month'] = rainfall_df['Timestamp'].dt.month
        monthly_totals = rainfall_df.groupby('Month')['Rainfall_mm'].sum().reset_index()
        monthly_totals = monthly_totals.sort_values('Month')
        
        # Create month names for labels
        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                      'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        x_labels = [month_names[int(m-1)] for m in monthly_totals['Month']]
        rainfall = monthly_totals['Rainfall_mm']
        title = f"Monthly Rainfall (All Years Combined) at {target_lat:.2f}°N, {abs(target_lon):.2f}°W"
        xlabel = "Month"
    else:  # all_daily
        # For all daily data, show all daily bars (no grouping)
        dates = rainfall_df['Timestamp']
        rainfall = rainfall_df['Rainfall_mm'].values
        x_labels = dates.dt.strftime('%Y-%m-%d').tolist()  # Convert to list for indexing
        title = f"Daily Rainfall (All Data) at {target_lat:.2f}°N, {abs(target_lon):.2f}°W"
        xlabel = "Date"
    
    # Create bar chart
    bars = ax.bar(range(len(rainfall)), rainfall, color='steelblue', alpha=0.7, edgecolor='navy', linewidth=0.5)
    
    # Customize plot
    ax.set_xlabel(xlabel, fontsize=12)
    ax.set_ylabel('Rainfall (mm)', fontsize=12)
    ax.set_title(title, fontsize=14, fontweight='bold')
    ax.grid(True, alpha=0.3, axis='y')
    
    # Set x-axis labels
    # Ensure x_labels is a list for indexing
    if not isinstance(x_labels, list):
        x_labels = list(x_labels)
    
    if len(x_labels) > 30:
        # For many daily points, show every nth label
        step = max(1, len(x_labels) // 20)
        ax.set_xticks(range(0, len(x_labels), step))
        ax.set_xticklabels([x_labels[i] for i in range(0, len(x_labels), step)], rotation=45, ha='right')
    else:
        ax.set_xticks(range(len(x_labels)))
        ax.set_xticklabels(x_labels, rotation=45, ha='right')
    
    # Add station info text
    station_text = f"Nearest Station: {station_info['name']} (ID: {station_info['station_id']})\n"
    station_text += f"Distance: {station_info['distance']:.2f} km from ({target_lat:.2f}°N, {abs(target_lon):.2f}°W)"
    ax.text(0.02, 0.98, station_text, transform=ax.transAxes, 
            fontsize=9, verticalalignment='top', 
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    # Add statistics
    total_rainfall = rainfall.sum()
    avg_rainfall = rainfall.mean()
    max_rainfall = rainfall.max()
    stats_text = f"Total: {total_rainfall:.1f} mm\nAverage: {avg_rainfall:.1f} mm\nMax: {max_rainfall:.1f} mm"
    ax.text(0.98, 0.98, stats_text, transform=ax.transAxes, 
            fontsize=9, verticalalignment='top', horizontalalignment='right',
            bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.5))
    
    plt.tight_layout()
    
    # Save plot
    os.makedirs('images', exist_ok=True)
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    print(f"Plot saved to: {filename}")
    
    plt.show()

def main():
    parser = argparse.ArgumentParser(
        description='Plot rainfall bar chart for a specific location and time period',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python rainfall_at_location.py --latt 58 --long -4 -t Feb
  python rainfall_at_location.py --latt 58 --long -4 -t February
  python rainfall_at_location.py --latt 58 --long -4 -t All
  python rainfall_at_location.py --latt 58 --long -4 -t all_monthly
  python rainfall_at_location.py --latt 58 --long -4 -t all_daily
  python rainfall_at_location.py --station_id 494729 -t Feb
  python rainfall_at_location.py --station_id 494729 -t all_daily
        """
    )
    
    parser.add_argument('--latt', '--lat', type=float, required=False,
                        help='Latitude (north, positive value). Required if --station_id not provided.')
    parser.add_argument('--long', '--lon', type=float, required=False,
                        help='Longitude (west, negative value). Required if --station_id not provided.')
    parser.add_argument('--station_id', '--station-id', type=int, required=False,
                        help='Station ID to use directly. If provided, --latt and --long are ignored.')
    parser.add_argument('-t', '--time', type=str, required=True,
                        help='Time period: month name (e.g., "Jan", "February"), "All"/"all_monthly" for monthly totals, or "all_daily" for all daily data')
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.station_id is None:
        if args.latt is None or args.long is None:
            parser.error("Either --station_id must be provided, or both --latt and --long must be provided.")
    
    # Parse time argument
    try:
        time_type, time_value = parse_time_argument(args.time)
    except ValueError as e:
        print(f"Error: {e}")
        return
    
    # Load stations
    try:
        stations_df = load_stations()
    except Exception as e:
        print(f"Error loading stations: {e}")
        return
    
    # Get station info
    if args.station_id is not None:
        # Use provided station_id
        station_id = args.station_id
        station_row = stations_df[stations_df['station_id'] == station_id]
        if station_row.empty:
            print(f"Error: Station ID {station_id} not found in stations database.")
            return
        station_info = station_row.iloc[0].to_dict()
        target_lat = station_info['latitude']
        target_lon = station_info['longitude']
        distance = 0.0  # Using station directly, so distance is 0
        print(f"Using station: {station_info['name']} (ID: {station_id})")
        print(f"  Station location: {target_lat:.4f}°N, {abs(target_lon):.4f}°W")
    else:
        # Find nearest station using coordinates
        # Ensure longitude is negative for west
        if args.long > 0:
            print(f"Warning: Longitude is positive ({args.long}). Assuming west (negative). Converting to {-args.long}.")
            target_lon = -args.long
        else:
            target_lon = args.long
        
        target_lat = args.latt
        
        print(f"Finding nearest station to ({target_lat}°N, {abs(target_lon)}°W)...")
        
        station_id, distance, station_info = find_nearest_station(target_lat, target_lon, stations_df)
        print(f"Found nearest station: {station_info['name']} (ID: {station_id})")
        print(f"  Distance: {distance:.2f} km")
        print(f"  Station location: {station_info['latitude']:.4f}°N, {abs(station_info['longitude']):.4f}°W")
    
    # Load rainfall data
    try:
        rainfall_df = load_daily_rainfall()
    except Exception as e:
        print(f"Error loading rainfall data: {e}")
        print("Please run main.py to fetch rainfall data first.")
        return
    
    # Filter to nearest station
    rainfall_df = rainfall_df[rainfall_df['station_id'] == station_id].copy()
    
    if rainfall_df.empty:
        print(f"No rainfall data found for station {station_id}.")
        return
    
    # Filter by time period
    rainfall_df = filter_rainfall_by_time(rainfall_df, time_type, time_value)
    
    # Add distance info to station_info for display
    station_info['distance'] = distance
    
    # Construct filename
    os.makedirs('images', exist_ok=True)
    if time_type == 'month':
        time_str = datetime(2000, time_value, 1).strftime('%B').lower()
    elif time_type == 'all_monthly':
        time_str = 'all_monthly'
    else:  # all_daily
        time_str = 'all_daily'
    
    if args.station_id is not None:
        filename = os.path.join('images', f'rainfall_station_{station_id}_{time_str}.png')
    else:
        filename = os.path.join('images', f'rainfall_at_location_{target_lat}_{abs(target_lon)}_{time_str}.png')
    
    # Plot
    plot_rainfall_bar_chart(rainfall_df, station_info, time_type, time_value, target_lat, target_lon, filename)
    
    print(f"\nTotal rainfall: {rainfall_df['Rainfall_mm'].sum():.1f} mm")
    print(f"Average daily rainfall: {rainfall_df['Rainfall_mm'].mean():.1f} mm")
    print(f"Max daily rainfall: {rainfall_df['Rainfall_mm'].max():.1f} mm")

if __name__ == "__main__":
    main()

