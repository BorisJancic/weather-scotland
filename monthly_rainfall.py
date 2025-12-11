# Get all weather stations and create contour plots of monthly rainfall on a map of Scotland
# Creates 12 subplots (one for each month) on a single image

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.spatial.distance import cdist
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import os
from main import load_stations, get_monthly_rainfall

# Month names for labels
MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
               'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

def plot_monthly_rainfall_contour(min_rainfall=0, max_rainfall=200, buffer_radius=0.20, 
                                   softness=0.8, border_thickness=0.8, border_intensity=1.0, 
                                   border_color='auto'):
    """Plot monthly rainfall contours for all 12 months on a single image.
    
    Args:
        min_rainfall: Minimum rainfall value for color scale (mm)
        max_rainfall: Maximum rainfall value for color scale (mm)
        buffer_radius: Buffer radius as fraction of data range
        softness: Opacity of contour overlay (0.0 = transparent, 1.0 = opaque)
        border_thickness: Thickness of border lines
        border_intensity: Opacity of borders (0.0 = transparent, 1.0 = opaque)
        border_color: Color of borders ('auto' for automatic contrast, or specific color)
    """
    print("Loading stations and rainfall data from CSV...")
    stations_df = load_stations()
    
    # Filter to Scotland bounds
    bounds = {'min_lat': 54.5, 'max_lat': 61.0, 'min_lon': -8.0, 'max_lon': -0.5}
    stations_df = stations_df[
        (stations_df['latitude'].between(bounds['min_lat'], bounds['max_lat'])) &
        (stations_df['longitude'].between(bounds['min_lon'], bounds['max_lon']))
    ].copy()
    
    print(f"Found {len(stations_df)} stations in Scotland")
    print("Calculating monthly rainfall totals...")
    
    # Get monthly rainfall totals for all months
    monthly_totals = get_monthly_rainfall()
    
    if monthly_totals.empty:
        raise Exception("No monthly rainfall data available")
    
    # Filter to stations in Scotland bounds
    monthly_totals = monthly_totals[
        (monthly_totals['latitude'].between(bounds['min_lat'], bounds['max_lat'])) &
        (monthly_totals['longitude'].between(bounds['min_lon'], bounds['max_lon']))
    ].copy()
    
    if monthly_totals.empty:
        raise Exception("No monthly rainfall data available for stations in Scotland bounds")
    
    # Map extent
    extent = {'min_lon': -9.0, 'max_lon': 0.5, 'min_lat': 54.0, 'max_lat': 61.5}
    
    # Auto-calculate contrasting border color if not specified
    if border_color == 'auto' or border_color is None:
        border_color = '#2c2c2c'  # Dark gray that contrasts with both white and light blue
    
    # Create figure with 12 subplots (3 rows x 4 columns)
    fig = plt.figure()  # Let matplotlib auto-size
    
    # Process each month (1-12)
    for month_num in range(1, 13):
        # Get subplot position (0-indexed)
        row = (month_num - 1) // 4
        col = (month_num - 1) % 4
        ax = plt.subplot(3, 4, month_num, projection=ccrs.Mercator(
            central_longitude=(extent['min_lon'] + extent['max_lon']) / 2))
        ax.set_extent([extent['min_lon'], extent['max_lon'], extent['min_lat'], extent['max_lat']], 
                      crs=ccrs.PlateCarree())
        
        # Filter data for this month (combines same month from different years)
        month_data = monthly_totals[monthly_totals['month'] == month_num].copy()
        
        if month_data.empty:
            print(f"  No data for {MONTH_NAMES[month_num-1]}")
            # Still add map features for empty months
            ax.add_feature(cfeature.OCEAN.with_scale('50m'), facecolor='lightblue', alpha=0.5, zorder=1)
            ax.add_feature(cfeature.LAND.with_scale('50m'), facecolor='white', alpha=1.0, zorder=1)
            ax.add_feature(cfeature.LAKES.with_scale('50m'), facecolor='lightblue', alpha=0.3, zorder=1)
            ax.add_feature(cfeature.COASTLINE.with_scale('50m'), linewidth=border_thickness, 
                          edgecolor=border_color, alpha=border_intensity, zorder=4)
            ax.add_feature(cfeature.BORDERS.with_scale('50m'), linewidth=border_thickness * 0.6, 
                          edgecolor=border_color, linestyle='--', alpha=border_intensity, zorder=4)
            ax.set_title(f'{MONTH_NAMES[month_num-1]} (No Data)', fontsize=12, fontweight='bold', pad=10)
            continue
        
        # Rename column for consistency
        month_data = month_data.rename(columns={'monthly_rainfall_mm': 'rainfall'})
        
        print(f"  Processing {MONTH_NAMES[month_num-1]}: {len(month_data)} stations, "
              f"rainfall range: {month_data['rainfall'].min():.1f} - {month_data['rainfall'].max():.1f} mm")
        
        # Add map features - background layer (bottom)
        ocean_color = 'lightblue'
        land_color = 'white'
        ax.add_feature(cfeature.OCEAN.with_scale('50m'), facecolor=ocean_color, alpha=0.5, zorder=1)
        ax.add_feature(cfeature.LAND.with_scale('50m'), facecolor=land_color, alpha=1.0, zorder=1)
        ax.add_feature(cfeature.LAKES.with_scale('50m'), facecolor=ocean_color, alpha=0.3, zorder=1)
        
        # Create grid for contour plot
        lon_min_data, lon_max_data = month_data['longitude'].min(), month_data['longitude'].max()
        lat_min_data, lat_max_data = month_data['latitude'].min(), month_data['latitude'].max()
        
        # Add padding around data points
        lon_padding = (lon_max_data - lon_min_data) * 0.2
        lat_padding = (lat_max_data - lat_min_data) * 0.2
        
        # Create grid that extends beyond data points
        grid_lon_min = min(extent['min_lon'], lon_min_data - lon_padding)
        grid_lon_max = max(extent['max_lon'], lon_max_data + lon_padding)
        grid_lat_min = min(extent['min_lat'], lat_min_data - lat_padding)
        grid_lat_max = max(extent['max_lat'], lat_max_data + lat_padding)
        
        # Higher resolution grid for smoother contours
        grid_lon = np.linspace(grid_lon_min, grid_lon_max, 200)  # Slightly lower resolution for 12 plots
        grid_lat = np.linspace(grid_lat_min, grid_lat_max, 200)
        grid_lon_2d, grid_lat_2d = np.meshgrid(grid_lon, grid_lat)
        
        # Interpolate rainfall data using RBF
        points = month_data[['longitude', 'latitude']].values
        values = month_data['rainfall'].values
        
        # Use RBF with smoothing=0.0 to ensure exact interpolation at data points
        # This guarantees that interpolated values at station locations match exactly
        # (within numerical precision, typically ~1e-9 or better)
        rbf = RBFInterpolator(points, values, kernel='thin_plate_spline', smoothing=0.0)
        
        # Create grid points for interpolation
        grid_points = np.column_stack([grid_lon_2d.ravel(), grid_lat_2d.ravel()])
        
        # Interpolate onto grid
        grid_rainfall_flat = rbf(grid_points)
        grid_rainfall = grid_rainfall_flat.reshape(grid_lon_2d.shape)
        
        # Create expanded boundary around data points
        lon_range = lon_max_data - lon_min_data
        lat_range = lat_max_data - lat_min_data
        buffer_distance = min(lon_range, lat_range) * buffer_radius
        
        # Check which grid points are within the expanded boundary
        distances = cdist(grid_points, points)
        min_distances = np.min(distances, axis=1)
        inside_mask = min_distances <= buffer_distance
        
        # Set values outside the expanded boundary to NaN
        grid_rainfall_flat = grid_rainfall.ravel()
        grid_rainfall_flat[~inside_mask] = np.nan
        grid_rainfall = grid_rainfall_flat.reshape(grid_lon_2d.shape)
        
        # Filter grid to map extent for display
        mask = ((grid_lon_2d >= extent['min_lon']) & (grid_lon_2d <= extent['max_lon']) &
                (grid_lat_2d >= extent['min_lat']) & (grid_lat_2d <= extent['max_lat']))
        grid_rainfall_display = grid_rainfall.copy()
        grid_rainfall_display[~mask] = np.nan
        
        # Create levels based on min_rainfall and max_rainfall
        num_levels = 30
        levels = np.linspace(min_rainfall, max_rainfall, num_levels)
        
        # Create contour plot - middle layer
        contour = ax.contourf(grid_lon_2d, grid_lat_2d, grid_rainfall_display, levels=levels, 
                             transform=ccrs.PlateCarree(), cmap='viridis', alpha=softness, 
                             vmin=min_rainfall, vmax=max_rainfall, zorder=2, extend='both')
        contour_lines = ax.contour(grid_lon_2d, grid_lat_2d, grid_rainfall_display, levels=levels[::6],
                                  transform=ccrs.PlateCarree(), colors='black', linewidths=0.4, 
                                  alpha=0.4, zorder=3)
        
        # Add borderlines - top layer (after contours)
        ax.add_feature(cfeature.COASTLINE.with_scale('50m'), linewidth=border_thickness, 
                      edgecolor=border_color, alpha=border_intensity, zorder=4)
        ax.add_feature(cfeature.BORDERS.with_scale('50m'), linewidth=border_thickness * 0.6, 
                      edgecolor=border_color, linestyle='--', alpha=border_intensity, zorder=4)
        
        # Plot station locations - top layer (very small points)
        ax.scatter(month_data['longitude'], month_data['latitude'], 
                  c='red', marker='o', s=3, alpha=0.8, edgecolors='darkred', 
                  linewidths=0.1, transform=ccrs.PlateCarree(), zorder=5)
        
        # Title for each subplot
        ax.set_title(f'{MONTH_NAMES[month_num-1]}', 
                    fontsize=11, fontweight='bold', pad=8)
    
    # Overall title
    fig.suptitle('Monthly Rainfall Contour Maps of Scotland', fontsize=16, fontweight='bold', y=0.995)
    
    # Automatically pack subplots tightly with minimal margins, leaving space on right for colorbar
    plt.tight_layout(rect=[0, 0, 0.92, 0.99], h_pad=0.05, w_pad=0.05)
    
    # Add a single colorbar for all subplots on the right side in separate space
    # Use the last subplot's contour for the colorbar
    cbar = plt.colorbar(contour, ax=fig.axes, orientation='vertical', pad=0.02, shrink=0.6, aspect=20)
    cbar.set_label('Monthly Rainfall (mm)', fontsize=12)
    tick_interval = (max_rainfall - min_rainfall) / 6
    cbar.set_ticks(np.arange(min_rainfall, max_rainfall + tick_interval, tick_interval))
    
    # Ensure images folder exists
    os.makedirs('images', exist_ok=True)
    filename = os.path.join('images', 'monthly_rainfall_contour.png')
    plt.savefig(filename, dpi=300, bbox_inches='tight', pad_inches=0.05)
    print(f"\nMap saved to: {filename}")
    
    # Save monthly rainfall data to CSV
    # Ensure data folder exists
    os.makedirs('data', exist_ok=True)
    csv_filename = os.path.join('data', 'monthly_rainfall_data.csv')
    # Prepare data for CSV: station_id, station_name, latitude, longitude, month, monthly_rainfall_mm
    csv_data = monthly_totals.copy()
    # Add month name column for readability
    csv_data['month_name'] = csv_data['month'].apply(lambda m: MONTH_NAMES[m-1])
    # Reorder columns: station_id, station_name, latitude, longitude, month, month_name, monthly_rainfall_mm
    output_cols = ['station_id', 'station_name', 'latitude', 'longitude', 'month', 'month_name', 'monthly_rainfall_mm']
    csv_data = csv_data[output_cols]
    csv_data = csv_data.sort_values(['station_id', 'month'])
    csv_data.to_csv(csv_filename, index=False)
    print(f"Monthly rainfall data saved to: {csv_filename}")
    
    plt.show()
    
    return monthly_totals

if __name__ == "__main__":
    # Configuration variables
    min_rainfall = 0.0        # Minimum rainfall value for color scale (mm)
    max_rainfall = 200.0      # Maximum rainfall value for color scale (mm) - lower for monthly data
    buffer_radius = 0.20      # Buffer radius as fraction of data range
    softness = 0.8            # Opacity of contour overlay (0.0 = transparent, 1.0 = opaque)
    border_thickness = 0.8    # Thickness of border lines
    border_intensity = 1.0    # Opacity of borders (0.0 = transparent, 1.0 = opaque)
    border_color = 'auto'     # Color of borders ('auto' for automatic contrast, or 'gray', 'black', 'blue', '#333333')
    
    # Plot all 12 months
    rainfall_data = plot_monthly_rainfall_contour(min_rainfall=min_rainfall, 
                                                 max_rainfall=max_rainfall, 
                                                 buffer_radius=buffer_radius,
                                                 softness=softness, 
                                                 border_thickness=border_thickness,
                                                 border_intensity=border_intensity, 
                                                 border_color=border_color)
    print(f"\nTotal monthly rainfall records: {len(rainfall_data)}")

