#!/usr/bin/env python3
"""
Analyze drought and dry spell patterns across Scotland.
Identifies dry spells (consecutive days with low rainfall) and calculates drought indicators.
"""

import os
import argparse
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from datetime import datetime, timedelta
from main import load_stations, load_daily_rainfall

# Configuration
DRY_SPELL_THRESHOLD_MM = 0.2  # Rainfall threshold in mm for considering a day as "dry" (typical rain gauge sensitivity)

def parse_month(month_str):
    """
    Parse month name to month number (1-12).
    Returns: int (1-12) or None if invalid
    """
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
    
    month_lower = month_str.strip().lower()
    return month_names.get(month_lower)

def filter_by_month_range(rainfall_df, start_month=None, end_month=None):
    """
    Filter rainfall data to include only dates within the month range (inclusive, across all years).
    
    Args:
        rainfall_df: DataFrame with 'Timestamp' column
        start_month: Start month (1-12) or None for no start limit
        end_month: End month (1-12) or None for no end limit
    
    Returns:
        Filtered DataFrame
    """
    if start_month is None and end_month is None:
        return rainfall_df.copy()
    
    rainfall_df = rainfall_df.copy()
    rainfall_df['month'] = rainfall_df['Timestamp'].dt.month
    
    if start_month is not None and end_month is not None:
        # Handle wrap-around (e.g., Nov to Feb)
        if start_month <= end_month:
            # Normal range (e.g., Jan to July)
            mask = (rainfall_df['month'] >= start_month) & (rainfall_df['month'] <= end_month)
        else:
            # Wrap-around range (e.g., Nov to Feb)
            mask = (rainfall_df['month'] >= start_month) | (rainfall_df['month'] <= end_month)
    elif start_month is not None:
        # Only start month specified
        mask = rainfall_df['month'] >= start_month
    else:
        # Only end month specified
        mask = rainfall_df['month'] <= end_month
    
    filtered = rainfall_df[mask].copy()
    filtered = filtered.drop(columns=['month'])
    return filtered

def identify_dry_spells(rainfall_df, dry_threshold=0.2, min_dry_days=5):
    """
    Identify dry spells (consecutive days with rainfall below threshold).
    
    Args:
        rainfall_df: DataFrame with columns ['station_id', 'Timestamp', 'Rainfall_mm']
        dry_threshold: Rainfall threshold in mm (default 0.2mm - typical rain gauge sensitivity)
        min_dry_days: Minimum consecutive dry days to count as a dry spell
    
    Returns:
        DataFrame with dry spell information
    """
    dry_spells = []
    
    for station_id in rainfall_df['station_id'].unique():
        station_data = rainfall_df[rainfall_df['station_id'] == station_id].copy()
        station_data = station_data.sort_values('Timestamp').reset_index(drop=True)
        
        # Mark dry days
        station_data['is_dry'] = station_data['Rainfall_mm'] < dry_threshold
        
        # Find consecutive dry periods
        station_data['dry_group'] = (station_data['is_dry'] != station_data['is_dry'].shift()).cumsum()
        
        # Group by dry periods
        for group_id, group_data in station_data.groupby('dry_group'):
            if group_data['is_dry'].iloc[0] and len(group_data) >= min_dry_days:
                dry_spells.append({
                    'station_id': station_id,
                    'start_date': group_data['Timestamp'].min(),
                    'end_date': group_data['Timestamp'].max(),
                    'duration_days': len(group_data),
                    'total_rainfall_mm': group_data['Rainfall_mm'].sum(),
                    'avg_rainfall_mm': group_data['Rainfall_mm'].mean()
                })
    
    return pd.DataFrame(dry_spells)

def calculate_rainfall_deficit(rainfall_df, reference_period_days=30):
    """
    Calculate cumulative rainfall deficit compared to a reference period.
    
    Args:
        rainfall_df: DataFrame with columns ['station_id', 'Timestamp', 'Rainfall_mm']
        reference_period_days: Number of days to use for reference average
    
    Returns:
        DataFrame with deficit information
    """
    deficits = []
    
    for station_id in rainfall_df['station_id'].unique():
        station_data = rainfall_df[rainfall_df['station_id'] == station_id].copy()
        station_data = station_data.sort_values('Timestamp').reset_index(drop=True)
        
        # Calculate rolling average
        station_data['rolling_avg'] = station_data['Rainfall_mm'].rolling(
            window=reference_period_days, min_periods=1
        ).mean()
        
        # Calculate cumulative deficit (negative when below average)
        station_data['cumulative_deficit'] = (
            station_data['Rainfall_mm'] - station_data['rolling_avg']
        ).cumsum()
        
        # Get latest values
        latest = station_data.iloc[-1]
        deficits.append({
            'station_id': station_id,
            'latest_date': latest['Timestamp'],
            'current_deficit_mm': latest['cumulative_deficit'],
            'rolling_avg_mm': latest['rolling_avg'],
            'recent_rainfall_mm': station_data['Rainfall_mm'].tail(reference_period_days).sum()
        })
    
    return pd.DataFrame(deficits)

def calculate_drought_indicators(rainfall_df, lookback_days=90):
    """
    Calculate simple drought indicators based on recent rainfall.
    
    Args:
        rainfall_df: DataFrame with columns ['station_id', 'Timestamp', 'Rainfall_mm']
        lookback_days: Number of days to look back for drought calculation
    
    Returns:
        DataFrame with drought indicators
    """
    indicators = []
    
    for station_id in rainfall_df['station_id'].unique():
        station_data = rainfall_df[rainfall_df['station_id'] == station_id].copy()
        station_data = station_data.sort_values('Timestamp').reset_index(drop=True)
        
        if len(station_data) < lookback_days:
            continue
        
        # Get recent data
        recent_data = station_data.tail(lookback_days)
        
        # Calculate metrics
        total_rainfall = recent_data['Rainfall_mm'].sum()
        avg_daily = recent_data['Rainfall_mm'].mean()
        dry_days = (recent_data['Rainfall_mm'] < DRY_SPELL_THRESHOLD_MM).sum()
        max_dry_streak = 0
        current_streak = 0
        
        for rain in recent_data['Rainfall_mm']:
            if rain < DRY_SPELL_THRESHOLD_MM:
                current_streak += 1
                max_dry_streak = max(max_dry_streak, current_streak)
            else:
                current_streak = 0
        
        # Simple drought classification
        if total_rainfall < lookback_days * 1.0:  # Less than 1mm/day average
            drought_status = 'Severe'
        elif total_rainfall < lookback_days * 2.0:  # Less than 2mm/day average
            drought_status = 'Moderate'
        elif total_rainfall < lookback_days * 3.0:  # Less than 3mm/day average
            drought_status = 'Mild'
        else:
            drought_status = 'Normal'
        
        indicators.append({
            'station_id': station_id,
            'lookback_days': lookback_days,
            'total_rainfall_mm': total_rainfall,
            'avg_daily_rainfall_mm': avg_daily,
            'dry_days_count': dry_days,
            'max_dry_streak_days': max_dry_streak,
            'drought_status': drought_status
        })
    
    return pd.DataFrame(indicators)

def plot_drought_map(stations_df, drought_df, title="Drought Status Across Scotland", lookback_days=90, month_range_str=""):
    """
    Plot drought status on a map of Scotland.
    """
    # Merge with station locations
    merged = drought_df.merge(stations_df[['station_id', 'latitude', 'longitude', 'name']], 
                              on='station_id', how='left')
    
    # Filter to Scotland bounds
    bounds = {'min_lat': 54.5, 'max_lat': 61.0, 'min_lon': -8.0, 'max_lon': -0.5}
    merged = merged[
        (merged['latitude'].between(bounds['min_lat'], bounds['max_lat'])) &
        (merged['longitude'].between(bounds['min_lon'], bounds['max_lon']))
    ].copy()
    
    # Create map with Mercator projection (auto-sized)
    fig = plt.figure(figsize=(7, 9))
    ax = plt.axes(projection=ccrs.Mercator())
    
    # Set extent
    ax.set_extent([-9.0, 0.5, 54.0, 61.5], crs=ccrs.PlateCarree())
    
    # Add map features (same style as other files)
    ax.add_feature(cfeature.COASTLINE.with_scale('50m'), linewidth=0.8, edgecolor='gray', zorder=4)
    ax.add_feature(cfeature.BORDERS.with_scale('50m'), linewidth=0.5, edgecolor='gray', linestyle='--', zorder=4)
    ax.add_feature(cfeature.LAND.with_scale('50m'), facecolor='lightgray', alpha=0.5, zorder=1)
    ax.add_feature(cfeature.OCEAN.with_scale('50m'), facecolor='lightblue', alpha=0.5, zorder=0)
    ax.add_feature(cfeature.LAKES.with_scale('50m'), facecolor='lightblue', alpha=0.3, zorder=2)
    
    # Color map for drought status
    status_colors = {
        'Normal': 'green',
        'Mild': 'yellow',
        'Moderate': 'orange',
        'Severe': 'red'
    }
    
    # Plot stations
    for status in ['Normal', 'Mild', 'Moderate', 'Severe']:
        status_data = merged[merged['drought_status'] == status]
        if not status_data.empty:
            ax.scatter(status_data['longitude'], status_data['latitude'],
                      c=status_colors[status], s=50, alpha=0.7, edgecolors='black', linewidth=0.5,
                      transform=ccrs.PlateCarree(), label=status, zorder=3)
    
    ax.set_title(title + month_range_str, fontsize=16, fontweight='bold', pad=20)
    ax.legend(loc='upper right', framealpha=0.9)
    
    # Add definitions text box
    definition_text = (
        f"Drought Status Definitions (based on {lookback_days}-day rainfall):\n"
        "• Normal: ≥3.0 mm/day average\n"
        "• Mild: 2.0-3.0 mm/day average\n"
        "• Moderate: 1.0-2.0 mm/day average\n"
        "• Severe: <1.0 mm/day average"
    )
    ax.text(0.02, 0.02, definition_text, transform=ax.transAxes,
            fontsize=9, verticalalignment='bottom',
            bbox=dict(boxstyle='round', facecolor='white', alpha=0.8, edgecolor='gray'),
            zorder=10)
    
    plt.tight_layout()
    
    # Save plot
    os.makedirs('images', exist_ok=True)
    filename = os.path.join('images', 'drought_status_map.png')
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    print(f"Drought map saved to: {filename}")
    
    plt.show()

def plot_dry_spell_duration_map(stations_df, dry_spells_df, title="Longest Dry Spell Duration", month_range_str=""):
    """
    Plot longest dry spell duration for each station.
    """
    # Get longest dry spell per station
    longest_spells = dry_spells_df.groupby('station_id')['duration_days'].max().reset_index()
    longest_spells.columns = ['station_id', 'max_duration_days']
    
    # Merge with station locations
    merged = longest_spells.merge(stations_df[['station_id', 'latitude', 'longitude', 'name']], 
                                  on='station_id', how='left')
    
    # Filter to Scotland bounds
    bounds = {'min_lat': 54.5, 'max_lat': 61.0, 'min_lon': -8.0, 'max_lon': -0.5}
    merged = merged[
        (merged['latitude'].between(bounds['min_lat'], bounds['max_lat'])) &
        (merged['longitude'].between(bounds['min_lon'], bounds['max_lon']))
    ].copy()
    
    # Create map (auto-sized)
    fig = plt.figure(figsize=(7, 9))
    ax = plt.axes(projection=ccrs.Mercator())
    ax.set_extent([-9.0, 0.5, 54.0, 61.5], crs=ccrs.PlateCarree())
    
    # Add map features (same style as other files)
    ax.add_feature(cfeature.COASTLINE.with_scale('50m'), linewidth=0.8, edgecolor='gray', zorder=4)
    ax.add_feature(cfeature.BORDERS.with_scale('50m'), linewidth=0.5, edgecolor='gray', linestyle='--', zorder=4)
    ax.add_feature(cfeature.LAND.with_scale('50m'), facecolor='lightgray', alpha=0.5, zorder=1)
    ax.add_feature(cfeature.OCEAN.with_scale('50m'), facecolor='lightblue', alpha=0.5, zorder=0)
    ax.add_feature(cfeature.LAKES.with_scale('50m'), facecolor='lightblue', alpha=0.3, zorder=2)
    
    # Plot with color scale
    scatter = ax.scatter(merged['longitude'], merged['latitude'],
                        c=merged['max_duration_days'], s=50, alpha=0.7, 
                        edgecolors='black', linewidth=0.5,
                        transform=ccrs.PlateCarree(), cmap='YlOrRd', zorder=3)
    
    # Add colorbar
    cbar = plt.colorbar(scatter, ax=ax, orientation='vertical', pad=0.05, shrink=0.6)
    cbar.set_label('Longest Dry Spell Duration (days)', fontsize=10)
    
    ax.set_title(title + month_range_str, fontsize=16, fontweight='bold', pad=20)
    
    # Add definition text box
    definition_text = (
        f"Dry Spell Definition:\n"
        f"• Consecutive days with rainfall < {DRY_SPELL_THRESHOLD_MM} mm\n"
        f"• Minimum duration: 5 days\n"
        f"• Shows longest dry spell per station"
    )
    ax.text(0.02, 0.02, definition_text, transform=ax.transAxes,
            fontsize=9, verticalalignment='bottom',
            bbox=dict(boxstyle='round', facecolor='white', alpha=0.8, edgecolor='gray'),
            zorder=10)
    
    plt.tight_layout()
    
    # Save plot
    os.makedirs('images', exist_ok=True)
    filename = os.path.join('images', 'dry_spell_duration_map.png')
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    print(f"Dry spell duration map saved to: {filename}")
    
    plt.show()

def main():
    """Main function to analyze drought and dry spells."""
    parser = argparse.ArgumentParser(
        description='Analyze drought and dry spell patterns across Scotland',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python drought_analysis.py
  python drought_analysis.py -s Jan -e July
  python drought_analysis.py --start_month Jan --end_month July
  python drought_analysis.py -s November -e February
        """
    )
    
    parser.add_argument('-s', '--start_month', type=str, required=False,
                        help='Start month (e.g., "Jan", "January"). If not provided, uses all data.')
    parser.add_argument('-e', '--end_month', type=str, required=False,
                        help='End month (e.g., "July", "Jul"). If not provided, uses all data.')
    
    args = parser.parse_args()
    
    # Parse month arguments
    start_month = None
    end_month = None
    
    if args.start_month:
        start_month = parse_month(args.start_month)
        if start_month is None:
            print(f"Error: Invalid start month '{args.start_month}'. Use month names like 'Jan', 'January', etc.")
            return
    
    if args.end_month:
        end_month = parse_month(args.end_month)
        if end_month is None:
            print(f"Error: Invalid end month '{args.end_month}'. Use month names like 'Jan', 'January', etc.")
            return
    
    if (args.start_month and not args.end_month) or (args.end_month and not args.start_month):
        print("Warning: Both start_month and end_month should be provided, or neither. Using all data.")
        start_month = None
        end_month = None
    
    print("Loading stations and rainfall data...")
    
    # Load data
    try:
        stations_df = load_stations()
        rainfall_df = load_daily_rainfall()
    except Exception as e:
        print(f"Error loading data: {e}")
        print("Please run main.py to fetch data first.")
        return
    
    print(f"Loaded data for {rainfall_df['station_id'].nunique()} stations")
    print(f"Date range: {rainfall_df['Timestamp'].min()} to {rainfall_df['Timestamp'].max()}")
    
    # Filter by month range if specified
    if start_month is not None and end_month is not None:
        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        print(f"\nFiltering data to months: {month_names[start_month-1]} to {month_names[end_month-1]} (inclusive, all years)")
        original_count = len(rainfall_df)
        rainfall_df = filter_by_month_range(rainfall_df, start_month, end_month)
        print(f"Filtered from {original_count} to {len(rainfall_df)} records")
        if len(rainfall_df) == 0:
            print("Error: No data found for the specified month range.")
            return
    else:
        print("\nUsing all available data (no month filter)")
    
    # Configuration
    dry_threshold = DRY_SPELL_THRESHOLD_MM  # mm - from main.py
    min_dry_days = 5     # Minimum consecutive dry days to count as dry spell
    
    # Adaptive lookback: use available data length, but at least 30 days, max 90 days
    max_available_days = rainfall_df.groupby('station_id').size().max() if len(rainfall_df) > 0 else 0
    lookback_days = min(max(30, max_available_days), 90)  # Between 30 and 90 days
    print(f"Using {lookback_days} days for drought indicator calculation (based on available data)")
    
    print(f"\nAnalyzing dry spells (threshold: {dry_threshold}mm, min duration: {min_dry_days} days)...")
    
    # Identify dry spells
    dry_spells_df = identify_dry_spells(rainfall_df, dry_threshold=dry_threshold, min_dry_days=min_dry_days)
    print(f"Found {len(dry_spells_df)} dry spells")
    
    print(f"\nCalculating drought indicators (lookback: {lookback_days} days)...")
    
    # Calculate drought indicators
    drought_df = calculate_drought_indicators(rainfall_df, lookback_days=lookback_days)
    print(f"Calculated indicators for {len(drought_df)} stations")
    
    if len(drought_df) == 0:
        print("Warning: No stations have enough data for drought indicator calculation.")
        print(f"Each station needs at least {lookback_days} days of data in the specified month range.")
        return
    
    # Calculate rainfall deficits
    print("\nCalculating rainfall deficits...")
    deficit_df = calculate_rainfall_deficit(rainfall_df, reference_period_days=30)
    
    # Merge all data
    merged_drought = drought_df.merge(
        stations_df[['station_id', 'latitude', 'longitude', 'name']], 
        on='station_id', how='left'
    )
    
    # Save to CSV
    os.makedirs('data', exist_ok=True)
    
    # Save dry spells
    dry_spells_csv = os.path.join('data', 'dry_spells.csv')
    dry_spells_df.to_csv(dry_spells_csv, index=False)
    print(f"\nDry spells data saved to: {dry_spells_csv}")
    
    # Save drought indicators
    drought_csv = os.path.join('data', 'drought_indicators.csv')
    merged_drought.to_csv(drought_csv, index=False)
    print(f"Drought indicators saved to: {drought_csv}")
    
    # Save deficits
    deficit_csv = os.path.join('data', 'rainfall_deficits.csv')
    deficit_df.to_csv(deficit_csv, index=False)
    print(f"Rainfall deficits saved to: {deficit_csv}")
    
    # Create visualizations
    print("\nCreating visualizations...")
    
    # Create title suffix if month range is specified
    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    if start_month is not None and end_month is not None:
        month_range_str = f" ({month_names[start_month-1]} - {month_names[end_month-1]})"
    else:
        month_range_str = ""
    
    plot_drought_map(stations_df, drought_df, lookback_days=lookback_days, month_range_str=month_range_str)
    plot_dry_spell_duration_map(stations_df, dry_spells_df, month_range_str=month_range_str)
    
    # Print summary statistics
    print("\n=== Summary Statistics ===")
    print(f"\nDrought Status Distribution:")
    print(drought_df['drought_status'].value_counts())
    print(f"\nAverage dry spell duration: {dry_spells_df['duration_days'].mean():.1f} days")
    print(f"Longest dry spell: {dry_spells_df['duration_days'].max()} days")
    print(f"\nAverage rainfall deficit: {deficit_df['current_deficit_mm'].mean():.1f} mm")

if __name__ == "__main__":
    main()

